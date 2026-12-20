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
import type { Context, Hono } from 'hono';
import type { Database } from '../db/client.ts';
import type { Env } from '../env.ts';
import { isAdmin } from '../principals/admin.ts';
import {
  claudeEnv,
  claudeStatus,
  findClaude,
  type StatusOptions,
} from '../runtime/claude-code/cli.ts';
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
    'OPENDUET_RUNTIME_ADAPTER' | 'OPENDUET_CLAUDE_PATH' | 'OPENDUET_CLAUDE_USE_API_KEY'
  >;
  platform?: NodeJS.Platform;
  /** Replaced in tests: whether this request's account may set up Claude Code. */
  mayManage?: (c: Context) => Promise<boolean>;
  /** Replaced in tests. */
  status?: (options: StatusOptions) => ReturnType<typeof claudeStatus>;
  startProcess?: (command: string, args: string[], env: Record<string, string>) => ChildProcess;
  openSignIn?: (claude: string, env: Record<string, string>) => Promise<SignInWindow>;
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
    configured: deps.env.OPENDUET_CLAUDE_PATH,
    platform,
    useApiKey,
  });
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
    });
  });

  app.post('/claude-code/install', async (c) => {
    await requireOwner(c);
    if (install?.running) return c.json({ started: false, reason: 'already_running' }, 409);
    if (findClaude(options())) return c.json({ started: false, reason: 'already_installed' }, 409);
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
