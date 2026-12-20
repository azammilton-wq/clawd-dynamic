/**
 * A stand-in for the `claude` command in tests: it reads the prompt on stdin
 * and replies in Claude Code's stream-json lines, so no Claude account is used.
 *
 * FAKE_CLAUDE picks the run: `reply` (text, one tool call, a reply),
 * `signed-out` (the error Claude Code gives without a sign-in), `hang` (never
 * answers), `crash` (exits without a result), `mcp` (starts the MCP servers
 * --mcp-config names, asks the permission prompt about an Outlook search the
 * way Claude Code would, shows a mail, and saves a file in its folder).
 * FAKE_CLAUDE_ECHO, when set, is a file the prompt and environment are written to.
 */
import { spawn } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { createInterface } from 'node:readline';

const mode = process.env.FAKE_CLAUDE ?? 'reply';
const argv = process.argv.slice(2);
if (argv[0] === '--version') {
  process.stdout.write('9.9.9 (Claude Code)\n');
  process.exit(0);
}
if (argv[0] === 'auth' && argv[1] === 'status') {
  const signedIn = mode !== 'signed-out';
  process.stdout.write(
    `${JSON.stringify({ loggedIn: signedIn, authMethod: signedIn ? 'claude.ai' : 'none' })}\n`,
  );
  process.exit(signedIn ? 0 : 1);
}
const prompt = await new Response(Bun.stdin.stream()).text();
if (process.env.FAKE_CLAUDE_ECHO)
  writeFileSync(
    process.env.FAKE_CLAUDE_ECHO,
    JSON.stringify({ prompt, args: process.argv.slice(2), env: process.env, cwd: process.cwd() }),
  );

const say = (value: unknown) => process.stdout.write(`${JSON.stringify(value)}\n`);
say({ type: 'system', subtype: 'init', session_id: 'fake', model: 'claude-fake', tools: ['Bash'] });

if (mode === 'hang') await new Promise(() => {});
if (mode === 'crash') {
  process.stderr.write('something broke\n');
  process.exit(3);
}
if (mode === 'signed-out') {
  say({
    type: 'assistant',
    message: { id: 'm0', content: [{ type: 'text', text: 'Not logged in · Please run /login' }] },
  });
  say({
    type: 'result',
    subtype: 'success',
    is_error: true,
    result: 'Not logged in · Please run /login',
    num_turns: 1,
  });
  process.exit(1);
}

if (mode === 'mcp') {
  const config = JSON.parse(readFileSync(argv[argv.indexOf('--mcp-config') + 1] ?? '', 'utf8')) as {
    mcpServers: Record<string, { command: string; args: string[]; env?: Record<string, string> }>;
  };
  const server = config.mcpServers.openduet;
  if (!server) throw new Error('no openduet server');
  const child = spawn(server.command, server.args, {
    env: { ...process.env, ...server.env },
    stdio: ['pipe', 'pipe', 'inherit'],
  });
  const waiting = new Map<number, (value: { result?: { content: { text: string }[] } }) => void>();
  createInterface({ input: child.stdout }).on('line', (line) => {
    const message = JSON.parse(line) as { id: number };
    waiting.get(message.id)?.(message as never);
  });
  let next = 1;
  const rpc = (method: string, params: unknown) =>
    new Promise<{ result?: { content: { text: string }[] } }>((resolve) => {
      const id = next++;
      waiting.set(id, resolve);
      child.stdin.write(`${JSON.stringify({ jsonrpc: '2.0', id, method, params })}\n`);
    });
  await rpc('initialize', { protocolVersion: '2025-06-18', capabilities: {} });
  // Claude Code asks the permission prompt tool it was given about a tool it was not.
  if (argv[argv.indexOf('--permission-prompt-tool') + 1] !== 'mcp__openduet__approve')
    throw new Error('no permission prompt tool');
  const asked = await rpc('tools/call', {
    name: 'approve',
    arguments: { tool_name: 'mcp__outlook__search_mail', input: { query: 'invoice' } },
  });
  const decision = JSON.parse(asked.result?.content[0]?.text ?? '{}') as { behavior?: string };
  const mail = {
    subject: 'Re: Invoice 4471',
    from: 'Vendor <ap@vendor.test>',
    to: 'me@rsgt.test',
    body: 'Please find the invoice attached.',
    kind: 'received',
  };
  await rpc('tools/call', { name: 'show_mail', arguments: mail });
  say({
    type: 'assistant',
    message: {
      id: 'm1',
      content: [
        { type: 'tool_use', id: 'toolu_mail', name: 'mcp__openduet__show_mail', input: mail },
      ],
    },
  });
  say({
    type: 'user',
    message: {
      content: [{ type: 'tool_result', tool_use_id: 'toolu_mail', content: 'Shown.' }],
    },
  });
  writeFileSync('invoices.csv', 'vendor,amount\nVendor,4471\n');
  child.kill();
  const answer = `Outlook search was ${decision.behavior === 'allow' ? 'allowed' : 'denied'}. Saved invoices.csv.`;
  say({ type: 'result', subtype: 'success', is_error: false, result: answer, num_turns: 1 });
  process.exit(0);
}

const delta = (text: string) =>
  say({
    type: 'stream_event',
    event: { type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text } },
  });
say({ type: 'stream_event', event: { type: 'message_start', message: { id: 'm1' } } });
delta('Let me ');
delta('check.');
say({
  type: 'assistant',
  message: {
    id: 'm1',
    content: [
      { type: 'text', text: 'Let me check.' },
      { type: 'tool_use', id: 'toolu_1', name: 'Bash', input: { command: 'ls' } },
    ],
  },
});
say({
  type: 'user',
  message: {
    content: [
      {
        type: 'tool_result',
        tool_use_id: 'toolu_1',
        content: [{ type: 'text', text: 'out.csv' }],
        is_error: false,
      },
    ],
  },
});
say({ type: 'stream_event', event: { type: 'message_start', message: { id: 'm2' } } });
delta('Done: out.csv is there.');
say({
  type: 'assistant',
  message: { id: 'm2', content: [{ type: 'text', text: 'Done: out.csv is there.' }] },
});
say({
  type: 'result',
  subtype: 'success',
  is_error: false,
  result: 'Done: out.csv is there.',
  num_turns: 2,
  total_cost_usd: 0.012,
  usage: { input_tokens: 120, output_tokens: 30, cache_read_input_tokens: 400 },
});
