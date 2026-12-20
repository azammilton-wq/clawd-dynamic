/**
 * The machine this service runs on, as the agent's computer.
 *
 * There is no container and no guard. Each computer is a folder on this
 * machine, `<root>/<id>/` with `work`, `home` and `tmp` inside, and commands
 * run as the same user as the service, through a POSIX shell: `/bin/sh` where
 * there is one, and on Windows a bundled busybox-w32. The paths every other
 * adapter's computers have (`/work`, `/home/agent`, `/var/tmp`) are rewritten
 * into the computer's folders in a command's words, so the service's marker
 * wrapper and the agent's own commands read the same here as anywhere.
 *
 * The folders are a convention, not a wall: a command can reach anything the
 * user can. That is the point of this adapter, and why it is only offered when
 * the operator sets OPENDUET_HOST_ACCESS=on.
 *
 * Commands run with a short environment of their own, never the service's,
 * so no key the service holds is handed to a command.
 *
 * Where a desktop helper is configured (Windows), the computer also has the
 * real screen: screenshots, clicks, typing and keys, through
 * `openduet-desktop.py`.
 */
import { type ChildProcess, spawn } from 'node:child_process';
import { randomBytes } from 'node:crypto';
import {
  chmod,
  lstat,
  mkdir,
  open,
  readdir,
  readFile,
  rm,
  stat,
  writeFile,
} from 'node:fs/promises';
import path from 'node:path';
import { ownedLabels } from '../manifest.ts';
import { reattachByMarker } from '../marker.ts';
import {
  type ExecOutcome,
  type ExecSpec,
  type FileEntry,
  SandboxAdapterRefusal,
  type SandboxCapabilities,
  SandboxFileNotFound,
  SandboxGone,
  type SandboxHandle,
  type SandboxProvider,
  type SandboxSpec,
  SandboxStartRefused,
  SandboxTransportError,
} from '../types.ts';
import { SANDBOX_WORKDIR } from '../workspace.ts';
import type { DesktopCommand } from './docker.ts';

const MiB = 1024 * 1024;

export const LOCAL_SANDBOX_HOME = '/home/agent';
export const LOCAL_MARKER_ROOT = '/home/agent/.openduet/exec';
/** The frame the tools take positions in and screenshots come back in. */
export const LOCAL_DESKTOP = { width: 1280, height: 720 } as const;

/** The virtual roots a command may name, and the folder each is in a computer. */
const ROOTS: readonly (readonly [string, 'work' | 'home' | 'tmp'])[] = [
  [SANDBOX_WORKDIR, 'work'],
  [LOCAL_SANDBOX_HOME, 'home'],
  ['/var/tmp', 'tmp'],
];

const ID = /^od-[a-f0-9]{16}$/;
/** A root that can stand unquoted in a shell word. */
// `~` is allowed for Windows short names such as C:/Users/RUNNER~1; mid-word it never expands.
const SAFE_ROOT = /^[A-Za-z0-9_.:/\\~-]+$/;
const LISTING_LIMIT = 50_000;
const KILL_GRACE_MS = 2_000;
const DESKTOP_TIMEOUT_MS = 30_000;

export type LocalSandboxSettings = {
  /** The folder every computer's folder is made in. Absolute, no spaces. */
  root: string;
  /** The words before `-c <script>`: `['/bin/sh']`, or `['C:/od/busybox.exe', 'sh']`. */
  shell: readonly string[];
  /** The desktop helper, when this machine's screen is offered. */
  desktop?: { python: string; helper: string } | undefined;
  /** For tests; `process.platform` otherwise. */
  platform?: NodeJS.Platform;
};

export function localCapabilities(desktop = false): SandboxCapabilities {
  return {
    adapter: 'local',
    isolation: 'unknown',
    // The machine's own network, which nothing here narrows.
    egress: ['open'],
    persistence: ['none', 'pause'],
    maxLifetimeSeconds: 86_400,
    maxIdleSeconds: null,
    streaming: false,
    reattach: 'marker_only',
    markerRoot: LOCAL_MARKER_ROOT,
    ports: 'none',
    image: 'template',
    billing: 'per_second',
    regions: [],
    maxUploadBytes: 8 * MiB,
    keepAwake: true,
    desktop,
  };
}

