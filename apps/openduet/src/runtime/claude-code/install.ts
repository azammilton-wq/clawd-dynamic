/**
 * Claude Code put inside OpenDuet's own folder, the same way Anthropic's
 * installer gets it: the version `latest` names, that version's manifest, and
 * the binary for this computer, kept only if its SHA-256 is the one the
 * manifest gives. Nothing is registered in the person's profile and no script
 * runs; the binary is Anthropic's own, unchanged.
 */
import { createHash } from 'node:crypto';
import { chmod, mkdir, rename, rm, writeFile } from 'node:fs/promises';
import path from 'node:path';

export const CLAUDE_DOWNLOADS = 'https://downloads.claude.ai/claude-code-releases';

export function claudePlatform(
  platform: NodeJS.Platform = process.platform,
  arch: string = process.arch,
): string | null {
  const cpu = arch === 'arm64' ? 'arm64' : arch === 'x64' ? 'x64' : null;
  if (!cpu) return null;
  if (platform === 'win32') return `win32-${cpu}`;
  if (platform === 'darwin') return `darwin-${cpu}`;
  if (platform === 'linux') return `linux-${cpu}`;
  return null;
}

export const claudeBinaryName = (platform: NodeJS.Platform = process.platform) =>
  platform === 'win32' ? 'claude.exe' : 'claude';

export type InstallOptions = {
  /** The folder the binary goes in, such as data\claude\bin. */
  dir: string;
  platform?: NodeJS.Platform;
  arch?: string;
  base?: string;
  fetch?: typeof fetch;
  log?: (line: string) => void;
  signal?: AbortSignal;
};

/** Downloads Claude Code into `dir` and returns where it is. Throws with the reason. */
export async function installClaudeInto(options: InstallOptions): Promise<string> {
  const get = options.fetch ?? fetch;
  const base = (options.base ?? CLAUDE_DOWNLOADS).replace(/\/+$/, '');
  const log = options.log ?? (() => {});
  const platform = options.platform ?? process.platform;
  const target = claudePlatform(platform, options.arch);
  if (!target)
    throw new Error(`Claude Code has no build for ${platform} ${options.arch ?? process.arch}.`);

  const read = async (url: string) => {
    const response = await get(url, { signal: options.signal });
    if (!response.ok) throw new Error(`${url} answered ${response.status}`);
    return response;
  };
  log('Asking downloads.claude.ai for the latest version');
  const version = (await (await read(`${base}/latest`)).text()).trim();
  // An error page in place of a version is refused before it reaches a URL.
  if (!/^\d+\.\d+\.\d+(-[\w.]+)?$/.test(version))
    throw new Error(
      'downloads.claude.ai did not give a version. It may be blocked on this network, or not offered in this region.',
    );
  log(`Latest is ${version}; reading its manifest`);
  const manifest = (await (await read(`${base}/${version}/manifest.json`)).json()) as {
    platforms?: Record<string, { checksum?: string; size?: number; binary?: string }>;
  };
  const entry = manifest.platforms?.[target];
  const checksum = entry?.checksum?.toLowerCase();
  if (!checksum || !/^[0-9a-f]{64}$/.test(checksum))
    throw new Error(`The manifest for ${version} has no checksum for ${target}.`);
  const name = claudeBinaryName(platform);
  log(
    `Downloading Claude Code ${version} for ${target}${entry?.size ? ` (${Math.round(entry.size / 1e6)} MB)` : ''}`,
  );
  const bytes = Buffer.from(
    await (await read(`${base}/${version}/${target}/${name}`)).arrayBuffer(),
  );
  const actual = createHash('sha256').update(bytes).digest('hex');
  if (actual !== checksum)
    throw new Error(
      'The download did not match the checksum Anthropic published, so it was not kept.',
    );
  log("Checksum matches Anthropic's manifest");
  await mkdir(options.dir, { recursive: true });
  const final = path.join(options.dir, name);
  const partial = `${final}.download`;
  await writeFile(partial, bytes);
  if (platform !== 'win32') await chmod(partial, 0o755);
  await rm(final, { force: true });
  await rename(partial, final);
  log(`Installed at ${final}`);
  return final;
}
