import { type ChildProcess, spawn } from 'node:child_process';
import { randomBytes, timingSafeEqual } from 'node:crypto';
import { mkdir, rm, writeFile } from 'node:fs/promises';
import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';
import path from 'node:path';
import { claudeEnv } from './cli.ts';

/**
 * OpenDuet's short side calls (reading a chat into memory, suggesting a
 * routine, the first line of a turn) answered by the person's own Claude Code.
 *
 * It is an OpenAI-compatible endpoint on loopback only, guarded by a token
 * made at start-up that only this service holds. Each request becomes one
 * `claude -p` run with no tools, no MCP servers, no settings and no saved
 * session: it reads the words it was given and writes text, or JSON when the
 * request asks for a schema. It can read nothing on the machine and act on
 * nothing. Claude Code uses its own sign-in; OpenDuet never sees it.
 */

/** The model side calls use unless the request names a Claude one: the quickest. */
export const SIDE_MODEL = 'claude-haiku-5-5';
const MAX_BODY = 2 * 1024 * 1024;

type ChatMessage = { role?: unknown; content?: unknown };

export type SideRequest = {
  model: string;
  system: string;
  prompt: string;
  schema: Record<string, unknown> | null;
};

/** Text of one message's content: a string, or the text parts of a list. */
function contentText(content: unknown): string | null {
  if (typeof content === 'string') return content;
  if (!Array.isArray(content)) return content == null ? '' : null;
  const parts: string[] = [];
  for (const part of content) {
    if (!part || typeof part !== 'object') return null;
    const typed = part as { type?: unknown; text?: unknown };
    if (typed.type !== 'text' || typeof typed.text !== 'string') return null;
    parts.push(typed.text);
  }
  return parts.join('\n');
}

/**
 * The run a chat-completions body asks for, or why it cannot be one. Tools,
 * pictures and anything but text are refused: a side call only reads words.
 */
export function sideRequest(
  body: unknown,
  fallbackModel = SIDE_MODEL,
): SideRequest | { refused: string } {
  if (!body || typeof body !== 'object') return { refused: 'invalid_request' };
  const request = body as {
    model?: unknown;
    messages?: unknown;
    tools?: unknown;
    functions?: unknown;
    response_format?: unknown;
  };
  if ((Array.isArray(request.tools) && request.tools.length) || request.functions)
    return { refused: 'tools_not_supported' };
  if (!Array.isArray(request.messages) || !request.messages.length)
    return { refused: 'invalid_request' };
  const system: string[] = [];
  const turns: { role: string; text: string }[] = [];
  for (const message of request.messages as ChatMessage[]) {
    const text = contentText(message?.content);
    if (text === null) return { refused: 'unsupported_content' };
    const role = String(message?.role ?? '');
    if (role === 'system' || role === 'developer') system.push(text);
    else if (role === 'user' || role === 'assistant') turns.push({ role, text });
    else return { refused: 'unsupported_role' };
  }
  if (!turns.length) return { refused: 'invalid_request' };
  // One message is the prompt as it is; a conversation is set out turn by turn.
  const prompt =
    turns.length === 1 && turns[0]?.role === 'user'
      ? turns[0].text
      : `${turns.map((turn) => `[${turn.role}]\n${turn.text}`).join('\n\n')}\n\n[assistant]\n`;
  const format = request.response_format as
    | { type?: unknown; json_schema?: { schema?: unknown } }
    | undefined;
  const schema =
    format?.type === 'json_schema' &&
    format.json_schema?.schema &&
    typeof format.json_schema.schema === 'object'
      ? (format.json_schema.schema as Record<string, unknown>)
      : null;
  const asked = typeof request.model === 'string' ? request.model.trim() : '';
  // Only a Claude model, by its id or Claude Code's short names, is passed on.
  const model = /^(claude-[a-z0-9.-]+|haiku|sonnet|opus)$/.test(asked) ? asked : fallbackModel;
  return {
    model,
    system: system.join('\n\n') || 'Answer exactly what is asked, and nothing else.',
    prompt,
    schema,
  };
}

/** The arguments for one tool-free run. */
export function sideArgs(request: SideRequest, systemFile: string): string[] {
  return [
    '-p',
    '--output-format',
    'json',
    '--model',
    request.model,
    '--tools',
    '',
    '--strict-mcp-config',
    '--setting-sources',
    '',
    '--no-session-persistence',
    '--system-prompt-file',
    systemFile,
    ...(request.schema ? ['--json-schema', JSON.stringify(request.schema)] : []),
  ];
}

export type SideResult = {
  text: string;
  inputTokens: number;
  outputTokens: number;
  model: string;
};

