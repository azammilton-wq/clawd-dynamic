import { type ChildProcess, spawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import { homedir } from 'node:os';
import path from 'node:path';

/**
 * The Claude Code command on this machine: where it is, what environment it
 * starts with, and whether the person has signed it in.
 *
 * OpenDuet never reads, stores or forwards a Claude sign-in. Claude Code keeps
 * its own login (`claude auth login` writes it under `~/.claude`), and a person
 * who uses `claude setup-token` sets CLAUDE_CODE_OAUTH_TOKEN for their own
 * account; both reach the command only because they are already its own.
 */

export type ClaudeCommandSettings = {
  /** OPENDUET_CLAUDE_PATH, when set. */
  configured?: string;
  platform?: NodeJS.Platform;
  home?: string;
  /** PATH to search; defaults to this process's. */
  searchPath?: string;
};

const executableNames = (platform: NodeJS.Platform) =>
  platform === 'win32' ? ['claude.exe', 'claude.cmd', 'claude'] : ['claude'];

/** Where the official installers put the command, after PATH. */
export function installedLocations(platform: NodeJS.Platform, home: string): string[] {
  const join = platform === 'win32' ? path.win32.join : path.posix.join;
  const names = executableNames(platform);
  const folders = [join(home, '.local', 'bin'), join(home, '.claude', 'local')];
  if (platform === 'win32') {
    const appData = process.env.APPDATA;
    if (appData) folders.push(join(appData, 'npm'));
  } else {
    folders.push('/usr/local/bin', '/opt/homebrew/bin');
  }
  return folders.flatMap((folder) => names.map((name) => join(folder, name)));
}

/**
 * The command OpenDuet is set to use: OPENDUET_CLAUDE_PATH, or the copy kept
 * in OPENDUET_CLAUDE_INSTALL_DIR. Undefined leaves it to the search below.
 */
export function configuredClaude(
  env: { OPENDUET_CLAUDE_PATH?: string; OPENDUET_CLAUDE_INSTALL_DIR?: string },
  platform: NodeJS.Platform = process.platform,
): string | undefined {
  if (env.OPENDUET_CLAUDE_PATH) return env.OPENDUET_CLAUDE_PATH;
  if (!env.OPENDUET_CLAUDE_INSTALL_DIR) return undefined;
  const join = platform === 'win32' ? path.win32.join : path.posix.join;
  return join(env.OPENDUET_CLAUDE_INSTALL_DIR, platform === 'win32' ? 'claude.exe' : 'claude');
}

/** The Claude Code command to start, or null when it is not installed. */
export function findClaude(settings: ClaudeCommandSettings = {}): string | null {
  const platform = settings.platform ?? process.platform;
  if (settings.configured) return existsSync(settings.configured) ? settings.configured : null;
  const delimiter = platform === 'win32' ? ';' : ':';
  const join = platform === 'win32' ? path.win32.join : path.posix.join;
  const searchPath = settings.searchPath ?? process.env.PATH ?? process.env.Path ?? '';
  for (const folder of searchPath.split(delimiter).filter(Boolean)) {
    for (const name of executableNames(platform)) {
      const candidate = join(folder, name);
      if (existsSync(candidate)) return candidate;
    }
  }
  for (const candidate of installedLocations(platform, settings.home ?? homedir())) {
    if (existsSync(candidate)) return candidate;
  }
  return null;
}

/** What Claude Code is started with, by name. Service keys never are. */
const PASSED = [
  'PATH',
  'PATHEXT',
  'HOME',
  'USERPROFILE',
  'HOMEDRIVE',
  'HOMEPATH',
  'APPDATA',
  'LOCALAPPDATA',
  'PROGRAMDATA',
  'PROGRAMFILES',
  'PROGRAMFILES(X86)',
  'SYSTEMROOT',
  'SYSTEMDRIVE',
  'WINDIR',
  'COMSPEC',
  'TEMP',
  'TMP',
  'TMPDIR',
  'USERNAME',
  'USER',
  'LOGNAME',
  'LANG',
  'LC_ALL',
  'TZ',
  'SHELL',
  'TERM',
  'XDG_CONFIG_HOME',
  'XDG_DATA_HOME',
  'XDG_RUNTIME_DIR',
  'NUMBER_OF_PROCESSORS',
  'PROCESSOR_ARCHITECTURE',
  // An office network's proxy and certificates, which Claude Code needs to reach Claude.
  'HTTPS_PROXY',
  'HTTP_PROXY',
  'NO_PROXY',
  'https_proxy',
  'http_proxy',
  'no_proxy',
  'NODE_EXTRA_CA_CERTS',
  'SSL_CERT_FILE',
  'SSL_CERT_DIR',
  // Kept inside OpenDuet's folder, Claude Code does not update itself out of it.
  'DISABLE_AUTOUPDATER',
];

/** Claude Code's own settings, the person's sign-in token among them, pass by this prefix. */
const OWN_PREFIX = 'CLAUDE_';

export type ClaudeEnvOptions = {
  /** OPENDUET_CLAUDE_USE_API_KEY=on: bill to this service's Anthropic key instead. */
  useApiKey?: boolean;
  platform?: NodeJS.Platform;
  source?: NodeJS.ProcessEnv;
};

/**
 * The environment Claude Code starts with: this machine's basics, its own
 * settings, and nothing of the service's. An Anthropic key in the service's
 * environment would quietly take the place of the person's sign-in, so it is
 * withheld unless they chose to be billed to it.
 */
export function claudeEnv(options: ClaudeEnvOptions = {}): Record<string, string> {
  const source = options.source ?? process.env;
  const windows = (options.platform ?? process.platform) === 'win32';
  const wanted = new Set(PASSED.map((name) => (windows ? name.toUpperCase() : name)));
  const env: Record<string, string> = {};
  for (const [name, value] of Object.entries(source)) {
    if (value === undefined) continue;
    const key = windows ? name.toUpperCase() : name;
    if (key in env) continue;
    if (wanted.has(key) || name.startsWith(OWN_PREFIX))
      env[windows && wanted.has(key) ? key : name] = value;
  }
  if (options.useApiKey && source.ANTHROPIC_API_KEY)
    env.ANTHROPIC_API_KEY = source.ANTHROPIC_API_KEY;
  // Run from the service, Claude Code is never inside another Claude Code session.
  delete env.CLAUDECODE;
  delete env.CLAUDE_CODE_ENTRYPOINT;
  return env;
}

export type ClaudeStatus = {
  installed: boolean;
  path: string | null;
  version: string | null;
  signedIn: boolean;
  /** How it is signed in, as Claude Code says: `claude.ai`, `oauth_token`, `api_key`, ... */
  method: string | null;
  /** What went wrong asking it, when something did. */
  problem: string | null;
};

type RunResult = { code: number | null; stdout: string; stderr: string };

export type Runner = (
  command: string,
  args: string[],
  options: { env: Record<string, string>; timeoutMs: number },
) => Promise<RunResult>;

/** Runs a short Claude Code command and collects what it printed. */
export const runCommand: Runner = (command, args, options) =>
  new Promise((resolve) => {
    let child: ChildProcess;
    try {
      child = spawn(command, args, {
        env: options.env,
        stdio: ['ignore', 'pipe', 'pipe'],
        windowsHide: true,
        // A .cmd shim needs the shell on Windows; the native install is an .exe.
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
  });

export type StatusOptions = ClaudeCommandSettings &
  ClaudeEnvOptions & {
    run?: Runner;
  };

/** Asks the installed Claude Code what it is and whether it is signed in. */
export async function claudeStatus(options: StatusOptions = {}): Promise<ClaudeStatus> {
  const command = findClaude(options);
  const empty = { version: null, signedIn: false, method: null };
  if (!command) return { installed: false, path: null, ...empty, problem: null };
  const run = options.run ?? runCommand;
  const env = claudeEnv(options);
  const version = await run(command, ['--version'], { env, timeoutMs: 20_000 });
  if (version.code !== 0)
    return {
      installed: true,
      path: command,
      ...empty,
      problem: firstLine(version.stderr || version.stdout) || 'Claude Code did not start.',
    };
  const status = await run(command, ['auth', 'status', '--json'], { env, timeoutMs: 20_000 });
  const parsed = parseAuthStatus(status.stdout);
  return {
    installed: true,
    path: command,
    version: firstLine(version.stdout).replace(/\s*\(Claude Code\)\s*$/, '') || null,
    signedIn: parsed?.loggedIn === true,
    method: parsed?.authMethod ?? null,
    problem: parsed ? null : firstLine(status.stderr) || null,
  };
}

const firstLine = (text: string) => text.trim().split(/\r?\n/)[0]?.trim() ?? '';

export function parseAuthStatus(
  text: string,
): { loggedIn: boolean; authMethod: string | null } | null {
  const start = text.indexOf('{');
  if (start < 0) return null;
  try {
    const value = JSON.parse(text.slice(start)) as Record<string, unknown>;
    if (typeof value.loggedIn !== 'boolean') return null;
    return {
      loggedIn: value.loggedIn,
      authMethod: typeof value.authMethod === 'string' ? value.authMethod : null,
    };
  } catch {
    return null;
  }
}
