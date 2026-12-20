/**
 * A chat answered by Claude Code, end to end through the service as it starts:
 * a fresh database, the real service with OPENDUET_RUNTIME_ADAPTER=claude-code,
 * setup, the Claude Code status the app reads, and a chat whose turn runs the
 * `claude` command and comes back as the answer.
 *
 * The command is a stand-in that speaks Claude Code's stream-json, so no Claude
 * account is used; everything between the chat and the command is real.
 */
import { afterAll, expect, test } from 'bun:test';
import { chmodSync, writeFileSync } from 'node:fs';
import { mkdtemp, realpath, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { loadEnv } from '../../src/env.ts';
import { bootstrap } from '../../src/index.ts';
import { testDatabase } from '../helpers/database.ts';

const root = await mkdtemp(join(await realpath(tmpdir()), 'openduet-claude-code-'));
const fixture = await testDatabase();
afterAll(async () => {
  await fixture?.close();
  if (dirname(await realpath(root)) !== (await realpath(tmpdir())))
    throw new Error('Unexpected fixture root');
  await rm(root, { recursive: true, force: true });
}, 60_000);

const FAKE = join(import.meta.dir, '../../src/runtime/claude-code/fake-claude.ts');

(fixture && process.platform !== 'win32' ? test : test.skip)(
  'a chat is answered by the claude command, signed in by the person',
  async () => {
    if (!fixture) throw new Error('Postgres unavailable');
    const claude = join(root, 'claude');
    writeFileSync(claude, `#!/bin/sh\nexec "${process.execPath}" "${FAKE}" "$@"\n`);
    chmodSync(claude, 0o755);
    const running = await bootstrap({
      workers: false,
      env: loadEnv({
        NODE_ENV: 'test',
        DATABASE_URL: fixture.url,
        OPENDUET_CAPABILITY_KEY: 'claude-code-journey-capability-key-32-chars',
        OPENDUET_APPROVAL_KEY: 'claude-code-journey-approval-key-32-characters',
        OPENDUET_RUNTIME_ADAPTER: 'claude-code',
        OPENDUET_CLAUDE_PATH: claude,
        OPENDUET_SPACES_DIR: join(root, 'spaces'),
        OPENDUET_WORK_DIR: join(root, 'work'),
      }),
    });
    try {
      const app = running.app;
      let cookie = '';
      const call = (path: string, method = 'GET', body?: unknown) =>
        app.request(path, {
          method,
          headers: { cookie, ...(body ? { 'content-type': 'application/json' } : {}) },
          ...(body ? { body: JSON.stringify(body) } : {}),
        });
      const setup = await call('/setup', 'POST', {
        email: 'owner@example.test',
        password: 'a-claude-code-owner-password',
      });
      expect(setup.status).toBe(201);
      cookie =
        setup.headers
          .getSetCookie()
          .map((value) => value.split(';')[0] ?? '')
          .find((value) => value.startsWith('openduet_session=')) ?? '';

      // The settings card reads that Claude Code is installed and signed in.
      const status = await call('/claude-code');
      expect(status.status).toBe(200);
      expect(await status.json()).toMatchObject({
        engine: true,
        installed: true,
        version: '9.9.9',
        signedIn: true,
        method: 'claude.ai',
      });

      const started = await call('/conversations', 'POST', { title: 'Files' });
      expect(started.status).toBeLessThan(300);
      const { conversation } = (await started.json()) as { conversation: { id: string } };
      const asked = await call(`/conversations/${conversation.id}/messages`, 'POST', {
        text: 'What files are in the folder?',
      });
      expect(asked.status).toBeLessThan(300);
      const row = await running.jobs?.get(conversation.id);
      if (!row || !running.runner) throw new Error('Missing conversation job');
      await running.runner.handleWake({
        job_id: row.id,
        expected_epoch: row.leaseEpoch,
        expected_version: row.stateVersion,
        reason: 'input',
      });
      const turns = (await (await call(`/conversations/${conversation.id}/messages`)).json()) as {
        turns: Array<{ status: string; answer: string }>;
      };
      expect(turns.turns.at(-1)).toMatchObject({
        status: 'done',
        answer: 'Done: out.csv is there.',
      });
      // Claude Code's tool call is in the attempt's history.
      const calls = await fixture.sql`select payload from event
        where job_id = ${row.id} and type = 'tool_call_proposed'`;
      expect(calls.map((entry) => (entry.payload as { tool: string }).tool)).toEqual(['Bash']);
    } finally {
      await running.close();
    }
  },
  180_000,
);
