import { describe, expect, test } from 'bun:test';
import type { ChildProcess } from 'node:child_process';
import { EventEmitter } from 'node:events';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { PassThrough } from 'node:stream';
import { fileURLToPath } from 'node:url';
import { Hono } from 'hono';
import type { Database } from '../db/client.ts';
import { ClaudeModelSetting } from '../runtime/claude-code/model.ts';
import { type ClaudeCodeDeps, INSTALL_COMMANDS, mountClaudeCode } from './claude-code.ts';
import { ServiceError } from './errors.ts';

const WORK = mkdtempSync(join(tmpdir(), 'claude-model-'));
const FAKE = fileURLToPath(new URL('../runtime/claude-code/fake-claude.ts', import.meta.url));

function app(extra: Partial<ClaudeCodeDeps> = {}, allowed = true) {
  const hono = new Hono();
  hono.onError((error, c) =>
    error instanceof ServiceError
      ? c.json({ error: { code: error.code } }, error.status)
      : c.json({ error: String(error) }, 500),
  );
  mountClaudeCode(hono, {
    db: {} as Database,
    env: {
      OPENDUET_RUNTIME_ADAPTER: 'claude-code',
      OPENDUET_CLAUDE_PATH: FAKE,
      OPENDUET_CLAUDE_USE_API_KEY: undefined,
      OPENDUET_WORK_DIR: WORK,
    },
    mayManage: async () => allowed,
    status: async () => ({
      installed: true,
      path: FAKE,
      version: '2.1.0',
      signedIn: false,
      method: null,
      problem: null,
    }),
    ...extra,
  });
  return hono;
}

function fakeChild() {
  const child = new EventEmitter() as ChildProcess;
  Object.assign(child, { stdout: new PassThrough(), stderr: new PassThrough(), kill: () => true });
  return child;
}

describe('setting up Claude Code from the app', () => {
  test('the owner sees whether it is installed and signed in', async () => {
    const response = await app().request('/claude-code');
    expect(response.status).toBe(200);
    expect(await response.json()).toMatchObject({
      engine: true,
      installed: true,
      signedIn: false,
      billing: 'sign_in',
      install: null,
    });
  });

  test('nobody else can see it, install it or sign it in', async () => {
    const closed = app({}, false);
    expect((await closed.request('/claude-code')).status).toBe(403);
    expect((await closed.request('/claude-code/install', { method: 'POST' })).status).toBe(403);
    expect((await closed.request('/claude-code/sign-in', { method: 'POST' })).status).toBe(403);
  });

  test("sign-in opens Claude Code's own login, and the service keeps nothing from it", async () => {
    const opened: string[][] = [];
    const response = await app({
      openSignIn: async (claude, env) => {
        opened.push([
          claude,
          String(Object.keys(env).some((name) => name.startsWith('OPENDUET_'))),
        ]);
        return { opened: true, command: `"${claude}" auth login` };
      },
    }).request('/claude-code/sign-in', { method: 'POST' });
    expect(await response.json()).toEqual({ opened: true, command: `"${FAKE}" auth login` });
    expect(opened).toEqual([[FAKE, 'false']]);
  });

  test("the installer runs Anthropic's own script and its words are shown", async () => {
    const child = fakeChild();
    const started: string[][] = [];
    const missing = app({
      env: {
        OPENDUET_RUNTIME_ADAPTER: 'claude-code',
        OPENDUET_CLAUDE_PATH: '/nowhere/claude',
        OPENDUET_CLAUDE_USE_API_KEY: undefined,
        OPENDUET_WORK_DIR: WORK,
      },
      platform: 'win32',
      startProcess: (command, args) => {
        started.push([command, ...args]);
        return child;
      },
    });
    const response = await missing.request('/claude-code/install', { method: 'POST' });
    expect(response.status).toBe(202);
    expect(started).toEqual([[INSTALL_COMMANDS.win32.command, ...INSTALL_COMMANDS.win32.args]]);
    expect((await missing.request('/claude-code/install', { method: 'POST' })).status).toBe(409);
    child.stdout?.emit('data', Buffer.from('\u001b[32mInstalling Claude Code\u001b[0m\n'));
    child.emit('close', 0);
    const status = (await (await missing.request('/claude-code')).json()) as {
      install: { running: boolean; exit_code: number; log: string };
    };
    expect(status.install).toMatchObject({ running: false, exit_code: 0 });
    expect(status.install.log).toBe('Installing Claude Code\n');
  });

  test('an installed Claude Code is not installed again', async () => {
    const response = await app().request('/claude-code/install', { method: 'POST' });
    expect(response.status).toBe(409);
    expect(await response.json()).toMatchObject({ reason: 'already_installed' });
  });
});

test('the model picked in Settings is kept and used for the next reply', async () => {
  const hono = new Hono();
  hono.onError((error, c) =>
    error instanceof ServiceError
      ? c.json({ error: { code: error.code } }, error.status)
      : c.json({ error: String(error) }, 500),
  );
  const work = mkdtempSync(join(tmpdir(), 'claude-model-'));
  mountClaudeCode(hono, {
    db: {} as Database,
    env: {
      OPENDUET_RUNTIME_ADAPTER: 'claude-code',
      OPENDUET_CLAUDE_PATH: FAKE,
      OPENDUET_CLAUDE_USE_API_KEY: undefined,
      OPENDUET_CLAUDE_MODEL: 'sonnet',
      OPENDUET_WORK_DIR: work,
    },
    mayManage: async () => true,
    status: async () => ({
      installed: true,
      path: FAKE,
      version: '9',
      signedIn: true,
      method: 'claude.ai',
      problem: null,
    }),
  });
  const read = async () =>
    ((await (await hono.request('/claude-code')).json()) as { model: unknown }).model;
  expect(await read()).toMatchObject({ picked: null, current: 'sonnet' });
  const put = (model: string) =>
    hono.request('/claude-code/model', {
      method: 'PUT',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ model }),
    });
  expect((await put('opus')).status).toBe(200);
  expect(await read()).toMatchObject({ picked: 'opus', current: 'opus' });
  expect((await put('')).status).toBe(200);
  expect(await read()).toMatchObject({ picked: '', current: null });
  expect((await put('gpt-5; rm -rf /')).status).toBe(400);
  expect(new ClaudeModelSetting(work).current()).toBeUndefined();
});
