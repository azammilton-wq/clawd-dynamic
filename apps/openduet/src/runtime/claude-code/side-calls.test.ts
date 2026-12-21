import { afterEach, expect, test } from 'bun:test';
import { mkdtemp } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import {
  noModelService,
  readSideResult,
  SIDE_MODEL,
  type SideCalls,
  type SideRunner,
  sideArgs,
  sideRequest,
  startSideCalls,
  withSideCalls,
} from './side-calls.ts';

const RESULT = (extra: object) =>
  JSON.stringify({
    type: 'result',
    subtype: 'success',
    is_error: false,
    result: 'Hello there.',
    usage: { input_tokens: 3, cache_creation_input_tokens: 10, output_tokens: 4 },
    modelUsage: { 'claude-haiku-5-5': {} },
    ...extra,
  });

let open: SideCalls | null = null;
afterEach(async () => {
  await open?.close();
  open = null;
});

test('a chat body becomes one tool-free run: system apart, a conversation set out by turn', () => {
  const single = sideRequest({
    model: 'whatever-model',
    messages: [
      { role: 'system', content: 'Extract facts.' },
      { role: 'user', content: [{ type: 'text', text: 'I work day shift.' }] },
    ],
  });
  expect(single).toEqual({
    model: SIDE_MODEL,
    system: 'Extract facts.',
    prompt: 'I work day shift.',
    schema: null,
  });
  const convo = sideRequest({
    model: 'sonnet',
    messages: [
      { role: 'user', content: 'Hi' },
      { role: 'assistant', content: 'Hello' },
      { role: 'user', content: 'Again' },
    ],
  });
  if ('refused' in convo) throw new Error(convo.refused);
  expect(convo.model).toBe('sonnet');
  expect(convo.prompt).toBe('[user]\nHi\n\n[assistant]\nHello\n\n[user]\nAgain\n\n[assistant]\n');
});

test('tools, pictures and unknown roles are refused', () => {
  const messages = [{ role: 'user', content: 'x' }];
  expect(sideRequest({ messages, tools: [{ type: 'function' }] })).toEqual({
    refused: 'tools_not_supported',
  });
  expect(
    sideRequest({ messages: [{ role: 'user', content: [{ type: 'image_url', image_url: {} }] }] }),
  ).toEqual({ refused: 'unsupported_content' });
  expect(sideRequest({ messages: [{ role: 'tool', content: 'x' }] })).toEqual({
    refused: 'unsupported_role',
  });
});

test('the run has no tools, no MCP servers, no settings and no saved session', () => {
  const args = sideArgs(
    { model: SIDE_MODEL, system: 's', prompt: 'p', schema: { type: 'object' } },
    '/tmp/s.txt',
  );
  expect(args).toEqual([
    '-p',
    '--output-format',
    'json',
    '--model',
    SIDE_MODEL,
    '--tools',
    '',
    '--strict-mcp-config',
    '--setting-sources',
    '',
    '--no-session-persistence',
    '--system-prompt-file',
    '/tmp/s.txt',
    '--json-schema',
    '{"type":"object"}',
  ]);
});

test('a schema answer comes back as its JSON; usage counts cached input', () => {
  const request = { model: SIDE_MODEL, system: 's', prompt: 'p', schema: { type: 'object' } };
  expect(readSideResult(RESULT({ structured_output: { facts: ['a'] } }), request)).toEqual({
    text: '{"facts":["a"]}',
    inputTokens: 13,
    outputTokens: 4,
    model: 'claude-haiku-5-5',
  });
  expect(() =>
    readSideResult(RESULT({ is_error: true, result: 'Not logged in' }), request),
  ).toThrow('Not logged in');
});

async function serve(run: SideRunner, command: string | null = '/bin/claude') {
  open = await startSideCalls({
    command: () => command,
    workDir: await mkdtemp(path.join(tmpdir(), 'side-')),
    run,
  });
  return open;
}

const post = (side: SideCalls, body: object, token = side.token) =>
  fetch(`${side.baseUrl}/chat/completions`, {
    method: 'POST',
    headers: { authorization: `Bearer ${token}`, 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });

test('the endpoint answers chat completions, plain and streamed, only with its token', async () => {
  const seen: { args: string[]; stdin: string }[] = [];
  const side = await serve(async (_command, args, stdin) => {
    seen.push({ args, stdin });
    return { code: 0, stdout: RESULT({}), stderr: '' };
  });
  expect(side.baseUrl).toMatch(/^http:\/\/127\.0\.0\.1:\d+\/v1$/);
  const messages = [{ role: 'user', content: 'Say hello' }];
  expect((await post(side, { messages }, 'wrong')).status).toBe(401);

  const plain = await post(side, { model: SIDE_MODEL, messages });
  expect(plain.status).toBe(200);
  const json = (await plain.json()) as {
    choices: { message: { content: string } }[];
    usage: { total_tokens: number };
  };
  expect(json.choices[0]?.message.content).toBe('Hello there.');
  expect(json.usage.total_tokens).toBe(17);
  expect(seen[0]?.stdin).toBe('Say hello');

  const streamed = await post(side, { model: SIDE_MODEL, messages, stream: true });
  expect(streamed.headers.get('content-type')).toContain('text/event-stream');
  const text = await streamed.text();
  expect(text).toContain('"content":"Hello there."');
  expect(text).toContain('"total_tokens":17');
  expect(text.trim().endsWith('data: [DONE]')).toBe(true);
});

test('without Claude Code the endpoint says so; a failed run names why', async () => {
  const missing = await serve(async () => ({ code: 0, stdout: '', stderr: '' }), null);
  const response = await post(missing, { messages: [{ role: 'user', content: 'x' }] });
  expect(response.status).toBe(503);
  expect(JSON.stringify(await response.json())).toContain('claude_code_missing');
  await missing.close();
  open = null;
  const failing = await serve(async () => ({ code: 1, stdout: '', stderr: 'Not logged in' }));
  const failed = await post(failing, { messages: [{ role: 'user', content: 'x' }] });
  expect(failed.status).toBe(502);
  expect(JSON.stringify(await failed.json())).toContain('Not logged in');
});

test('side calls are used only when no model service is set, and keep review off', () => {
  expect(noModelService({})).toBe(true);
  expect(noModelService({ ANTHROPIC_API_KEY: 'k' })).toBe(false);
  const env = withSideCalls(
    { OPENDUET_DEFAULT_PROVIDER: 'fireworks', OPENDUET_DEFAULT_MODEL: 'x' },
    { baseUrl: 'http://127.0.0.1:1/v1', token: 't' },
  );
  expect(env).toMatchObject({
    OPENAI_COMPAT_BASE_URL: 'http://127.0.0.1:1/v1',
    OPENAI_COMPAT_API_KEY: 't',
    OPENDUET_DEFAULT_PROVIDER: 'openai-compatible',
    OPENDUET_DEFAULT_MODEL: SIDE_MODEL,
    OPENDUET_REVIEW_MODEL: 'off',
    OPENDUET_MODEL_TRIAGE: 'off',
  });
});
