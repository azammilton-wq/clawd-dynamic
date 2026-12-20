import { afterAll, describe, expect, test } from 'bun:test';
import { spawn } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { type AttemptBundle, attemptBundle, type RuntimeEvent } from '@openduet/contracts';
import { ClaudeCodeRuntimeAdapter, claudeArgs, failureReason, toolResultText } from './adapter.ts';
import { claudeEnv, findClaude, parseAuthStatus } from './cli.ts';

const FAKE = path.join(import.meta.dir, 'fake-claude.ts');
const root = mkdtempSync(path.join(tmpdir(), 'od-claude-'));
afterAll(() => rmSync(root, { recursive: true, force: true }));

const SUFFIX = '01J8ZP3QWABCDEFGHJKMNPQRST';
const NOW = '2026-09-11T00:00:00.000Z';
const bundle: AttemptBundle = attemptBundle.parse({
  attempt: {
    id: `att_${SUFFIX}`,
    job_id: `job_${SUFFIX}`,
    epoch: 1,
    revision: 1,
    token: 'header.payload.signature',
  },
  job: {
    title: 'List the files',
    objective: 'Say which files are in the folder.',
    constraints: {},
    progress_summary: '',
    unresolved_questions: [],
    deliverable: {},
  },
  inputs: { new_user_messages: [], approval_results: [], trigger_events: [] },
  transcript: [{ role: 'user', content: 'what files are here?', at: NOW }],
  tools: [],
  skills: [],
  knowledge: [],
  workspace: { mount: '/work', files: [] },
  budget: { max_turns: 12, max_output_tokens: 8000, max_wall_ms: 300000, max_actions: 5 },
  model: { provider: 'anthropic', model: 'claude-sonnet-5-5', fallback: null },
});

const adapter = (
  mode: string,
  echo?: string,
  extra: Partial<ConstructorParameters<typeof ClaudeCodeRuntimeAdapter>[0]> = {},
) =>
  new ClaudeCodeRuntimeAdapter({
    workRoot: root,
    command: FAKE,
    permissionMode: 'acceptEdits',
    allowedTools: ['Bash', 'Read'],
    spawnClaude: (_command, args, cwd, env) =>
      spawn(process.execPath, [FAKE, ...args], {
        cwd,
        env: { ...env, FAKE_CLAUDE: mode, ...(echo ? { FAKE_CLAUDE_ECHO: echo } : {}) },
        stdio: ['pipe', 'pipe', 'pipe'],
      }),
    ...extra,
  });

const collect = () => {
  const events: RuntimeEvent[] = [];
  return { events, sink: { emit: async (event: RuntimeEvent) => void events.push(event) } };
};

describe('the Claude Code engine', () => {
  test('text, a tool call and its result become events, and the reply is the outcome', async () => {
    const echo = path.join(root, 'echo.json');
    const { events, sink } = collect();
    const outcome = await adapter('reply', echo).start(bundle, sink, new AbortController().signal);
    expect(outcome).toEqual({
      kind: 'completed',
      summary: 'Done: out.csv is there.',
      evidence: [],
    });
    expect(events.map((event) => event.type)).toEqual([
      'turn_started',
      'text_delta',
      'text_delta',
      'tool_call_proposed',
      'tool_result',
      'turn_started',
      'text_delta',
      'attempt_outcome',
    ]);
    const call = events.find((event) => event.type === 'tool_call_proposed');
    expect(call).toMatchObject({ tool: 'Bash', call_id: 'toolu_1', arguments: { command: 'ls' } });
    expect(events.find((event) => event.type === 'tool_result')).toMatchObject({
      ok: true,
      result: { output: 'out.csv' },
    });
    // Signed in with a plan, the run costs nothing per token here.
    expect(events.at(-1)).toMatchObject({ usage: { output_tokens: 30, usd_est: 0, requests: 2 } });
    expect(events.map((event) => event.local_seq)).toEqual(events.map((_, index) => index));

    const seen = JSON.parse(readFileSync(echo, 'utf8'));
    expect(seen.prompt).toContain('what files are here?');
    expect(seen.prompt).toContain('# How you run');
    expect(seen.args).toContain('stream-json');
    expect(path.basename(seen.cwd)).toBe(bundle.attempt.job_id);
  });

  test('without a sign-in it fails once, and says how to sign in', async () => {
    const { sink } = collect();
    const outcome = await adapter('signed-out').start(bundle, sink, new AbortController().signal);
    expect(outcome).toMatchObject({ kind: 'failed', retryable: false });
    expect(outcome.kind === 'failed' && outcome.reason).toContain('sign in');
  });

  test('a run that ends without a result fails with what it said', async () => {
    const { sink } = collect();
    const outcome = await adapter('crash').start(bundle, sink, new AbortController().signal);
    expect(outcome).toMatchObject({ kind: 'failed', retryable: true });
    expect(outcome.kind === 'failed' && outcome.reason).toContain('something broke');
  });

  test('a cancelled attempt stops the command', async () => {
    const { sink } = collect();
    const controller = new AbortController();
    const running = adapter('hang').start(bundle, sink, controller.signal);
    setTimeout(() => controller.abort(new Error('cancelled')), 300);
    await expect(running).rejects.toThrow('cancelled');
  });

  test('with no Claude Code installed, it says so and does not retry', async () => {
    const { events, sink } = collect();
    const outcome = await adapter('reply', undefined, {
      command: path.join(root, 'no-such-claude'),
    }).start(bundle, sink, new AbortController().signal);
    expect(outcome).toMatchObject({ kind: 'failed', retryable: false });
    expect(events.at(-1)?.type).toBe('attempt_outcome');
  });
});

