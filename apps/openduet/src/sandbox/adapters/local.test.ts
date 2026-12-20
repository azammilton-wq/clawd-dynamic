import { afterAll, describe, expect, test } from 'bun:test';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { sandboxLabels } from '../manifest.ts';
import { markCommand } from '../marker.ts';
import type { SandboxSpec } from '../types.ts';
import { LOCAL_MARKER_ROOT, LocalSandboxHost, localShell } from './local.ts';

const root = mkdtempSync(path.join(tmpdir(), 'od-local-'));
afterAll(() => rmSync(root, { recursive: true, force: true }));

const signal = new AbortController().signal;
// On Windows the build points OPENDUET_LOCAL_SHELL at the bundled shell.
const host = new LocalSandboxHost({ root, shell: localShell(process.env.OPENDUET_LOCAL_SHELL) });
const spec = (session: string, connection = 'c1'): SandboxSpec => ({
  image: 'host',
  egress: { kind: 'open' },
  region: null,
  lifetimeSeconds: 3600,
  idleSeconds: null,
  workdir: '/work',
  labels: sandboxLabels({ project: 'portable', connection, space: 's1', session }),
  env: { LANG: 'C.UTF-8' },
});
const text = (bytes: Uint8Array) => new TextDecoder().decode(bytes);
const run = (argv: string[], timeoutMs = 10_000) => ({
  marker: 'unused',
  argv,
  cwd: '/work',
  timeoutMs,
  maxOutputBytes: 4096,
});

describe('the local computer', () => {
  test('a computer is a folder, and its paths are the usual ones', async () => {
    const handle = await host.create(spec('sess1'), signal);
    expect(await host.inspect(handle, signal)).toBe('running');
    const out = await host.exec(
      handle,
      run(['/bin/sh', '-c', 'pwd; echo hi > /work/a.txt; echo $HOME']),
      signal,
    );
    expect(out.exitCode).toBe(0);
    const [pwd, home] = text(out.output).trim().split('\n');
    // Windows shells print their own spelling of the drive (/c/..., /cygdrive/c/...).
    if (process.platform === 'win32') expect(pwd).toEndWith(`/${handle.providerSandboxId}/work`);
    else expect(pwd).toBe(`${root}/${handle.providerSandboxId}/work`);
    if (process.platform === 'win32') expect(home).toEndWith(`/${handle.providerSandboxId}/home`);
    else expect(home).toBe(`${root}/${handle.providerSandboxId}/home`);
    expect(text(await host.getFile(handle, '/work/a.txt', 100, signal))).toBe('hi\n');
  });

  test('a command never sees the service environment', async () => {
    process.env.OPENDUET_MASTER_KEY = 'secret-value';
    const handle = await host.create(spec('sess2'), signal);
    const out = await host.exec(handle, run(['/bin/sh', '-c', 'env']), signal);
    expect(text(out.output)).not.toContain('secret-value');
    expect(text(out.output)).toContain('LANG=C.UTF-8');
    delete process.env.OPENDUET_MASTER_KEY;
  });

  test('the marker wrapper runs once and is read back after', async () => {
    const handle = await host.create(spec('sess3'), signal);
    const argv = markCommand(LOCAL_MARKER_ROOT, 'act1', ['sh', '-c', 'echo done; exit 3']);
    const first = await host.exec(handle, { ...run(argv), marker: 'act1' }, signal);
    expect(first.exitCode).toBe(3);
    const again = await host.exec(handle, { ...run(argv), marker: 'act1' }, signal);
    expect(again.exitCode).toBe(111);
    const back = await host.reattach(handle, 'act1', signal);
    expect(back).toMatchObject({ state: 'exited', exitCode: 3 });
    const out = await host.getFile(handle, `${LOCAL_MARKER_ROOT}/act1/out`, 100, signal);
    expect(text(out)).toBe('done\n');
  });

  test('a command past its time is killed', async () => {
    const handle = await host.create(spec('sess4'), signal);
    const out = await host.exec(handle, run(['/bin/sh', '-c', 'sleep 30'], 300), signal);
    expect(out).toMatchObject({ state: 'killed', timedOut: true });
  });

  test('files go in under /work and the home, and are listed', async () => {
    const handle = await host.create(spec('sess5'), signal);
    async function* files() {
      yield { path: '/work/d/x.py', bytes: new TextEncoder().encode('print(1)'), mode: 0o755 };
      yield { path: '/home/agent/.rc', bytes: new TextEncoder().encode('x'), mode: 0o644 };
    }
    await host.putFiles(handle, files(), signal);
    const listed = await host.listFiles(handle, '/work', signal);
    expect(listed.map((each) => each.path)).toEqual(['d', 'd/x.py']);
    // Windows keeps no execute bit.
    if (process.platform !== 'win32') expect(listed[1]?.mode).toBe(0o755);
    async function* outside() {
      yield { path: '/etc/passwd', bytes: new Uint8Array(1), mode: 0o644 };
    }
    await expect(host.putFiles(handle, outside(), signal)).rejects.toThrow('an upload goes under');
  });

  test('pause and resume keep the folder; reconcile ends only what is not live', async () => {
    const kept = await host.create(spec('live-sess', 'c9'), signal);
    const stray = await host.create(spec('dead-sess', 'c9'), signal);
    const other = await host.create(spec('dead-sess', 'c8'), signal);
    const { resumeRef } = await host.pause!(kept, signal);
    expect(await host.inspect(kept, signal)).toBe('paused');
    await host.resume!(resumeRef, spec('live-sess', 'c9'), signal);
    expect(await host.inspect(kept, signal)).toBe('running');
    const ended = await host.reconcile('portable', new Set(['live-sess']), signal, 'c9');
    expect(ended).toEqual([stray.providerSandboxId]);
    expect(await host.inspect(stray, signal)).toBe('gone');
    expect(await host.inspect(other, signal)).toBe('running');
  });

  test('a busybox shell is started as busybox sh', () => {
    expect(localShell('C:/od/bin/busybox.exe')).toEqual(['C:/od/bin/busybox.exe', 'sh']);
    expect(localShell(undefined)).toEqual(['/bin/sh']);
  });

  test('a folder with a space is refused', () => {
    expect(() => new LocalSandboxHost({ root: '/tmp/a b', shell: ['/bin/sh'] })).toThrow(
      'no spaces',
    );
  });

  test('there is no screen unless a helper is set, on Windows', () => {
    expect(host.capabilities.desktop).toBe(false);
    const windows = new LocalSandboxHost({
      root,
      shell: ['/bin/sh'],
      desktop: { python: 'python.exe', helper: 'h.py' },
      platform: 'win32',
    });
    expect(windows.capabilities.desktop).toBe(true);
  });
});
