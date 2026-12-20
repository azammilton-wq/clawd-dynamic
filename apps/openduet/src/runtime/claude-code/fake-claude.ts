/**
 * A stand-in for the `claude` command in tests: it reads the prompt on stdin
 * and replies in Claude Code's stream-json lines, so no Claude account is used.
 *
 * FAKE_CLAUDE picks the run: `reply` (text, one tool call, a reply),
 * `signed-out` (the error Claude Code gives without a sign-in), `hang` (never
 * answers), `crash` (exits without a result). FAKE_CLAUDE_ECHO, when set, is a
 * file the prompt and environment are written to.
 */
import { writeFileSync } from 'node:fs';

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