/** The shell a local computer runs commands with, from OPENDUET_LOCAL_SHELL. */
export function localShell(configured: string | undefined): string[] {
  if (!configured) return ['/bin/sh'];
  return /^busybox/i.test(path.basename(configured)) ? [configured, 'sh'] : [configured];
}

export interface LocalSandboxProvider extends SandboxProvider {
  readonly local: true;
  /** Run one desktop command on this machine's screen; a screenshot answers PNG bytes. */
  desktopCommand(command: DesktopCommand, signal: AbortSignal): Promise<Uint8Array>;
}

export const isLocalProvider = (provider: SandboxProvider): provider is LocalSandboxProvider =>
  (provider as Partial<LocalSandboxProvider>).local === true;

type Meta = {
  labels: Record<string, string>;
  env: Record<string, string>;
  paused: boolean;
};

const slash = (value: string) => value.replaceAll('\\', '/');

export class LocalSandboxHost implements LocalSandboxProvider {
  readonly local = true as const;
  readonly capabilities: SandboxCapabilities;
  private readonly root: string;
  private readonly platform: NodeJS.Platform;

  constructor(private readonly settings: LocalSandboxSettings) {
    this.platform = settings.platform ?? process.platform;
    const root = slash(path.resolve(settings.root));
    if (!SAFE_ROOT.test(root))
      throw new Error(
        'OPENDUET_LOCAL_COMPUTER_DIR must be an absolute path of letters, digits, dots, dashes, tildes and underscores, with no spaces',
      );
    this.root = root;
    this.capabilities = localCapabilities(Boolean(settings.desktop) && this.platform === 'win32');
  }

  private dir(handle: SandboxHandle | string): string {
    const id = typeof handle === 'string' ? handle : handle.providerSandboxId;
    if (!ID.test(id)) throw new SandboxAdapterRefusal(`not a local computer: ${id}`);
    return `${this.root}/${id}`;
  }

  private async meta(dir: string): Promise<Meta | null> {
    try {
      return JSON.parse(await readFile(`${dir}/meta.json`, 'utf8')) as Meta;
    } catch {
      return null;
    }
  }

  private async saveMeta(dir: string, meta: Meta): Promise<void> {
    await writeFile(`${dir}/meta.json.tmp`, JSON.stringify(meta));
    await rm(`${dir}/meta.json`, { force: true });
    await writeFile(`${dir}/meta.json`, JSON.stringify(meta));
    await rm(`${dir}/meta.json.tmp`, { force: true });
  }

  private async existing(handle: SandboxHandle): Promise<{ dir: string; meta: Meta }> {
    const dir = this.dir(handle);
    const meta = await this.meta(dir);
    if (!meta) throw new SandboxGone(`no local computer ${handle.providerSandboxId}`);
    return { dir, meta };
  }

  /** A virtual path's place on this machine, or null when it is under no root. */
  hostPath(dir: string, virtual: string): string | null {
    const clean = path.posix.normalize(virtual);
    for (const [prefix, folder] of ROOTS) {
      if (clean === prefix) return `${dir}/${folder}`;
      if (clean.startsWith(`${prefix}/`)) return `${dir}/${folder}${clean.slice(prefix.length)}`;
    }
    return null;
  }

  /** The words of a command with every virtual root rewritten into the computer's folder. */
  translate(dir: string, word: string): string {
    let out = word;
    for (const [prefix, folder] of ROOTS) {
      const escaped = prefix.replaceAll('/', '\\/').replaceAll('.', '\\.');
      out = out.replace(new RegExp(`(?<![\\w.-])${escaped}(?![\\w.-])`, 'g'), `${dir}/${folder}`);
    }
    return out;
  }

