/**
 * The chat's folder as a fence, for Claude Code's PreToolUse hook. A file tool
 * aimed outside the folders a run may use, or a command that names a path
 * outside them, is not run on its own: it is put to the person as a permission
 * card (the hook answers "ask", and Claude Code asks OpenDuet's permission
 * prompt). Inside them, nothing changes.
 *
 * It reads what Claude Code is about to do, so it is a fence and not a wall: a
 * command can build a path the hook cannot see. It keeps the ordinary steps of
 * a chat inside its folder and makes the person see any that are not.
 *
 *   bun fence.ts --root <folder> [--root <folder> ...]
 */
import path from 'node:path';

type HookInput = { tool_name?: string; tool_input?: Record<string, unknown>; cwd?: string };

const FILE_FIELDS = ['file_path', 'path', 'notebook_path'];

/** A Windows path in any of the spellings a command may use, made comparable. */
export function normal(value: string, platform: NodeJS.Platform): string {
  if (platform !== 'win32') return path.posix.resolve(value);
  let text = value.trim().replace(/^["']|["']$/g, '');
  // Git Bash and Cygwin spellings of a drive: /c/Users, /cygdrive/c/Users.
  const msys = text.match(/^\/(?:cygdrive\/)?([a-zA-Z])(\/.*|$)/);
  if (msys) text = `${msys[1]}:${msys[2] || '/'}`;
  return path.win32.resolve(text).toLowerCase();
}

export function inside(target: string, roots: readonly string[], platform: NodeJS.Platform) {
  const sep = platform === 'win32' ? '\\' : '/';
  const at = normal(target, platform);
  return roots.some((root) => {
    const base = normal(root, platform);
    return at === base || at.startsWith(base.endsWith(sep) ? base : base + sep);
  });
}

/** Paths a command names outright: drive paths, Git Bash drive paths, home and parent hops. */
export function namedPaths(command: string, platform: NodeJS.Platform): string[] {
  const found: string[] = [];
  const pattern =
    platform === 'win32'
      ? /(?:[a-zA-Z]:[\\/][^\s"'|&;<>]*|\/(?:cygdrive\/)?[a-zA-Z]\/[^\s"'|&;<>]*|~[\\/][^\s"'|&;<>]*|%USERPROFILE%[^\s"'|&;<>]*|\$HOME\/[^\s"'|&;<>]*)/g
      : /(?:\/[^\s"'|&;<>]+|~\/[^\s"'|&;<>]*|\$HOME\/[^\s"'|&;<>]*)/g;
  for (const match of command.matchAll(pattern)) found.push(match[0]);
  return found;
}

const PLAIN_DEVICES = /^(\/dev\/null|nul|NUL|\/tmp\/?.*)$/;

export function fenceDecision(
  input: HookInput,
  roots: readonly string[],
  platform: NodeJS.Platform = process.platform,
  home = process.env.USERPROFILE ?? process.env.HOME ?? '',
): { ask: false } | { ask: true; reason: string } {
  const cwd = input.cwd ?? roots[0] ?? '.';
  const tool = input.tool_name ?? '';
  const args = input.tool_input ?? {};
  const resolveFrom = (value: string) => {
    let text = value;
    if (/^~[\\/]/.test(text)) text = path.join(home, text.slice(2));
    if (/^%USERPROFILE%/i.test(text)) text = home + text.slice('%USERPROFILE%'.length);
    if (/^\$HOME\//.test(text)) text = path.join(home, text.slice(6));
    const absolute =
      platform === 'win32'
        ? /^[a-zA-Z]:[\\/]/.test(text) || /^\/(?:cygdrive\/)?[a-zA-Z]\//.test(text)
        : text.startsWith('/');
    return absolute ? text : (platform === 'win32' ? path.win32 : path.posix).join(cwd, text);
  };
  const outside = (value: string) =>
    !PLAIN_DEVICES.test(value) && !inside(resolveFrom(value), roots, platform);

  if (tool === 'Bash') {
    const command = String(args.command ?? '');
    const away = namedPaths(command, platform).filter(outside);
    // Climbing out of the folder with ../ is a path outside it too.
    const climbs = /(^|[\s"'=])\.\.([\\/\s;&|]|$)/.test(command);
    if (away.length || climbs)
      return {
        ask: true,
        reason: `This command reaches outside the chat's folder: ${(away.length ? away : ['..']).slice(0, 3).join(', ')}`,
      };
    return { ask: false };
  }
  for (const field of FILE_FIELDS) {
    const value = args[field];
    if (typeof value === 'string' && value && outside(value))
      return { ask: true, reason: `${tool} outside the chat's folder: ${value}` };
  }
  return { ask: false };
}

if (import.meta.main) {
  const roots: string[] = [];
  const argv = process.argv.slice(2);
  for (let i = 0; i < argv.length; i++)
    if (argv[i] === '--root' && argv[i + 1]) roots.push(argv[++i] as string);
  const text = await new Response(Bun.stdin.stream()).text();
  let input: HookInput = {};
  try {
    input = JSON.parse(text) as HookInput;
  } catch {
    process.exit(0);
  }
  const decision = fenceDecision(input, roots.length ? roots : [input.cwd ?? process.cwd()]);
  if (decision.ask)
    process.stdout.write(
      JSON.stringify({
        hookSpecificOutput: {
          hookEventName: 'PreToolUse',
          permissionDecision: 'ask',
          permissionDecisionReason: decision.reason,
        },
      }),
    );
  process.exit(0);
}