/** What `claude -p --output-format json` printed, read into the answer. */
export function readSideResult(stdout: string, request: SideRequest): SideResult {
  const lines = stdout.trim().split('\n').reverse();
  for (const line of lines) {
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(line);
    } catch {
      continue;
    }
    if (parsed.type !== 'result') continue;
    if (parsed.is_error === true || parsed.subtype !== 'success')
      throw new SideCallError(502, String(parsed.result ?? parsed.subtype ?? 'claude_code_failed'));
    const usage = (parsed.usage ?? {}) as Record<string, number | undefined>;
    const text =
      request.schema && parsed.structured_output !== undefined
        ? JSON.stringify(parsed.structured_output)
        : String(parsed.result ?? '');
    const models = Object.keys((parsed.modelUsage ?? {}) as object);
    return {
      text,
      inputTokens:
        (usage.input_tokens ?? 0) +
        (usage.cache_creation_input_tokens ?? 0) +
        (usage.cache_read_input_tokens ?? 0),
      outputTokens: usage.output_tokens ?? 0,
      model: models[0] ?? request.model,
    };
  }
  throw new SideCallError(502, 'claude_code_no_result');
}

export class SideCallError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export type SideRunner = (
  command: string,
  args: string[],
  stdin: string,
  options: { env: Record<string, string>; cwd: string; timeoutMs: number },
) => Promise<{ code: number | null; stdout: string; stderr: string }>;

/** Runs Claude Code with the prompt on its standard input. */
export const runSide: SideRunner = (command, args, stdin, options) =>
  new Promise((resolve) => {
    let child: ChildProcess;
    try {
      child = spawn(command, args, {
        env: options.env,
        cwd: options.cwd,
        stdio: ['pipe', 'pipe', 'pipe'],
        windowsHide: true,
        shell: /\.cmd$/i.test(command),
      });
    } catch (error) {
      resolve({ code: null, stdout: '', stderr: String(error) });
      return;
    }
    const out: Buffer[] = [];
    const err: Buffer[] = [];
    child.stdout?.on('data', (chunk: Buffer) => out.push(chunk));
    child.stderr?.on('data', (chunk: Buffer) => err.push(chunk));
    const timer = setTimeout(() => child.kill(), options.timeoutMs);
    child.once('error', (error) => {
      clearTimeout(timer);
      resolve({ code: null, stdout: '', stderr: String(error) });
    });
    child.once('close', (code) => {
      clearTimeout(timer);
      resolve({
        code,
        stdout: Buffer.concat(out).toString('utf8'),
        stderr: Buffer.concat(err).toString('utf8'),
      });
    });
    child.stdin?.on('error', () => {});
    child.stdin?.end(stdin);
  });

export type SideCallOptions = {
  /** The Claude Code command, found when each call starts; null when it is not installed. */
  command: () => string | null;
  /** Where the runs start: an empty folder of their own. */
  workDir: string;
  model?: string;
  useApiKey?: boolean;
  /** Runs at once; more wait their turn. */
  concurrency?: number;
  timeoutMs?: number;
  run?: SideRunner;
};

export type SideCalls = {
  /** The endpoint's version prefix, for OPENAI_COMPAT_BASE_URL. */
  baseUrl: string;
  token: string;
  close: () => Promise<void>;
};

function send(response: ServerResponse, status: number, body: unknown) {
  response.writeHead(status, { 'content-type': 'application/json', 'cache-control': 'no-store' });
  response.end(JSON.stringify(body));
}

function failure(response: ServerResponse, status: number, code: string) {
  send(response, status, { error: { message: code, type: 'claude_code_side_call', code } });
}

async function readBody(request: IncomingMessage): Promise<string | null> {
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const chunk of request) {
    size += (chunk as Buffer).length;
    if (size > MAX_BODY) return null;
    chunks.push(chunk as Buffer);
  }
  return Buffer.concat(chunks).toString('utf8');
}

