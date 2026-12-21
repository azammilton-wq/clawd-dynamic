import { type ChildProcess, spawn } from 'node:child_process';
import { mkdir, rm, stat, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { createInterface } from 'node:readline';
import {
  type AttemptBundle,
  type AttemptOutcome,
  type AttemptUsage,
  dedupKey,
  type EventSink,
  type JsonObject,
  type RuntimeAdapter,
  type RuntimeCapabilities,
  type RuntimeEvent,
  runtimeEvent,
} from '@openduet/contracts';
import { renderInput, renderInstructions } from '@openduet/runtime-hermes';
import { PROCESS_WORKSPACE } from '../hermes.ts';
import { jobWorkspace } from '../workspace-fs.ts';
import type { ClaudeBridge } from './bridge.ts';
import { claudeEnv, findClaude } from './cli.ts';
import { type MadeFile, madeFiles, markFiles } from './files.ts';

export const CLAUDE_CODE_RUNTIME_VERSION = 'claude-code/1';

/** The most of one tool result kept in the attempt's history. */
const TOOL_RESULT_CHARACTERS = 20_000;
/** The last of what Claude Code wrote to stderr, kept to explain a failure. */
const STDERR_TAIL = 4_000;

export type ClaudeCodeRuntimeOptions = {
  /** Where job folders are made; each attempt runs in its job's folder. */
  workRoot: string;
  /** OPENDUET_CLAUDE_PATH. */
  command?: string;
  /** The model, or how to read the one picked in Settings before each run. Unset, Claude Code's default. */
  model?: string | (() => string | undefined);
  /** What this computer has for making files (bundled Python and Node packages), told to Claude. */
  toolsNote?: string;
  permissionMode: string;
  allowedTools: readonly string[];
  addDirs?: readonly string[];
  /** OPENDUET_CLAUDE_USE_API_KEY=on. */
  useApiKey?: boolean;
  platform?: NodeJS.Platform;
  /**
   * OpenDuet's own MCP server for the run (mail blocks, choices, and the
   * permission prompt), and where it reaches the service. Unset, Claude Code
   * runs with its own tools only and a tool it was not given is refused.
   */
  bridge?: { bridge: ClaudeBridge; url: string; command: string; args: readonly string[] };
  /** More MCP servers for every run, such as the Outlook reader, by name. */
  mcpServers?: Record<string, McpServer>;
  /**
   * The chat's folder as a fence (fence.ts, run as Claude Code's PreToolUse
   * hook): a step aimed outside the folder and `roots` is asked in the chat.
   */
  fence?: { command: string; args: readonly string[]; roots: readonly string[] };
  /** The files the person sent in the chat, copied into uploads/ in its folder before each run. */
  sentFiles?: (jobId: string) => Promise<{ id: string; name: string; bytes: Uint8Array }[]>;
  /** Records the files a run made, so each is shown as a file card. */
  recordFiles?: (jobId: string, files: MadeFile[]) => Promise<void>;
  /** Replaced in tests with a stand-in command. */
  spawnClaude?: (
    command: string,
    args: string[],
    cwd: string,
    env: Record<string, string>,
  ) => ChildProcess;
};

export type McpServer = { command: string; args: readonly string[]; env?: Record<string, string> };

/** The OpenDuet tools Claude Code may use without asking. */
export const OPENDUET_TOOLS = ['mcp__openduet__show_mail', 'mcp__openduet__ask_choice'];
export const PERMISSION_PROMPT_TOOL = 'mcp__openduet__approve';

/** Words for the model about where it runs; the rest of the prompt is OpenDuet's own. */
export function engineNote(options: {
  bridge: boolean;
  servers: readonly string[];
  tools?: string;
}): string {
  return [
    '# How you run',
    '',
    "You run inside OpenDuet through Claude Code on the person's own computer, with Claude Code's tools (Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch).",
    'OpenDuet tools that may be named below (job.wait, exec.run, memory or connector tools) are not available here: use your own tools for the work, and finish with your reply to the person.',
    'The files the person sent in this chat are in the uploads folder of your working folder, as they were sent: open and work on those. Where the prompt says to save an attachment with files.save_attachment, it is already in uploads.',
    "Your working folder is this chat's folder. Every file you create or change in it is shown to the person under your answer as a file they can open and download, so save what you make for them there (Excel, Word, PowerPoint, PDF, CSV, pictures) and do not paste a file's whole content into the answer.",
    'Use Markdown tables for tabular answers; the chat draws them as tables.',
    ...(options.tools ? [options.tools] : []),
    ...(options.bridge
      ? [
          'When your answer includes an email, a draft for the person or a mail you read, show it with mcp__openduet__show_mail: the chat draws it as a mail block. It is display only; nothing is ever sent.',
          'When you cannot go on without the person choosing, use mcp__openduet__ask_choice with two to four options and wait for the answer.',
          'A tool you were not given is put to the person to allow or deny. If they deny it, do not try another way around; say what you could not do.',
        ]
      : [
          'Nobody is at a permission prompt. A step that would need one is refused; say what you could not do and why.',
        ]),
    ...(options.servers.includes('outlook')
      ? [
          "Outlook tools (mcp__outlook__*) read the person's Outlook on this computer. They only read: there is no way to send, reply, move, delete or change anything in Outlook, and you must not try through any other tool either. Attachments you save land in this chat's folder.",
        ]
      : []),
  ].join('\n');
}

export function renderClaudePrompt(
  bundle: AttemptBundle,
  note: { bridge: boolean; servers: readonly string[]; tools?: string } = {
    bridge: false,
    servers: [],
  },
): string {
  return [
    renderInstructions(bundle, { workspace: PROCESS_WORKSPACE }),
    engineNote(note),
    '---',
    renderInput(bundle),
  ].join('\n\n');
}

/** The MCP servers a run gets, as Claude Code's --mcp-config reads them. */
export function mcpConfig(
  options: Pick<ClaudeCodeRuntimeOptions, 'bridge' | 'mcpServers'>,
  token: string | null,
  folder?: string,
): {
  mcpServers: Record<string, { command: string; args: string[]; env?: Record<string, string> }>;
} {
  const servers: Record<string, { command: string; args: string[]; env?: Record<string, string> }> =
    {};
  if (options.bridge && token)
    servers.openduet = {
      command: options.bridge.command,
      args: [...options.bridge.args],
      env: { OPENDUET_BRIDGE_URL: options.bridge.url, OPENDUET_BRIDGE_TOKEN: token },
    };
  for (const [name, server] of Object.entries(options.mcpServers ?? {}))
    servers[name] = {
      command: server.command,
      args: [...server.args],
      // Where a server that saves files (Outlook's attachments) puts them: this chat's folder.
      env: { ...(server.env ?? {}), ...(folder ? { OPENDUET_CHAT_FOLDER: folder } : {}) },
    };
  return { mcpServers: servers };
}

/** The hook that keeps a run's steps in its folder, as Claude Code's --settings reads it. */
export function fenceSettings(
  fence: NonNullable<ClaudeCodeRuntimeOptions['fence']>,
  roots: readonly string[],
): { hooks: Record<string, unknown> } {
  const quote = (value: string) => `"${value.replaceAll('\\', '/').replaceAll('"', '')}"`;
  const command = [
    quote(fence.command),
    ...fence.args.map(quote),
    ...roots.flatMap((root) => ['--root', quote(root)]),
  ].join(' ');
  return {
    hooks: {
      PreToolUse: [
        {
          matcher: 'Bash|Read|Write|Edit|MultiEdit|NotebookEdit|Glob|Grep',
          hooks: [{ type: 'command', command, timeout: 20 }],
        },
      ],
    },
  };
}

/**
 * The settings one run reads: Claude Code's thinking summary always, so the chat
 * can show what it is thinking as it streams, and the folder fence when there is one.
 */
export function runSettings(
  fence: {
    fence: NonNullable<ClaudeCodeRuntimeOptions['fence']>;
    roots: readonly string[];
  } | null,
): { showThinkingSummaries: true; hooks?: Record<string, unknown> } {
  return {
    showThinkingSummaries: true,
    ...(fence ? fenceSettings(fence.fence, fence.roots) : {}),
  };
}

export function claudeArgs(
  options: ClaudeCodeRuntimeOptions,
  mcpConfigPath?: string,
  settingsPath?: string,
): string[] {
  const args = [
    '-p',
    '--output-format',
    'stream-json',
    '--verbose',
    '--include-partial-messages',
    '--permission-mode',
    options.permissionMode,
  ];
  const allowed = [...options.allowedTools, ...(options.bridge ? OPENDUET_TOOLS : [])];
  if (allowed.length) args.push('--allowedTools', allowed.join(','));
  if (mcpConfigPath) {
    args.push('--mcp-config', mcpConfigPath, '--strict-mcp-config');
    if (options.bridge) args.push('--permission-prompt-tool', PERMISSION_PROMPT_TOOL);
  }
  if (settingsPath) args.push('--settings', settingsPath);
  const model = typeof options.model === 'function' ? options.model() : options.model;
  if (model) args.push('--model', model);
  for (const dir of options.addDirs ?? []) args.push('--add-dir', dir);
  return args;
}

type EventBody<T = RuntimeEvent> = T extends RuntimeEvent
  ? Omit<T, 'attempt_id' | 'local_seq' | 'dedup_key' | 'at'>
  : never;

type Block = { type?: string; [key: string]: unknown };
type StreamLine = {
  type?: string;
  subtype?: string;
  message?: { id?: string; content?: Block[] | string };
  event?: { type?: string; delta?: { type?: string; text?: string; thinking?: string } };
  result?: string;
  is_error?: boolean;
  num_turns?: number;
  total_cost_usd?: number;
  usage?: {
    input_tokens?: number;
    output_tokens?: number;
    cache_read_input_tokens?: number;
    cache_creation_input_tokens?: number;
  };
  errors?: unknown[];
};

const object = (value: unknown): JsonObject =>
  value && typeof value === 'object' && !Array.isArray(value)
    ? (JSON.parse(JSON.stringify(value)) as JsonObject)
    : {};

/** A tool result's words, from Claude Code's string or block list. */
export function toolResultText(content: unknown): string {
  const text =
    typeof content === 'string'
      ? content
      : Array.isArray(content)
        ? content
            .map((block: Block) =>
              block?.type === 'text' && typeof block.text === 'string'
                ? block.text
                : block?.type === 'image'
                  ? '[image]'
                  : '',
            )
            .filter(Boolean)
            .join('\n')
        : JSON.stringify(content ?? '');
  return text.length > TOOL_RESULT_CHARACTERS
    ? `${text.slice(0, TOOL_RESULT_CHARACTERS)}\n[... cut at ${TOOL_RESULT_CHARACTERS} characters]`
    : text;
}

const SIGN_IN =
  /not logged in|please run \/login|invalid api key|oauth token has expired|authentication_error|401/i;

/** How a run that ended without a result is told to the person. */
export function failureReason(text: string): { reason: string; retryable: boolean } {
  if (SIGN_IN.test(text))
    return {
      reason:
        'Claude Code is not signed in, or its sign-in has expired. Open Settings, Claude Code, and sign in again.',
      retryable: false,
    };
  if (/usage limit|rate limit|429|overloaded/i.test(text))
    return { reason: `Claude Code hit a limit: ${text.trim().slice(0, 500)}`, retryable: true };
  return {
    reason: text.trim()
      ? `Claude Code stopped: ${text.trim().slice(-1_000)}`
      : 'Claude Code stopped without a reply.',
    retryable: true,
  };
}

/**
 * One attempt, one `claude -p` run in the job's folder. Its stream-json lines
 * become OpenDuet's events: text as it is written, each tool call and its
 * result, and the final reply as the outcome. The prompt goes in on stdin, so
 * no command-line length limit applies to it.
 */
export class ClaudeCodeRuntimeAdapter implements RuntimeAdapter {
  constructor(readonly options: ClaudeCodeRuntimeOptions) {}

  async capabilities(): Promise<RuntimeCapabilities> {
    return {
      streaming: true,
      tools: true,
      interrupt: true,
      version: CLAUDE_CODE_RUNTIME_VERSION,
      workspace: 'job',
    };
  }

  async start(
    bundle: AttemptBundle,
    sink: EventSink,
    signal: AbortSignal,
  ): Promise<AttemptOutcome> {
    let seq = 0;
    const emit = async (body: EventBody) => {
      const local = seq++;
      await sink.emit(
        runtimeEvent.parse({
          ...body,
          attempt_id: bundle.attempt.id,
          local_seq: local,
          dedup_key: dedupKey(bundle.attempt.id, local),
          at: new Date().toISOString(),
        }),
      );
    };
    const finish = async (outcome: AttemptOutcome, usage?: AttemptUsage) => {
      await emit({ type: 'attempt_outcome', outcome, ...(usage ? { usage } : {}) });
      return outcome;
    };

    const platform = this.options.platform ?? process.platform;
    const command = findClaude({ configured: this.options.command, platform });
    if (!command)
      return finish({
        kind: 'failed',
        reason:
          'Claude Code is not installed on this computer. Open Settings, Claude Code, and install it.',
        retryable: false,
      });
    signal.throwIfAborted();
    const cwd = await jobWorkspace(this.options.workRoot, bundle.attempt.job_id);
    const env = claudeEnv({ useApiKey: this.options.useApiKey, platform });
    const bridge = this.options.bridge;
    const token = bridge ? bridge.bridge.open(bundle.attempt.job_id) : null;
    const servers = Object.keys(this.options.mcpServers ?? {});
    // The run's MCP servers, in a file beside the chat's own (its folder is hidden from cards).
    let configPath: string | undefined;
    if (bridge || servers.length) {
      const dir = path.join(cwd, '.openduet');
      await mkdir(dir, { recursive: true });
      configPath = path.join(dir, `mcp-${bundle.attempt.id}.json`);
      await writeFile(configPath, JSON.stringify(mcpConfig(this.options, token, cwd)), {
        mode: 0o600,
      });
    }
    // The fence needs someone to ask, so it comes with the bridge.
    const fenced = this.options.fence && bridge ? this.options.fence : null;
    const dir = path.join(cwd, '.openduet');
    await mkdir(dir, { recursive: true });
    const settingsPath: string | undefined = path.join(dir, `settings-${bundle.attempt.id}.json`);
    await writeFile(
      settingsPath,
      JSON.stringify(
        runSettings(
          fenced
            ? { fence: fenced, roots: [cwd, ...(this.options.addDirs ?? []), ...fenced.roots] }
            : null,
        ),
      ),
    );
    if (this.options.sentFiles)
      await copyUploads(cwd, await this.options.sentFiles(bundle.attempt.job_id).catch(() => []));
    const before = this.options.recordFiles ? await markFiles(cwd) : null;
    const recordMade = async () => {
      if (!before || !this.options.recordFiles) return;
      try {
        const made = await madeFiles(cwd, before);
        if (made.length) await this.options.recordFiles(bundle.attempt.job_id, made);
      } catch {
        // A file that cannot be recorded stays in the folder; the answer still stands.
      }
    };
    const args = claudeArgs(this.options, configPath, settingsPath);
    const child = this.options.spawnClaude
      ? this.options.spawnClaude(command, args, cwd, env)
      : spawn(command, args, {
          cwd,
          env,
          stdio: ['pipe', 'pipe', 'pipe'],
          windowsHide: true,
          detached: platform !== 'win32',
          shell: /\.cmd$/i.test(command),
        });

    const stopChild = () => killTree(child, platform);
    signal.addEventListener('abort', stopChild, { once: true });
    let stderr = '';
    child.stderr?.on('data', (chunk: Buffer) => {
      stderr = (stderr + chunk.toString('utf8')).slice(-STDERR_TAIL);
    });
    const exited = new Promise<number | null>((resolve) => {
      child.once('error', (error) => {
        stderr += `\n${String(error)}`;
        resolve(null);
      });
      child.once('close', (code) => resolve(code));
    });
    child.stdin?.on('error', () => {});
    child.stdin?.end(
      renderClaudePrompt(bundle, {
        bridge: Boolean(bridge),
        servers,
        ...(this.options.toolsNote ? { tools: this.options.toolsNote } : {}),
      }),
    );

    let turn = 0;
    let lastMessage: string | undefined;
    /** Whether text arrives as deltas; then a whole message's text is not written again. */
    let streaming = false;
    const said: string[] = [];
    let result: StreamLine | undefined;

    try {
      const lines = createInterface({
        input: child.stdout as NodeJS.ReadableStream,
        crlfDelay: Infinity,
      });
      for await (const raw of lines) {
        const line = raw.trim();
        if (!line.startsWith('{')) continue;
        let value: StreamLine;
        try {
          value = JSON.parse(line) as StreamLine;
        } catch {
          continue;
        }
        switch (value.type) {
          case 'stream_event': {
            const event = value.event;
            if (event?.type === 'message_start') {
              streaming = true;
              await emit({ type: 'turn_started', turn: turn++ });
            }
            const delta = event?.delta;
            if (
              event?.type === 'content_block_delta' &&
              delta?.type === 'text_delta' &&
              delta.text
            ) {
              said.push(delta.text);
              await emit({ type: 'text_delta', text: delta.text });
            }
            if (
              event?.type === 'content_block_delta' &&
              delta?.type === 'thinking_delta' &&
              delta.thinking
            )
              await emit({ type: 'reasoning_delta', text: delta.thinking });
            break;
          }
          case 'assistant': {
            const id = value.message?.id;
            if (!streaming && id !== lastMessage)
              await emit({ type: 'turn_started', turn: turn++ });
            lastMessage = id;
            const content = Array.isArray(value.message?.content) ? value.message.content : [];
            for (const block of content) {
              if (block.type === 'text' && typeof block.text === 'string' && !streaming) {
                said.push(block.text);
                await emit({ type: 'text_delta', text: block.text });
              }
              if (block.type === 'tool_use' && typeof block.id === 'string')
                await emit({
                  type: 'tool_call_proposed',
                  tool: typeof block.name === 'string' ? block.name : 'tool',
                  call_id: block.id,
                  arguments: object(block.input),
                });
            }
            break;
          }
          case 'user': {
            const content = Array.isArray(value.message?.content) ? value.message.content : [];
            for (const block of content) {
              if (block.type !== 'tool_result' || typeof block.tool_use_id !== 'string') continue;
              await emit({
                type: 'tool_result',
                call_id: block.tool_use_id,
                ok: block.is_error !== true,
                result: { output: toolResultText(block.content) },
              });
            }
            break;
          }
          case 'result':
            result = value;
            break;
        }
      }
      const code = await exited;
      signal.throwIfAborted();
      await recordMade();
      if (!result) return finish({ kind: 'failed', ...failureReason(stderr || `exit ${code}`) });
      const usage = usageOf(result, this.options.useApiKey === true);
      if (result.subtype === 'success' && !result.is_error)
        return finish(
          { kind: 'completed', summary: (result.result ?? said.join('')).trim(), evidence: [] },
          usage,
        );
      if (result.subtype === 'error_max_turns')
        return finish(
          {
            kind: 'budget_exhausted',
            summary: 'Claude Code reached its turn limit before finishing.',
          },
          usage,
        );
      const text = [result.result, ...(result.errors ?? []).map(String), stderr]
        .filter(Boolean)
        .join('\n');
      return finish({ kind: 'failed', ...failureReason(text) }, usage);
    } finally {
      signal.removeEventListener('abort', stopChild);
      if (child.exitCode === null && child.signalCode === null) stopChild();
      if (token) bridge?.bridge.close(token);
      if (configPath) await rm(configPath, { force: true }).catch(() => {});
      if (settingsPath) await rm(settingsPath, { force: true }).catch(() => {});
    }
  }
}

/** Files sent in the chat, into uploads/, each once; a later file with the same name gets its id. */
export async function copyUploads(
  cwd: string,
  files: readonly { id: string; name: string; bytes: Uint8Array }[],
): Promise<void> {
  if (!files.length) return;
  const dir = path.join(cwd, 'uploads');
  await mkdir(dir, { recursive: true });
  const used = new Set<string>();
  for (const file of files) {
    const clean =
      // biome-ignore lint/suspicious/noControlCharactersInRegex: control characters are what is removed
      file.name.replace(/[<>:"/\\|?*\u0000-\u001f]/g, '_').replace(/^[ .]+|[ .]+$/g, '') || file.id;
    const name = used.has(clean.toLowerCase()) ? `${file.id}-${clean}` : clean;
    used.add(name.toLowerCase());
    const target = path.join(dir, name);
    const existing = await stat(target).catch(() => null);
    // Already copied for an earlier turn; the person's own edits to it are kept.
    if (existing) continue;
    await writeFile(target, file.bytes);
  }
}

function usageOf(result: StreamLine, billedToKey: boolean): AttemptUsage {
  const usage = result.usage ?? {};
  return {
    input_tokens: (usage.input_tokens ?? 0) + (usage.cache_creation_input_tokens ?? 0),
    output_tokens: usage.output_tokens ?? 0,
    cached_input_tokens: usage.cache_read_input_tokens ?? 0,
    requests: result.num_turns ?? 0,
    // Signed in with a Claude plan, the run is covered by the plan, not billed per token.
    usd_est: billedToKey ? (result.total_cost_usd ?? 0) : 0,
  };
}

function killTree(child: ChildProcess, platform: NodeJS.Platform): void {
  if (child.pid === undefined || child.exitCode !== null) return;
  if (platform === 'win32') {
    spawn('taskkill', ['/T', '/F', '/PID', String(child.pid)], {
      stdio: 'ignore',
      windowsHide: true,
    }).once('error', () => child.kill());
    return;
  }
  try {
    process.kill(-child.pid, 'SIGTERM');
  } catch {
    child.kill('SIGTERM');
  }
}
