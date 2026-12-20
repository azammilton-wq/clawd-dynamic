/**
 * The Outlook reader Claude Code is given when OPENDUET_OUTLOOK=on: a Python
 * MCP server that reads Outlook classic through its COM interface and has no
 * tool that sends, replies, moves, deletes or changes anything.
 */
import { fileURLToPath } from 'node:url';
import type { Env } from '../../env.ts';
import type { McpServer } from './adapter.ts';

export const OUTLOOK_SCRIPT = fileURLToPath(
  new URL('../../../../../tools/outlook-mcp/outlook_mcp.py', import.meta.url),
);

export function outlookServer(
  env: Pick<Env, 'OPENDUET_OUTLOOK_PYTHON' | 'OPENDUET_OUTLOOK_SCRIPT' | 'OPENDUET_HERMES_PYTHON'>,
): McpServer {
  return {
    command: env.OPENDUET_OUTLOOK_PYTHON ?? env.OPENDUET_HERMES_PYTHON ?? 'python',
    // -I: the reader runs isolated from the folder it is started in.
    args: ['-I', env.OPENDUET_OUTLOOK_SCRIPT ?? OUTLOOK_SCRIPT],
    env: { PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1' },
  };
}