  async create(spec: SandboxSpec, signal: AbortSignal): Promise<SandboxHandle> {
    signal.throwIfAborted();
    const id = `od-${randomBytes(8).toString('hex')}`;
    const dir = this.dir(id);
    try {
      for (const folder of ['work', 'home', 'tmp'])
        await mkdir(`${dir}/${folder}`, { recursive: true });
      await this.saveMeta(dir, { labels: { ...spec.labels }, env: { ...spec.env }, paused: false });
    } catch (error) {
      await rm(dir, { recursive: true, force: true }).catch(() => {});
      throw new SandboxStartRefused(`the computer's folder could not be made: ${describe(error)}`);
    }
    return { providerSandboxId: id, imageDigest: null, region: null };
  }

  async connect(handle: SandboxHandle, signal: AbortSignal): Promise<void> {
    signal.throwIfAborted();
    await this.existing(handle);
  }

  /** The environment a command starts with: this machine's basics, never the service's keys. */
  private commandEnv(dir: string, meta: Meta, extra: Readonly<Record<string, string>> = {}) {
    const keep = [
      'PATH',
      'Path',
      'PATHEXT',
      'SYSTEMROOT',
      'SystemRoot',
      'WINDIR',
      'COMSPEC',
      'SYSTEMDRIVE',
      'USERNAME',
      'USERPROFILE',
      'APPDATA',
      'LOCALAPPDATA',
      'PROGRAMFILES',
      'ProgramFiles',
      'ProgramFiles(x86)',
      'PROGRAMDATA',
      'NUMBER_OF_PROCESSORS',
      'PROCESSOR_ARCHITECTURE',
      'LANG',
      'TZ',
      'USER',
      'LOGNAME',
      'DISPLAY',
      'XDG_RUNTIME_DIR',
    ];
    const env: Record<string, string> = {};
    // Windows names are case-blind (Path and PATH are one variable), so keep one
    // spelling of each; two copies would let the shell read the one without its own folder.
    const seen = new Set<string>();
    for (const name of keep) {
      const value = process.env[name];
      const key = this.platform === 'win32' ? name.toUpperCase() : name;
      if (value === undefined || seen.has(key)) continue;
      seen.add(key);
      env[key] = value;
    }
    const bin = path.dirname(this.settings.shell[0] ?? '');
    if (this.settings.shell[0] && path.isAbsolute(this.settings.shell[0])) {
      const delimiter = this.platform === 'win32' ? ';' : ':';
      env.PATH = [bin, env.PATH].filter(Boolean).join(delimiter);
    }
    return {
      ...env,
      ...meta.env,
      ...extra,
      HOME: `${dir}/home`,
      TMPDIR: `${dir}/tmp`,
      TEMP: `${dir}/tmp`,
      TMP: `${dir}/tmp`,
      OPENDUET_COMPUTER: dir,
    };
  }

  /** The script with words this machine's shell lacks taken out. */
  private portableScript(script: string): string {
    // `setsid` is util-linux's; busybox-w32 and macOS have none. Without it the
    // output keeper shares the command's group, which only matters to a kill.
    return this.platform === 'linux' ? script : script.replaceAll('setsid -w sh -c', 'sh -c');
  }

