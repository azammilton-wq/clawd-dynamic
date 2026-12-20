/**
 * Claude Code on this computer, from the app: whether it is installed and
 * signed in, a button that runs Anthropic's own installer, and one that opens
 * Claude Code's own sign-in in a window the person can see.
 *
 * OpenDuet never takes part in the sign-in: it starts `claude auth login` in a
 * visible terminal, Claude Code opens the browser on Claude's real sign-in
 * page, and Claude Code keeps what it gets. This service reads back only
 * whether it worked (`claude auth status`), never a token.
 *
 * Only the installation's owner, or an admin, can install or sign in, since
 * both act on the computer the service runs on.
 */
import { type ChildProcess, spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { eq } from 'drizzle-orm';
import type { Context, Hono } from 'hono';
import type { Database } from '../db/client.ts';
import { job } from '../db/schema.ts';
import type { Env } from '../env.ts';
import { isAdmin } from '../principals/admin.ts';
import { type ClaudeBridge, claudeBridge, describeTool } from '../runtime/claude-code/bridge.ts';
import {
  claudeEnv,
  claudeStatus,
  configuredClaude,
  findClaude,
  type StatusOptions,
} from '../runtime/claude-code/cli.ts';
import { installClaudeInto } from '../runtime/claude-code/install.ts';
import {
  CLAUDE_MODELS,
  ClaudeModelSetting,
  validClaudeModel,
} from '../runtime/claude-code/model.ts';
import { ServiceError } from './errors.ts';

/** Anthropic's installers, as its documentation gives them. */
export const INSTALL_COMMANDS = {
  win32: {
    command: 'powershell.exe',
    args: [
      '-NoProfile',
      '-ExecutionPolicy',
      'Bypass',
      '-Command',
      'irm https://claude.ai/install.ps1 | iex',
    ],
  },
  other: { command: 'bash', args: ['-c', 'curl -fsSL https://claude.ai/install.sh | bash'] },
} as const;

const INSTALL_LOG = 8_000;
const INSTALL_TIMEOUT_MS = 10 * 60_000;

export type SignInWindow = { opened: boolean; command: string };

export type ClaudeCodeDeps = {
  db: Database;
  env: Pick<
    Env,
    | 'OPENDUET_RUNTIME_ADAPTER'
    | 'OPENDUET_CLAUDE_PATH'
    | 'OPENDUET_CLAUDE_INSTALL_DIR'
    | 'OPENDUET_CLAUDE_USE_API_KEY'
    | 'OPENDUET_CLAUDE_MODEL'
    | 'OPENDUET_WORK_DIR'
  >;
  /** Replaced in tests: the download into OPENDUET_CLAUDE_INSTALL_DIR. */
  installInto?: typeof installClaudeInto;
  platform?: NodeJS.Platform;
  /** Replaced in tests: whether this request's account may set up Claude Code. */
  mayManage?: (c: Context) => Promise<boolean>;
  /** Replaced in tests. */
  status?: (options: StatusOptions) => ReturnType<typeof claudeStatus>;
  startProcess?: (command: string, args: string[], env: Record<string, string>) => ChildProcess;
  openSignIn?: (claude: string, env: Record<string, string>) => Promise<SignInWindow>;
  /** Questions a running Claude Code puts to the person. */
  bridge?: ClaudeBridge;
  /** Replaced in tests: whether this request's account may answer for this chat. */
  mayAnswer?: (c: Context, jobId: string) => Promise<boolean>;
};

type InstallState = {
  running: boolean;
  log: string;
  exitCode: number | null;
  startedAt: string;
};

export function mountClaudeCode(app: Hono, deps: ClaudeCodeDeps): void {
  const platform = deps.platform ?? process.platform;
  const statusOf = deps.status ?? claudeStatus;
  const useApiKey = deps.env.OPENDUET_CLAUDE_USE_API_KEY === 'on';
  const options = (): StatusOptions => ({
    configured: configuredClaude(deps.env, platform),
    platform,
    useApiKey,
  });
  const models = new ClaudeModelSetting(deps.env.OPENDUET_WORK_DIR, deps.env.OPENDUET_CLAUDE_MODEL);
  let install: InstallState | null = null;
  let signInOpenedAt: string | null = null;

  async function requireOwner(c: Context) {
    const allowed = deps.mayManage
      ? await deps.mayManage(c)
      : await isAdmin(deps.db, c.get('owner')?.id);
    if (!allowed)
      throw new ServiceError(
        'owner_required',
        'Only the owner of this installation, or an admin, can set up Claude Code.',
        403,
      );
  }

  app.get('/claude-code', async (c) => {
    await requireOwner(c);
    const status = await statusOf(options());
    return c.json({
      engine: deps.env.OPENDUET_RUNTIME_ADAPTER === 'claude-code',
      platform,
      billing: useApiKey ? 'api_key' : 'sign_in',
      ...status,
      install: install && {
        running: install.running,
        exit_code: install.exitCode,
        started_at: install.startedAt,
        log: install.log,
      },
      sign_in_opened_at: signInOpenedAt,
      model: {
        picked: models.picked(),
        current: models.current() ?? null,
        options: CLAUDE_MODELS,
      },
    });
  });

  app.put('/claude-code/model', async (c) => {
    await requireOwner(c);
    const body = (await c.req.json().catch(() => ({}))) as { model?: unknown };
    const model = typeof body.model === 'string' ? body.model.trim() : '';
    if (!validClaudeModel(model))
      throw new ServiceError(
        'invalid_model',
        'Pick opus, sonnet, haiku, or a full Claude model id.',
        400,
      );
    models.set(model);
    return c.json({ picked: model, current: models.current() ?? null });
  });

  app.post('/claude-code/install', async (c) => {
    await requireOwner(c);
    if (install?.running) return c.json({ started: false, reason: 'already_running' }, 409);
    if (findClaude(options())) return c.json({ started: false, reason: 'already_installed' }, 409);
    const installDir = deps.env.OPENDUET_CLAUDE_INSTALL_DIR;
    if (installDir) {
      // Anthropic's binary, downloaded into OpenDuet's own folder and checked against its checksum.
      const state: InstallState = {
        running: true,
        log: '',
        exitCode: null,
        startedAt: new Date().toISOString(),
      };
      install = state;
      const timer = new AbortController();
      const stopAt = setTimeout(() => timer.abort(), INSTALL_TIMEOUT_MS);
      void (deps.installInto ?? installClaudeInto)({
        dir: installDir,
        platform,
        signal: timer.signal,
        log: (line) => {
          state.log = `${state.log}${line}\n`.slice(-INSTALL_LOG);
        },
      })
        .then(() => {
          state.exitCode = 0;
        })
        .catch((error: unknown) => {
          state.log =
            `${state.log}${error instanceof Error ? error.message : String(error)}\n`.slice(
              -INSTALL_LOG,
            );
          state.exitCode = 1;
        })
        .finally(() => {
          clearTimeout(stopAt);
          state.running = false;
        });
      return c.json({ started: true }, 202);
    }
    const how = platform === 'win32' ? INSTALL_COMMANDS.win32 : INSTALL_COMMANDS.other;
    const env = claudeEnv({ platform });
    const state: InstallState = {
      running: true,
      log: '',
      exitCode: null,
      startedAt: new Date().toISOString(),
    };
    install = state;
    const append = (chunk: Buffer | string) => {
      // Installers draw progress with escape codes; the log keeps the words.
      state.log = (state.log + stripAnsi(chunk.toString())).slice(-INSTALL_LOG);
    };
    let child: ChildProcess;
    try {
      child = (deps.startProcess ?? startHidden)(how.command, [...how.args], env);
    } catch (error) {
      state.running = false;
      append(`Could not start the installer: ${String(error)}\n`);
      return c.json({ started: false, reason: 'could_not_start' }, 500);
    }
    child.stdout?.on('data', append);
    child.stderr?.on('data', append);
    const timer = setTimeout(() => {
      append('\nThe installer took too long and was stopped.\n');
      child.kill();
    }, INSTALL_TIMEOUT_MS);
    child.once('error', (error) => {
      clearTimeout(timer);
      append(`\n${String(error)}\n`);
      state.running = false;
    });
    child.once('close', (code) => {
      clearTimeout(timer);
      state.exitCode = code;
      state.running = false;
    });
    return c.json({ started: true }, 202);
  });

  const bridge = deps.bridge ?? claudeBridge;
  {
    // Claude Code's run, through OpenDuet's MCP server: its token is the only key.
    const run = (c: Context) => {
      const token = c.req.header('x-openduet-bridge') ?? '';
      if (!bridge.jobOf(token)) throw new ServiceError('not_found', 'No such run.', 404);
      return token;
    };
    app.post('/claude-code/bridge/asks', async (c) => {
      const token = run(c);
      const body = (await c.req.json().catch(() => ({}))) as Record<string, unknown>;
      const ask =
        body.kind === 'permission'
          ? bridge.ask(token, {
              kind: 'permission',
              ...describeTool(
                String(body.tool ?? 'a tool'),
                body.input && typeof body.input === 'object'
                  ? (body.input as Record<string, unknown>)
                  : {},
              ),
            })
          : bridge.ask(token, {
              kind: 'choice',
              what: String(body.what ?? '').slice(0, 1_000) || 'Claude has a question',
              why: [],
              options: (Array.isArray(body.options) ? body.options : [])
                .slice(0, 4)
                .map((option: { id?: unknown; label?: unknown }, index: number) => ({
                  id: String(option?.id ?? index + 1).slice(0, 40),
                  label: String(option?.label ?? '').slice(0, 300),
                })),
              free_text: body.free_text === true,
            });
      if (!ask) throw new ServiceError('not_found', 'No such run.', 404);
      return c.json(ask, 201);
    });
    app.get('/claude-code/bridge/asks/:id', (c) => {
      const ask = bridge.poll(run(c), c.req.param('id'));
      if (!ask) throw new ServiceError('not_found', 'No such question.', 404);
      return c.json(ask);
    });

    // The chat: the questions waiting on the person, and their answers.
    const answerer = async (c: Context, jobId: string) => {
      if (deps.mayAnswer) return deps.mayAnswer(c, jobId);
      const owner = c.get('owner')?.id as string | undefined;
      if (!owner) return false;
      const [row] = await deps.db
        .select({ principalId: job.principalId })
        .from(job)
        .where(eq(job.id, jobId));
      if (!row) return false;
      return row.principalId === owner || (await isAdmin(deps.db, owner));
    };
    app.get('/claude-code/asks', async (c) => {
      const jobId = c.req.query('conversation') ?? '';
      if (!(await answerer(c, jobId))) return c.json({ asks: [] });
      return c.json({ asks: bridge.list(jobId) });
    });
    app.post('/claude-code/asks/:id', async (c) => {
      const ask = bridge.get(c.req.param('id'));
      if (!ask || !(await answerer(c, ask.job_id)))
        throw new ServiceError('not_found', 'No such question.', 404);
      const body = (await c.req.json().catch(() => ({}))) as { answer?: unknown };
      if (!bridge.answer(ask.id, String(body.answer ?? '')))
        throw new ServiceError('already_answered', 'This was already answered.', 409);
      return c.json(ask);
    });
  }

  app.post('/claude-code/sign-in', async (c) => {
    await requireOwner(c);
    const claude = findClaude(options());
    if (!claude)
      throw new ServiceError('claude_code_missing', 'Install Claude Code before signing in.', 409);
    const opened = await (deps.openSignIn ?? openSignInWindow(platform))(
      claude,
      claudeEnv({ platform }),
    );
    if (opened.opened) signInOpenedAt = new Date().toISOString();
    return c.json(opened);
  });
}

const stripAnsi = (text: string) =>
  // biome-ignore lint/suspicious/noControlCharactersInRegex: escape codes are what is removed
  text.replace(/\u001b\[[0-9;?]*[ -/]*[@-~]/g, '').replace(/\r(?!\n)/g, '\n');

function startHidden(command: string, args: string[], env: Record<string, string>) {
  return spawn(command, args, { env, stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
}

/**
 * Opens a terminal the person can see, running Claude Code's own sign-in. The
 * window stays until they close it, so they can read what Claude Code said.
 */
export function openSignInWindow(platform: NodeJS.Platform) {
  return async (claude: string, env: Record<string, string>): Promise<SignInWindow> => {
    const command = `"${claude}" auth login`;
    try {
      if (platform === 'win32') {
        const script = path.join(tmpdir(), `openduet-claude-sign-in-${process.pid}.cmd`);
        writeFileSync(
          script,
          [
            '@echo off',
            'title Sign in to Claude Code',
            'echo Claude Code will open your browser to sign in with your Claude account.',
            'echo.',
            `"${claude}" auth login`,
            'echo.',
            'echo You can close this window and go back to OpenDuet.',
            'pause',
            '',
          ].join('\r\n'),
        );
        // Detached on Windows means a console window of its own.
        spawn('cmd.exe', ['/c', script], {
          env,
          detached: true,
          stdio: 'ignore',
          windowsHide: false,
        }).unref();
        return { opened: true, command };
      }
      if (platform === 'darwin') {
        const line = `${command.replaceAll('\\', '\\\\').replaceAll('"', '\\"')}`;
        spawn(
          'osascript',
          [
            '-e',
            `tell application "Terminal" to do script "${line}"`,
            '-e',
            'tell application "Terminal" to activate',
          ],
          {
            env,
            detached: true,
            stdio: 'ignore',
          },
        ).unref();
        return { opened: true, command };
      }
      // Linux: a terminal if the desktop has one; otherwise the person runs it.
      const terminal = spawn('x-terminal-emulator', ['-e', claude, 'auth', 'login'], {
        env,
        detached: true,
        stdio: 'ignore',
      });
      const started = await new Promise<boolean>((resolve) => {
        terminal.once('error', () => resolve(false));
        terminal.once('spawn', () => resolve(true));
      });
      if (started) terminal.unref();
      return { opened: started, command };
    } catch {
      return { opened: false, command };
    }
  };
}
