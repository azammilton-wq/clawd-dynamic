import { type ChildProcess, spawn } from 'node:child_process';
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
import { claudeEnv, findClaude } from './cli.ts';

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
  /** OPENDUET_CLAUDE_MODEL. Unset, Claude Code uses its own default. */
  model?: string;
  permissionMode: string;
  allowedTools: readonly string[];
  addDirs?: readonly string[];
  /** OPENDUET_CLAUDE_USE_API_KEY=on. */
  useApiKey?: boolean;
  platform?: NodeJS.Platform;
  /** Replaced in tests with a stand-in command. */
  spawnClaude?: (
    command: string,
    args: string[],
    cwd: string,
    env: Record<string, string>,
  ) => ChildProcess;
};

/** Words for the model about where it runs; the rest of the prompt is OpenDuet's own. */
const ENGINE_NOTE = [
  '# How you run',
  '',
  "You run inside OpenDuet through Claude Code on the person's own computer, with Claude Code's tools (Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch).",
  'OpenDuet tools that may be named below (job.wait, exec.run, memory or connector tools) are not available here: use your own tools for the work, and finish with your reply to the person.',
  'Nobody is at a permission prompt. A step that would need one is refused; say what you could not do and why.',
].join('\n');

export function renderClaudePrompt(bundle: AttemptBundle): string {
  return [
    renderInstructions(bundle, { workspace: PROCESS_WORKSPACE }),
    ENGINE_NOTE,
    '---',
    renderInput(bundle),
  ].join('\n\n');
}

export function claudeArgs(options: ClaudeCodeRuntimeOptions): string[] {
  const args = [
    '-p',
    '--output-format',
    'stream-json',
    '--verbose',
    '--include-partial-messages',
    '--permission-mode',
    options.permissionMode,
  ];
  if (options.allowedTools.length) args.push('--allowedTools', options.allowedTools.join(','));
  if (options.model) args.push('--model', options.model);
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
    const args = claudeArgs(this.options);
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
    child.stdin?.end(renderClaudePrompt(bundle));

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
    }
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