  async exec(handle: SandboxHandle, spec: ExecSpec, signal: AbortSignal): Promise<ExecOutcome> {
    if (!Number.isInteger(spec.timeoutMs) || spec.timeoutMs <= 0)
      throw new SandboxAdapterRefusal('a command timeout must be a positive number of ms');
    if (!spec.cwd.startsWith('/'))
      throw new SandboxAdapterRefusal('a working directory must be absolute');
    if (spec.stdin?.byteLength)
      throw new SandboxAdapterRefusal('the local adapter takes a command without stdin');
    let dir: string;
    let meta: Meta;
    let cwd: string;
    try {
      ({ dir, meta } = await this.existing(handle));
      cwd = this.hostPath(dir, spec.cwd) ?? spec.cwd;
      await mkdir(cwd, { recursive: true });
    } catch (error) {
      if (error instanceof SandboxAdapterRefusal || error instanceof SandboxGone) throw error;
      throw new SandboxStartRefused(`the command was not started: ${describe(error)}`);
    }
    const words = spec.argv.map((word) => this.translate(dir, word));
    const argv =
      words[0] === '/bin/sh' && words[1] === '-c' && words[2] !== undefined
        ? [...this.settings.shell, '-c', this.portableScript(words[2]), ...words.slice(3)]
        : [...this.settings.shell, '-c', '"$@"', 'openduet-run', ...words];
    const [command, ...args] = argv as [string, ...string[]];
    const started = Date.now();
    return new Promise<ExecOutcome>((resolve, reject) => {
      let child: ChildProcess;
      try {
        child = spawn(command, args, {
          cwd,
          env: this.commandEnv(dir, meta, spec.env),
          stdio: ['ignore', 'pipe', 'pipe'],
          detached: this.platform !== 'win32',
          windowsHide: true,
        });
      } catch (error) {
        reject(new SandboxStartRefused(`the shell could not be started: ${describe(error)}`));
        return;
      }
      const chunks: Buffer[] = [];
      let kept = 0;
      let total = 0;
      const take = (chunk: Buffer) => {
        total += chunk.byteLength;
        if (kept >= spec.maxOutputBytes) return;
        const part = chunk.subarray(0, spec.maxOutputBytes - kept);
        chunks.push(part);
        kept += part.byteLength;
      };
      child.stdout?.on('data', take);
      child.stderr?.on('data', take);
      let timedOut = false;
      let aborted = false;
      const kill = () => killTree(child, this.platform);
      const timer = setTimeout(() => {
        timedOut = true;
        kill();
      }, spec.timeoutMs);
      const onAbort = () => {
        aborted = true;
        kill();
      };
      signal.addEventListener('abort', onAbort, { once: true });
      let spawned = false;
      child.once('spawn', () => {
        spawned = true;
      });
      const done = () => {
        clearTimeout(timer);
        signal.removeEventListener('abort', onAbort);
      };
      child.once('error', (error) => {
        done();
        if (!spawned)
          reject(new SandboxStartRefused(`the shell could not be started: ${describe(error)}`));
        else reject(new SandboxTransportError(`the command was lost: ${describe(error)}`, 'yes'));
      });
      child.once('close', (code, sig) => {
        done();
        if (aborted && !timedOut) {
          reject(new SandboxTransportError('the command was abandoned', 'yes'));
          return;
        }
        const output = new Uint8Array(Buffer.concat(chunks));
        resolve({
          started: 'yes',
          state: timedOut ? 'killed' : code === null ? 'lost' : 'exited',
          exitCode: timedOut ? null : code,
          signal: timedOut ? 'SIGKILL' : (sig ?? null),
          timedOut,
          durationMs: Date.now() - started,
          output,
          totalBytes: total,
          captureLimited: total > output.byteLength,
        });
      });
    });
  }

  reattach(handle: SandboxHandle, marker: string, signal: AbortSignal) {
    return reattachByMarker(this, handle, marker, signal);
  }

  async putFiles(
    handle: SandboxHandle,
    files: AsyncIterable<{ path: string; bytes: Uint8Array; mode: number }>,
    signal: AbortSignal,
  ): Promise<void> {
    const { dir } = await this.existing(handle);
    for await (const file of files) {
      signal.throwIfAborted();
      if (file.bytes.byteLength > this.capabilities.maxUploadBytes)
        throw new SandboxAdapterRefusal('a file above the upload limit');
      const relative = [SANDBOX_WORKDIR, LOCAL_SANDBOX_HOME]
        .map((root) => (file.path.startsWith(`${root}/`) ? file.path.slice(root.length + 1) : ''))
        .find(Boolean);
      if (!relative || relative.split('/').some((part) => !part || part === '..' || part === '.'))
        throw new SandboxAdapterRefusal(
          `an upload goes under /work or the home directory: ${file.path}`,
        );
      const target = this.hostPath(dir, file.path);
      if (!target) throw new SandboxAdapterRefusal(`not a computer path: ${file.path}`);
      await mkdir(path.posix.dirname(target), { recursive: true });
      await writeFile(target, file.bytes);
      if (this.platform !== 'win32') await chmod(target, (file.mode & 0o111) !== 0 ? 0o755 : 0o644);
    }
  }