/** Starts the endpoint on a free loopback port. */
export async function startSideCalls(options: SideCallOptions): Promise<SideCalls> {
  const token = randomBytes(32).toString('hex');
  const expected = Buffer.from(`Bearer ${token}`);
  const run = options.run ?? runSide;
  const limit = Math.max(1, options.concurrency ?? 2);
  let running = 0;
  const waiting: (() => void)[] = [];
  const slot = async () => {
    if (running >= limit) await new Promise<void>((resolve) => waiting.push(resolve));
    running += 1;
  };
  const release = () => {
    running -= 1;
    waiting.shift()?.();
  };
  await mkdir(options.workDir, { recursive: true });
  let sequence = 0;

  const answer = async (request: SideRequest): Promise<SideResult> => {
    const command = options.command();
    if (!command) throw new SideCallError(503, 'claude_code_missing');
    await slot();
    const systemFile = path.join(options.workDir, `system-${process.pid}-${++sequence}.txt`);
    try {
      await writeFile(systemFile, request.system, { mode: 0o600 });
      const result = await run(command, sideArgs(request, systemFile), request.prompt, {
        env: claudeEnv({ useApiKey: options.useApiKey }),
        cwd: options.workDir,
        timeoutMs: options.timeoutMs ?? 120_000,
      });
      try {
        return readSideResult(result.stdout, request);
      } catch (error) {
        if (error instanceof SideCallError && result.code !== 0 && !result.stdout.trim())
          throw new SideCallError(502, result.stderr.trim().slice(0, 300) || 'claude_code_failed');
        throw error;
      }
    } finally {
      await rm(systemFile, { force: true }).catch(() => {});
      release();
    }
  };

  const server: Server = createServer(async (request, response) => {
    try {
      const auth = Buffer.from(String(request.headers.authorization ?? ''));
      if (auth.length !== expected.length || !timingSafeEqual(auth, expected))
        return failure(response, 401, 'unauthorized');
      const url = new URL(request.url ?? '/', 'http://127.0.0.1');
      if (request.method === 'GET' && url.pathname === '/v1/models')
        return send(response, 200, {
          object: 'list',
          data: [{ id: options.model ?? SIDE_MODEL, object: 'model', owned_by: 'claude-code' }],
        });
      if (request.method !== 'POST' || url.pathname !== '/v1/chat/completions')
        return failure(response, 404, 'not_found');
      const raw = await readBody(request);
      if (raw === null) return failure(response, 413, 'request_too_large');
      let body: unknown;
      try {
        body = JSON.parse(raw);
      } catch {
        return failure(response, 400, 'invalid_json');
      }
      const side = sideRequest(body, options.model ?? SIDE_MODEL);
      if ('refused' in side) return failure(response, 400, side.refused);
      const result = await answer(side);
      const id = `chatcmpl-${randomBytes(8).toString('hex')}`;
      const created = Math.floor(Date.now() / 1000);
      const usage = {
        prompt_tokens: result.inputTokens,
        completion_tokens: result.outputTokens,
        total_tokens: result.inputTokens + result.outputTokens,
      };
      if ((body as { stream?: unknown }).stream === true) {
        response.writeHead(200, {
          'content-type': 'text/event-stream',
          'cache-control': 'no-store',
        });
        const chunk = (delta: object, finish: string | null) =>
          `data: ${JSON.stringify({
            id,
            object: 'chat.completion.chunk',
            created,
            model: result.model,
            choices: [{ index: 0, delta, finish_reason: finish }],
          })}\n\n`;
        response.write(chunk({ role: 'assistant', content: result.text }, null));
        response.write(chunk({}, 'stop'));
        response.write(
          `data: ${JSON.stringify({ id, object: 'chat.completion.chunk', created, model: result.model, choices: [], usage })}\n\n`,
        );
        response.end('data: [DONE]\n\n');
        return;
      }
      send(response, 200, {
        id,
        object: 'chat.completion',
        created,
        model: result.model,
        choices: [
          { index: 0, message: { role: 'assistant', content: result.text }, finish_reason: 'stop' },
        ],
        usage,
      });
    } catch (error) {
      if (response.headersSent) return void response.end();
      if (error instanceof SideCallError) return failure(response, error.status, error.message);
      failure(response, 500, 'side_call_failed');
    }
  });
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('side calls did not start');
  return {
    baseUrl: `http://127.0.0.1:${address.port}/v1`,
    token,
    close: () => new Promise<void>((resolve) => server.close(() => resolve())),
  };
}

type ProviderEnv = {
  ANTHROPIC_API_KEY?: string;
  OPENAI_API_KEY?: string;
  FIREWORKS_API_KEY?: string;
  GOOGLE_API_KEY?: string;
  OPENAI_COMPAT_BASE_URL?: string;
};

/** True when no model service is configured, so side calls have nothing else to use. */
export const noModelService = (env: ProviderEnv): boolean =>
  !env.ANTHROPIC_API_KEY &&
  !env.OPENAI_API_KEY &&
  !env.FIREWORKS_API_KEY &&
  !env.GOOGLE_API_KEY &&
  !env.OPENAI_COMPAT_BASE_URL;

/**
 * The service's settings with side calls pointed at the endpoint. Auto-review
 * stays off, so every action still comes to the person, and the inbox sorting
 * and company scans, which read connected accounts there are none of, stay off.
 */
export function withSideCalls<
  T extends ProviderEnv & {
    OPENAI_COMPAT_API_KEY?: string;
    OPENDUET_DEFAULT_PROVIDER: string;
    OPENDUET_DEFAULT_MODEL: string;
    OPENDUET_REVIEW_MODEL?: string;
    OPENDUET_MODEL_TRIAGE?: string;
  },
>(env: T, side: Pick<SideCalls, 'baseUrl' | 'token'>, model = SIDE_MODEL): T {
  return {
    ...env,
    OPENAI_COMPAT_BASE_URL: side.baseUrl,
    OPENAI_COMPAT_API_KEY: side.token,
    OPENDUET_DEFAULT_PROVIDER: 'openai-compatible',
    OPENDUET_DEFAULT_MODEL: model,
    OPENDUET_REVIEW_MODEL: env.OPENDUET_REVIEW_MODEL ?? 'off',
    OPENDUET_MODEL_TRIAGE: env.OPENDUET_MODEL_TRIAGE ?? 'off',
  };
}
