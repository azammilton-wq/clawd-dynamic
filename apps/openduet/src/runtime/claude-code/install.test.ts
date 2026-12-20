import { describe, expect, test } from 'bun:test';
import { createHash } from 'node:crypto';
import { mkdtemp, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { configuredClaude } from './cli.ts';
import { claudePlatform, installClaudeInto } from './install.ts';

const BINARY = Buffer.from('the claude binary');
const sha = (bytes: Buffer) => createHash('sha256').update(bytes).digest('hex');

const downloads =
  (overrides: { version?: string; checksum?: string; binary?: Buffer } = {}) =>
  async (input: string | URL | Request) => {
    const url = String(input);
    if (url.endsWith('/latest')) return new Response(overrides.version ?? '2.1.353\n');
    if (url.endsWith('/2.1.353/manifest.json'))
      return Response.json({
        version: '2.1.353',
        platforms: { 'win32-x64': { checksum: overrides.checksum ?? sha(BINARY), size: 17 } },
      });
    if (url.endsWith('/2.1.353/win32-x64/claude.exe'))
      return new Response(overrides.binary ?? BINARY);
    return new Response('not found', { status: 404 });
  };

describe("Claude Code downloaded into OpenDuet's folder", () => {
  test('keeps the binary only when it matches the published checksum', async () => {
    const dir = await mkdtemp(path.join(tmpdir(), 'claude-install-'));
    const lines: string[] = [];
    const where = await installClaudeInto({
      dir,
      platform: 'win32',
      arch: 'x64',
      base: 'https://downloads.test/releases',
      fetch: downloads() as typeof fetch,
      log: (line) => lines.push(line),
    });
    expect(where).toBe(path.join(dir, 'claude.exe'));
    expect(await readFile(where)).toEqual(BINARY);
    expect(lines.at(-2)).toBe("Checksum matches Anthropic's manifest");

    const other = await mkdtemp(path.join(tmpdir(), 'claude-install-'));
    await expect(
      installClaudeInto({
        dir: other,
        platform: 'win32',
        arch: 'x64',
        fetch: downloads({ binary: Buffer.from('tampered') }) as typeof fetch,
      }),
    ).rejects.toThrow('did not match the checksum');
    await expect(readFile(path.join(other, 'claude.exe'))).rejects.toThrow();
  });

  test('refuses an error page in place of a version', async () => {
    await expect(
      installClaudeInto({
        dir: tmpdir(),
        platform: 'win32',
        arch: 'x64',
        fetch: downloads({ version: '<html>blocked</html>' }) as typeof fetch,
      }),
    ).rejects.toThrow('did not give a version');
  });

  test('names the build for this computer, and the copy OpenDuet keeps', () => {
    expect(claudePlatform('win32', 'x64')).toBe('win32-x64');
    expect(claudePlatform('win32', 'arm64')).toBe('win32-arm64');
    expect(claudePlatform('win32', 'ia32')).toBeNull();
    expect(
      configuredClaude({ OPENDUET_CLAUDE_INSTALL_DIR: 'C:\\OpenDuet\\data\\claude\\bin' }, 'win32'),
    ).toBe('C:\\OpenDuet\\data\\claude\\bin\\claude.exe');
    expect(
      configuredClaude({ OPENDUET_CLAUDE_PATH: '/x/claude', OPENDUET_CLAUDE_INSTALL_DIR: '/y' }),
    ).toBe('/x/claude');
    expect(configuredClaude({})).toBeUndefined();
  });
});

describe('files the person sent, in the chat folder', () => {
  test('are copied into uploads once, and a later edit is kept', async () => {
    const { copyUploads } = await import('./adapter.ts');
    const { writeFile } = await import('node:fs/promises');
    const cwd = await mkdtemp(path.join(tmpdir(), 'claude-uploads-'));
    const sheet = { id: 'file_1', name: 'spares list.xlsx', bytes: new Uint8Array([1, 2, 3]) };
    await copyUploads(cwd, [
      sheet,
      { id: 'file_2', name: 'spares list.xlsx', bytes: new Uint8Array([9]) },
      { id: 'file_3', name: '../x:y.txt', bytes: new Uint8Array([4]) },
    ]);
    expect([...(await readFile(path.join(cwd, 'uploads', 'spares list.xlsx')))]).toEqual([1, 2, 3]);
    expect([...(await readFile(path.join(cwd, 'uploads', 'file_2-spares list.xlsx')))]).toEqual([
      9,
    ]);
    expect([...(await readFile(path.join(cwd, 'uploads', '_x_y.txt')))]).toEqual([4]);
    await writeFile(path.join(cwd, 'uploads', 'spares list.xlsx'), 'edited');
    await copyUploads(cwd, [sheet]);
    expect(await readFile(path.join(cwd, 'uploads', 'spares list.xlsx'), 'utf8')).toBe('edited');
  });
});