  async listFiles(handle: SandboxHandle, root: string, signal: AbortSignal): Promise<FileEntry[]> {
    const dir = this.dir(handle);
    const base = root.replace(/\/+$/, '') || '/';
    if (!base.startsWith('/')) throw new SandboxAdapterRefusal('a listing root must be absolute');
    const host = this.hostPath(dir, base);
    if (!host) throw new SandboxFileNotFound(`no such directory: ${root}`);
    const top = await stat(host).catch(() => null);
    if (!top?.isDirectory()) throw new SandboxFileNotFound(`no such directory: ${root}`);
    const entries: FileEntry[] = [];
    const walk = async (relative: string): Promise<void> => {
      signal.throwIfAborted();
      const names = await readdir(relative ? `${host}/${relative}` : host);
      for (const name of names.sort()) {
        const rel = relative ? `${relative}/${name}` : name;
        const info = await lstat(`${host}/${rel}`).catch(() => null);
        if (!info) continue;
        if (!info.isFile() && !info.isDirectory() && !info.isSymbolicLink())
          throw new SandboxAdapterRefusal(`the listing holds an entry that is no file: ${rel}`);
        if (entries.length >= LISTING_LIMIT)
          throw new SandboxAdapterRefusal('the listing is larger than the adapter reads');
        entries.push({
          path: rel,
          size: info.isFile() ? info.size : 0,
          mode: info.mode & 0o777,
          symlink: info.isSymbolicLink(),
          directory: info.isDirectory(),
          stamp: `${info.mtimeMs}:${info.ctimeMs}:${info.ino}`,
        });
        if (info.isDirectory()) await walk(rel);
      }
    };
    await walk('');
    return entries;
  }

  async getFile(
    handle: SandboxHandle,
    file: string,
    maxBytes: number,
    signal: AbortSignal,
  ): Promise<Uint8Array> {
    signal.throwIfAborted();
    if (!file.startsWith('/')) throw new SandboxAdapterRefusal('a file path must be absolute');
    if (!Number.isSafeInteger(maxBytes) || maxBytes < 0)
      throw new SandboxAdapterRefusal('a read needs a byte limit');
    const host = this.hostPath(this.dir(handle), file);
    if (!host) throw new SandboxFileNotFound(`no such file: ${file}`);
    const info = await lstat(host).catch(() => null);
    if (!info?.isFile()) throw new SandboxFileNotFound(`no such file: ${file}`);
    const handleFile = await open(host, 'r');
    try {
      const buffer = Buffer.alloc(Math.min(maxBytes, info.size));
      const { bytesRead } = await handleFile.read(buffer, 0, buffer.byteLength, 0);
      return new Uint8Array(buffer.subarray(0, bytesRead));
    } finally {
      await handleFile.close();
    }
  }

  /** Nothing to suspend: the folder stays, and processes it started keep running. */
  async pause(handle: SandboxHandle, signal: AbortSignal): Promise<{ resumeRef: string }> {
    signal.throwIfAborted();
    const { dir, meta } = await this.existing(handle);
    await this.saveMeta(dir, { ...meta, paused: true });
    return { resumeRef: handle.providerSandboxId };
  }

  async resume(resumeRef: string, _spec: SandboxSpec, signal: AbortSignal): Promise<SandboxHandle> {
    signal.throwIfAborted();
    const handle = { providerSandboxId: resumeRef, imageDigest: null, region: null };
    const { dir, meta } = await this.existing(handle);
    await this.saveMeta(dir, { ...meta, paused: false });
    return handle;
  }

