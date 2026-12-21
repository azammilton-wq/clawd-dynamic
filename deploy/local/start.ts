/**
 * Starts OpenDuet on this machine with nothing installed: no Docker, no
 * services, no administrator rights.
 *
 *   bun deploy/local/start.ts
 *
 * Everything lives in one folder. Postgres comes from npm (embedded-postgres),
 * the engine runs from the bundled Python, commands run through the bundled
 * busybox on Windows, and this PC is the agent's computer. Data, keys and
 * settings are kept in `data/` beside the code (or OPENDUET_HOME), so the
 * folder can be copied to another PC and keep working.
 *
 * On the first run it writes `data/settings.env`. By default replies come from
 * Claude Code on this PC, signed in with the person's own Claude account: the
 * app offers to install it and opens its sign-in. To use an API key instead,
 * switch the engine in settings.env and put the key there.
 */
import { type ChildProcess, spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { createStaticServer } from '../scripts/serve-static.ts';

const ROOT = resolve(import.meta.dir, '..', '..');
const DATA = resolve(process.env.OPENDUET_HOME ?? join(ROOT, 'data'));
const WINDOWS = process.platform === 'win32';
const WEB_PORT = Number(process.env.OPENDUET_WEB_PORT ?? 3101);
const API_PORT = Number(process.env.OPENDUET_API_PORT ?? 8787);
const BROKER_PORT = Number(process.env.OPENDUET_BROKER_PORT ?? 8788);
const PG_PORT = Number(process.env.OPENDUET_PG_PORT ?? 54329);

const say = (line: string) => process.stdout.write(`OpenDuet: ${line}\n`);

if (/\s/.test(DATA)) {
  say(
    `the folder ${DATA} has a space in its path. Move OpenDuet to a folder without spaces, such as C:\\OpenDuet.`,
  );
  process.exit(1);
}

// `pg` is left for initdb to make: it sets that folder's rights itself, and
// cannot change the rights of one made by an administrator.
for (const dir of ['spaces', 'artifacts', 'restrictions', 'work', 'computer'])
  mkdirSync(join(DATA, dir), { recursive: true });

/**
 * Keys made once and kept: changing them would lock the data they sealed. A
 * key added in a later version is made the first time that version starts.
 * `desktop` lets this launcher sign its person in without a password.
 */
const KEY_NAMES = ['master', 'capability', 'approval', 'runtime', 'pg', 'desktop'] as const;
type Keys = Record<(typeof KEY_NAMES)[number], string>;
const keysFile = join(DATA, 'keys.json');
const keys: Keys = (() => {
  const kept: Partial<Keys> = existsSync(keysFile)
    ? JSON.parse(readFileSync(keysFile, 'utf8'))
    : {};
  const missing = KEY_NAMES.filter((name) => !kept[name]);
  for (const name of missing) kept[name] = randomBytes(32).toString('hex');
  if (missing.length) writeFileSync(keysFile, JSON.stringify(kept, null, 2), { mode: 0o600 });
  return kept as Keys;
})();

const settingsFile = join(DATA, 'settings.env');
if (!existsSync(settingsFile))
  writeFileSync(
    settingsFile,
    [
      '# OpenDuet settings. One NAME=value per line; lines starting with # are ignored.',
      '# Start OpenDuet again after changing anything here.',
      '',
      '# Replies come from Claude Code on this PC, signed in with your own Claude account.',
      '# OpenDuet offers to install it and opens its sign-in (Settings, Models).',
      'OPENDUET_RUNTIME_ADAPTER=claude-code',
      '# A Claude Code model: sonnet, opus, or a full id. Empty lets Claude Code choose.',
      'OPENDUET_CLAUDE_MODEL=',
      '# Extra folders Claude Code may work in, separated by ; (each chat has its own folder).',
      '# OPENDUET_CLAUDE_ADD_DIRS=C:\\Users\\you\\Documents',
      '',
      '# To use an API key instead of Claude Code, change the line above to',
      '# OPENDUET_RUNTIME_ADAPTER=hermes and fill in a key below.',
      '',
      '# Anthropic (Claude) with an API key from console.anthropic.com:',
      'OPENDUET_DEFAULT_PROVIDER=anthropic',
      'OPENDUET_DEFAULT_MODEL=claude-sonnet-5-5',
      'ANTHROPIC_API_KEY=',
      '',
      '# Or any OpenAI-compatible provider:',
      '# OPENDUET_DEFAULT_PROVIDER=openai-compatible',
      '# OPENAI_COMPAT_BASE_URL=https://...',
      '# OPENAI_API_KEY=',
      '',
      '# Let Claude read your Outlook (classic) mail and calendar. Read only: it cannot send,',
      '# reply, move or delete, and the chat asks you before every read. Set to off to remove it.',
      'OPENDUET_OUTLOOK=on',
      '',
      "# Let the agent use this PC's screen (Windows). Set to off to keep it to commands.",
      'OPENDUET_LOCAL_SCREEN=on',
      '',
    ].join('\n'),
  );

function readSettings(): Record<string, string> {
  const out: Record<string, string> = {};
  for (const raw of readFileSync(settingsFile, 'utf8').split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const at = line.indexOf('=');
    if (at <= 0) continue;
    const value = line
      .slice(at + 1)
      .trim()
      .replace(/^(['"])(.*)\1$/, '$2');
    if (value) out[line.slice(0, at).trim()] = value;
  }
  return out;
}
const settings = readSettings();

async function portFree(port: number): Promise<boolean> {
  return new Promise((done) => {
    const probe = createServer()
      .once('error', () => done(false))
      .once('listening', () => probe.close(() => done(true)))
      .listen(port, '127.0.0.1');
  });
}
for (const [name, port] of [
  ['web', WEB_PORT],
  ['API', API_PORT],
  ['broker', BROKER_PORT],
] as const)
  if (!(await portFree(port))) {
    say(`port ${port} (${name}) is in use. Is OpenDuet already running? Close it and try again.`);
    process.exit(1);
  }

// The database, from npm, unless DATABASE_URL names one already running.
const externalDatabase = process.env.DATABASE_URL;
let pg: { stop(): Promise<void> } | null = null;
if (!externalDatabase) {
  say('starting the database');
  // It is the service's own dependency, so it is found from there.
  const EmbeddedPostgres = (
    await import(Bun.resolveSync('embedded-postgres', join(ROOT, 'apps', 'openduet')))
  ).default as new (
    options: Record<string, unknown>,
  ) => {
    initialise(): Promise<void>;
    start(): Promise<void>;
    stop(): Promise<void>;
    getPgClient(
      database?: string,
      host?: string,
    ): {
      connect(): Promise<void>;
      query(text: string, values?: unknown[]): Promise<{ rowCount: number | null }>;
      escapeIdentifier(name: string): string;
      end(): Promise<void>;
    };
  };
  const pgDir = join(DATA, 'pg');
  const log: string[] = [];
  const embedded = new EmbeddedPostgres({
    databaseDir: pgDir,
    port: PG_PORT,
    user: 'postgres',
    password: keys.pg,
    authMethod: 'scram-sha-256',
    persistent: true,
    createPostgresUser: false,
    initdbFlags: ['--encoding=UTF8', '--locale=C'],
    onLog: (line: string) => log.push(line),
    onError: (error: unknown) => log.push(String(error)),
  });
  try {
    if (!existsSync(join(pgDir, 'PG_VERSION'))) await embedded.initialise();
  } catch (error) {
    say(`the database could not be set up: ${String(error)}`);
    process.exit(1);
  }
  // Started with pg_ctl rather than postgres itself: pg_ctl gives up
  // administrator rights first, so it also starts for a Windows user who is
  // an administrator, which postgres alone refuses.
  const platformPackage = `@embedded-postgres/${WINDOWS ? 'windows' : process.platform}-${process.arch}`;
  const { pg_ctl } = (await import(
    Bun.resolveSync(
      platformPackage,
      dirname(Bun.resolveSync('embedded-postgres', join(ROOT, 'apps', 'openduet'))),
    )
  )) as { pg_ctl: string };
  const pgLog = join(DATA, 'pg.log');
  const pgCtl = (args: string[]) =>
    new Promise<number>((done) => {
      const child = spawn(pg_ctl, args, { stdio: 'ignore', windowsHide: true });
      child.once('error', () => done(-1));
      child.once('exit', (code) => done(code ?? -1));
    });
  // One left running by a window that was closed is stopped first.
  if (existsSync(join(pgDir, 'postmaster.pid')))
    await pgCtl(['stop', '-D', pgDir, '-m', 'fast', '-w']);
  const started = await pgCtl([
    'start',
    '-D',
    pgDir,
    '-l',
    pgLog,
    '-w',
    '-t',
    '60',
    '-o',
    `-p ${PG_PORT} -h 127.0.0.1 -c max_connections=60`,
  ]);
  if (started !== 0) {
    say(`the database did not start (pg_ctl exit ${started}). Its log:`);
    try {
      process.stdout.write(readFileSync(pgLog, 'utf8').split('\n').slice(-30).join('\n'));
    } catch {
      process.stdout.write(log.join('').slice(-3000));
    }
    process.exit(1);
  }
  pg = {
    stop: async () => {
      await pgCtl(['stop', '-D', pgDir, '-m', 'fast', '-w']);
    },
  };
  // pg_ctl started the server, so embedded-postgres's own createDatabase (which
  // insists on the process it started) does not apply. Talk to it directly.
  const client = embedded.getPgClient('postgres', '127.0.0.1');
  try {
    await client.connect();
    const found = await client.query('select 1 from pg_database where datname = $1', ['openduet']);
    if (!found.rowCount) {
      await client.query(`CREATE DATABASE ${client.escapeIdentifier('openduet')}`);
    }
  } catch (error) {
    say(`the database could not be prepared: ${String(error)}`);
    await pg.stop();
    process.exit(1);
  } finally {
    await client.end().catch(() => {});
  }
}

const python = (() => {
  const bundled = WINDOWS
    ? join(ROOT, 'python', 'python.exe')
    : join(ROOT, 'python', 'bin', 'python3');
  return (
    process.env.OPENDUET_HERMES_PYTHON ??
    (existsSync(bundled) ? bundled : WINDOWS ? 'python.exe' : 'python3')
  );
})();
const busybox = join(ROOT, 'bin', 'busybox.exe');
// A build that could not fetch busybox carries sh and the core tools from Git for Windows.
const gitSh = join(ROOT, 'bin', 'posix', 'usr', 'bin', 'sh.exe');
const shell = existsSync(busybox) ? busybox : existsSync(gitSh) ? gitSh : null;
const screen = WINDOWS && settings.OPENDUET_LOCAL_SCREEN !== 'off';
const slash = (value: string) => value.replaceAll('\\', '/');

// Claude Code is kept in this folder: Anthropic's own binary, downloaded by the
// app's Install button into data/claude/bin, signed in with the person's own
// Claude account, and its sign-in kept in data/claude/config. Nothing goes into
// the Windows user profile, and it does not update itself out of here.
const claudeHome = join(DATA, 'claude');
mkdirSync(join(claudeHome, 'config'), { recursive: true });
const posixBin = join(ROOT, 'bin', 'posix', 'usr', 'bin');
const bash = join(posixBin, 'bash.exe');
const pythonDir = existsSync(python) ? dirname(python) : null;
// A portable Node.js, with docx, pptxgenjs, exceljs and pdf-lib installed in it.
const nodeDir = join(ROOT, 'node');
const node = existsSync(join(nodeDir, WINDOWS ? 'node.exe' : join('bin', 'node'))) ? nodeDir : null;
const nodeModules = node ? join(node, ...(WINDOWS ? [] : ['lib']), 'node_modules') : null;
// Git for Windows' git, beside its bash, in whichever toolchain folder its build uses.
const gitBin =
  ['mingw64', 'clang64', 'ucrt64']
    .map((chain) => join(ROOT, 'bin', 'posix', chain, 'bin'))
    .find((dir) => existsSync(join(dir, 'git.exe'))) ??
  join(ROOT, 'bin', 'posix', 'mingw64', 'bin');
// Commands Claude Code runs find the bundled Python, Node and tools first.
const pathName = Object.keys(process.env).find((name) => name.toUpperCase() === 'PATH') ?? 'PATH';
const toolPath = [
  ...(pythonDir ? [pythonDir, join(pythonDir, WINDOWS ? 'Scripts' : 'bin')] : []),
  ...(node ? [WINDOWS ? node : join(node, 'bin')] : []),
  ...(WINDOWS && existsSync(gitBin) ? [gitBin] : []),
  ...(WINDOWS && existsSync(posixBin) ? [posixBin] : []),
  join(ROOT, 'bin'),
  process.env[pathName] ?? '',
]
  .filter(Boolean)
  .join(WINDOWS ? ';' : ':');
// npm installs and caches inside this folder, never in the Windows profile.
const nodeEnv: Record<string, string> = node
  ? {
      NODE_PATH: nodeModules ?? '',
      npm_config_prefix: node,
      npm_config_cache: join(DATA, 'node', 'cache'),
      npm_config_update_notifier: 'false',
    }
  : {};
// Folders outside a chat's own that Claude Code may use without asking: the
// bundled runtimes and tools, and the temp folder.
const fenceRoots = [pythonDir, node, join(ROOT, 'tools'), join(ROOT, 'bin'), tmpdir()].filter(
  (dir): dir is string => Boolean(dir),
);
const toolsNote = [
  'This computer has a full Python 3.12 on PATH (python) with openpyxl, xlsxwriter, python-docx, python-pptx, pandas, numpy, matplotlib, pypdf, pdfplumber, pymupdf, reportlab, pillow, extract-msg and pywin32; use it for Excel, Word, PowerPoint, PDF and charts.',
  ...(node
    ? [
        'Node.js is on PATH too (node, npm), with docx, pptxgenjs, exceljs and pdf-lib installed globally (require works from any folder).',
      ]
    : []),
  "pip install and npm install -g put new packages inside OpenDuet's own folder; no administrator rights are needed.",
].join(' ');

const serviceEnv: Record<string, string> = {
  ...(process.env as Record<string, string>),
  NODE_ENV: 'production',
  PORT: String(API_PORT),
  OPENDUET_API_BIND: '127.0.0.1',
  OPENDUET_BROKER_BIND: `127.0.0.1:${BROKER_PORT}`,
  DATABASE_URL: externalDatabase ?? `postgres://postgres:${keys.pg}@127.0.0.1:${PG_PORT}/openduet`,
  OPENDUET_MASTER_KEY: keys.master,
  OPENDUET_CAPABILITY_KEY: keys.capability,
  OPENDUET_APPROVAL_KEY: keys.approval,
  OPENDUET_RUNTIME_KEY: keys.runtime,
  OPENDUET_SPACES_DIR: join(DATA, 'spaces'),
  OPENDUET_ARTIFACTS_DIR: join(DATA, 'artifacts'),
  OPENDUET_RESTRICTIONS_DIR: join(DATA, 'restrictions'),
  OPENDUET_WORK_DIR: join(DATA, 'work'),
  // The engine runs as a process on this PC; nothing is sealed in a container.
  OPENDUET_RUNTIME_ADAPTER: 'hermes',
  OPENDUET_RUNTIME_SUPERVISOR: 'process',
  OPENDUET_HERMES_ROOT: join(ROOT, 'hermes-src'),
  OPENDUET_HERMES_PYTHON: python,
  OPENDUET_HOST_ACCESS: 'on',
  // This PC is the agent's computer.
  OPENDUET_SANDBOX_PROVIDER: 'local',
  OPENDUET_SANDBOX_PROJECT: 'portable',
  // Voice, calls, texts and the company map need services this folder has no
  // keys for, so they stay hidden. Set them on in settings.env to try them.
  OPENDUET_FEATURE_VOICE: 'off',
  OPENDUET_FEATURE_PHONE: 'off',
  OPENDUET_FEATURE_SMS: 'off',
  OPENDUET_FEATURE_COMPANIES: 'off',
  OPENDUET_LOCAL_COMPUTER_DIR: slash(join(DATA, 'computer')),
  ...(WINDOWS && shell ? { OPENDUET_LOCAL_SHELL: slash(shell) } : {}),
  ...(screen
    ? { OPENDUET_LOCAL_DESKTOP: join(ROOT, 'deploy', 'local', 'openduet-desktop.py') }
    : {}),
  [pathName]: toolPath,
  OPENDUET_CLAUDE_INSTALL_DIR: join(claudeHome, 'bin'),
  CLAUDE_CONFIG_DIR: join(claudeHome, 'config'),
  DISABLE_AUTOUPDATER: '1',
  ...(WINDOWS && existsSync(bash) ? { CLAUDE_CODE_GIT_BASH_PATH: bash } : {}),
  // Outlook classic, read only, each read asked in the chat first. Set to off in settings.env.
  OPENDUET_OUTLOOK: WINDOWS ? 'on' : 'off',
  OPENDUET_OUTLOOK_PYTHON: python,
  ...nodeEnv,
  OPENDUET_CLAUDE_FENCE_ROOTS: fenceRoots.join(';'),
  OPENDUET_CLAUDE_TOOLS_NOTE: toolsNote,
  // The launcher signs its one person in; see /desktop/ticket.
  OPENDUET_DESKTOP_KEY: keys.desktop,
  ...settings,
};
delete serviceEnv.OPENDUET_LOCAL_SCREEN;
// No browser worker: the agent uses the PC's own browser through the screen.
delete serviceEnv.OPENDUET_BROWSER_URL;

const children: ChildProcess[] = [];
let stopping = false;
async function stop(code = 0) {
  if (stopping) return;
  stopping = true;
  say('stopping');
  for (const child of children) child.kill();
  await pg?.stop().catch(() => {});
  process.exit(code);
}
process.on('SIGINT', () => void stop());
process.on('SIGTERM', () => void stop());
// OpenDuet.exe asks for a clean stop on stdin when its window closes, so the
// database is shut down properly; Windows has no SIGTERM to send.
const fromShell = process.env.OPENDUET_SHELL === '1';
if (fromShell) {
  process.stdin.setEncoding('utf8');
  process.stdin.on('data', (chunk: string) => {
    if (chunk.includes('stop')) void stop();
  });
  process.stdin.on('end', () => void stop());
}

say('starting the service');
const service = spawn(
  process.execPath,
  ['run', join(ROOT, 'apps', 'openduet', 'src', 'index.ts')],
  {
    cwd: ROOT,
    env: serviceEnv,
    stdio: ['ignore', 'inherit', 'inherit'],
    windowsHide: true,
  },
);
children.push(service);
service.once('exit', (code) => {
  if (!stopping) {
    say(`the service stopped (exit ${code}). See the lines above for why.`);
    void stop(code ?? 1);
  }
});

createStaticServer({
  root: join(ROOT, 'apps', 'web', 'dist'),
  port: WEB_PORT,
  hostname: '127.0.0.1',
  apiOrigin: `http://127.0.0.1:${API_PORT}`,
  instanceName: settings.OPENDUET_INSTANCE_NAME,
});

// Open the page once the service answers.
const url = `http://localhost:${WEB_PORT}`;
for (let tries = 0; tries < 120 && !stopping; tries += 1) {
  const ok = await fetch(`http://127.0.0.1:${API_PORT}/health`)
    .then((response) => response.status < 500)
    .catch(() => false);
  if (ok) break;
  await Bun.sleep(1000);
}
/** A one-time ticket so the page opens signed in; plain address if that fails. */
async function signedInUrl(): Promise<string> {
  try {
    const response = await fetch(`http://127.0.0.1:${API_PORT}/desktop/ticket`, {
      method: 'POST',
      headers: { 'x-openduet-desktop': keys.desktop },
    });
    if (!response.ok) return url;
    const { ticket } = (await response.json()) as { ticket: string };
    return `${url}/?signin=${encodeURIComponent(ticket)}`;
  } catch {
    return url;
  }
}
if (!stopping) {
  say(`ready at ${url}`);
  if (serviceEnv.OPENDUET_RUNTIME_ADAPTER === 'claude-code')
    say('replies come from Claude Code: the app shows how to install it and sign in, if needed');
  else if (!settings.ANTHROPIC_API_KEY && !settings.OPENAI_API_KEY && !settings.FIREWORKS_API_KEY)
    say(`no model key yet: add one to ${settingsFile} and start again`);
  if (fromShell) {
    // OpenDuet.exe reads this line and opens its window there.
    process.stdout.write(`OPENDUET_OPEN ${await signedInUrl()}\n`);
  } else if (process.env.OPENDUET_NO_BROWSER !== '1') {
    const target = await signedInUrl();
    const opener = WINDOWS
      ? spawn('cmd.exe', ['/c', 'start', '""', `"${target}"`], {
          stdio: 'ignore',
          windowsHide: true,
          windowsVerbatimArguments: true,
        })
      : spawn(process.platform === 'darwin' ? 'open' : 'xdg-open', [target], { stdio: 'ignore' });
    opener.once('error', () => {});
  }
}