describe('the Claude Code command', () => {
  test('its environment keeps its own sign-in and the proxy, and none of the service keys', () => {
    const env = claudeEnv({
      platform: 'linux',
      source: {
        PATH: '/bin',
        HOME: '/home/me',
        HTTPS_PROXY: 'http://proxy:8080',
        CLAUDE_CODE_OAUTH_TOKEN: 'person-own-token',
        ANTHROPIC_API_KEY: 'service-key',
        OPENDUET_MASTER_KEY: 'secret',
        DATABASE_URL: 'postgres://x',
        CLAUDECODE: '1',
      },
    });
    expect(env).toEqual({
      PATH: '/bin',
      HOME: '/home/me',
      HTTPS_PROXY: 'http://proxy:8080',
      CLAUDE_CODE_OAUTH_TOKEN: 'person-own-token',
    });
    expect(
      claudeEnv({ platform: 'linux', useApiKey: true, source: { ANTHROPIC_API_KEY: 'k' } }),
    ).toEqual({ ANTHROPIC_API_KEY: 'k' });
  });

  test('on Windows one spelling of each name is kept', () => {
    const env = claudeEnv({
      platform: 'win32',
      source: { Path: 'C:\\bin', PATH: 'C:\\other', USERPROFILE: 'C:\\Users\\me' },
    });
    expect(env).toEqual({ PATH: 'C:\\bin', USERPROFILE: 'C:\\Users\\me' });
  });

  test('it is found where the installer puts it', () => {
    expect(findClaude({ configured: FAKE })).toBe(FAKE);
    expect(findClaude({ configured: path.join(root, 'missing') })).toBeNull();
    expect(
      findClaude({ searchPath: '', home: path.join(root, 'nobody'), platform: 'linux' }),
    ).toBeNull();
  });

  test('its sign-in status is read from its JSON', () => {
    expect(parseAuthStatus('{"loggedIn": true, "authMethod": "claude.ai"}')).toEqual({
      loggedIn: true,
      authMethod: 'claude.ai',
    });
    expect(parseAuthStatus('{"loggedIn": false}')).toEqual({ loggedIn: false, authMethod: null });
    expect(parseAuthStatus('Not logged in')).toBeNull();
  });

  test('the arguments carry the permission mode, tools, model and folders', () => {
    expect(
      claudeArgs({
        workRoot: root,
        permissionMode: 'acceptEdits',
        allowedTools: ['Bash', 'Read'],
        model: 'sonnet',
        addDirs: ['C:\\Users\\me\\Documents'],
      }),
    ).toEqual([
      '-p',
      '--output-format',
      'stream-json',
      '--verbose',
      '--include-partial-messages',
      '--permission-mode',
      'acceptEdits',
      '--allowedTools',
      'Bash,Read',
      '--model',
      'sonnet',
      '--add-dir',
      'C:\\Users\\me\\Documents',
    ]);
  });

  test('failures read as what the person can do', () => {
    expect(failureReason('Invalid API key · Please run /login').retryable).toBe(false);
    expect(failureReason("You've hit your usage limit").retryable).toBe(true);
    expect(toolResultText([{ type: 'text', text: 'a' }, { type: 'image' }])).toBe('a\n[image]');
  });
});