  async destroy(handle: SandboxHandle, signal: AbortSignal): Promise<void> {
    signal.throwIfAborted();
    await rm(this.dir(handle), { recursive: true, force: true });
  }

  async inspect(handle: SandboxHandle, signal: AbortSignal) {
    signal.throwIfAborted();
    const meta = await this.meta(this.dir(handle));
    if (!meta) return 'gone' as const;
    return meta.paused ? ('paused' as const) : ('running' as const);
  }

  async reconcile(
    project: string,
    live: ReadonlySet<string>,
    signal: AbortSignal,
    connection: string | null,
  ): Promise<string[]> {
    const names = await readdir(this.root).catch(() => [] as string[]);
    const destroyed: string[] = [];
    for (const id of names) {
      signal.throwIfAborted();
      if (!ID.test(id) || live.has(id)) continue;
      const meta = await this.meta(this.dir(id));
      if (!meta || !ownedLabels(meta.labels, project, connection)) continue;
      const session = meta.labels['openduet.session'];
      if (session && live.has(session)) continue;
      await rm(this.dir(id), { recursive: true, force: true });
      destroyed.push(id);
    }
    return destroyed;
  }

  async desktopCommand(command: DesktopCommand, signal: AbortSignal): Promise<Uint8Array> {
    const desktop = this.settings.desktop;
    if (!desktop || !this.capabilities.desktop)
      throw new SandboxAdapterRefusal('this computer has no screen the tools can use');
    const request = JSON.stringify({ ...command, frame: LOCAL_DESKTOP });
    return new Promise<Uint8Array>((resolve, reject) => {
      const child = spawn(desktop.python, ['-I', desktop.helper], {
        stdio: ['pipe', 'pipe', 'pipe'],
        windowsHide: true,
      });
      const out: Buffer[] = [];
      const err: Buffer[] = [];
      child.stdout.on('data', (chunk: Buffer) => out.push(chunk));
      child.stderr.on('data', (chunk: Buffer) => err.push(chunk));
      const timer = setTimeout(() => killTree(child, this.platform), DESKTOP_TIMEOUT_MS);
      const onAbort = () => killTree(child, this.platform);
      signal.addEventListener('abort', onAbort, { once: true });
      child.once('error', (error) => {
        clearTimeout(timer);
        signal.removeEventListener('abort', onAbort);
        reject(new SandboxTransportError(`the desktop helper did not start: ${describe(error)}`));
      });
      child.once('close', (code) => {
        clearTimeout(timer);
        signal.removeEventListener('abort', onAbort);
        if (code === 0) resolve(new Uint8Array(Buffer.concat(out)));
        else {
          const message = Buffer.concat(err).toString('utf8').trim().split('\n').pop() ?? '';
          reject(
            code === 2
              ? new SandboxAdapterRefusal(message || 'the desktop refused the step')
              : new SandboxTransportError(`the desktop step failed: ${message || `exit ${code}`}`),
          );
        }
      });
      child.stdin.end(request);
    });
  }
}

/** End a command and everything it started. */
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
    process.kill(-child.pid, 'SIGKILL');
  } catch {
    child.kill('SIGKILL');
  }
  setTimeout(() => child.kill('SIGKILL'), KILL_GRACE_MS).unref();
}

const describe = (error: unknown) => (error instanceof Error ? error.message : String(error));

/** One host per root, so every connection shares it. */
const hosts = new Map<string, LocalSandboxHost>();
export function localSandboxHost(settings: LocalSandboxSettings): LocalSandboxHost {
  const key = `${settings.root}\0${settings.shell.join('\0')}\0${settings.desktop?.helper ?? ''}`;
  let host = hosts.get(key);
  if (!host) {
    host = new LocalSandboxHost(settings);
    hosts.set(key, host);
  }
  return host;
}
