import { afterAll, beforeEach, describe, expect, test } from 'bun:test';
import { loadEnv } from '../../src/env.ts';
import { createApp } from '../../src/index.ts';
import { resetTestRows, testDatabase } from '../helpers/database.ts';

const handle = await testDatabase();
const describeWithDb = handle ? describe : describe.skip;
const KEY = 'k'.repeat(64);

function app(key: string | null = KEY) {
  if (!handle) throw new Error('Postgres is unavailable');
  return createApp({
    env: loadEnv({ NODE_ENV: 'test', ...(key ? { OPENDUET_DESKTOP_KEY: key } : {}) }),
    db: handle.db,
    checkDatabase: async () => 'ok',
  });
}
const post = (body: object, headers: Record<string, string> = {}): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json', ...headers },
  body: JSON.stringify(body),
});
async function ticket(api: ReturnType<typeof app>): Promise<string> {
  const response = await api.request('/desktop/ticket', post({}, { 'x-openduet-desktop': KEY }));
  expect(response.status).toBe(200);
  return ((await response.json()) as { ticket: string }).ticket;
}

describeWithDb('the portable app signs its person in without a password', () => {
  beforeEach(async () => {
    if (handle) await resetTestRows(handle.sql);
  }, 15_000);
  afterAll(async () => {
    await handle?.close();
  });

  test('only the launcher key gets a ticket, and a ticket works once', async () => {
    const api = app();
    expect((await api.request('/desktop/ticket', post({}))).status).toBe(401);
    expect(
      (await api.request('/desktop/ticket', post({}, { 'x-openduet-desktop': 'wrong' }))).status,
    ).toBe(401);
    const one = await ticket(api);
    const first = await api.request('/desktop/signin', post({ ticket: one }));
    expect(first.status).toBe(201);
    const cookie = first.headers.get('set-cookie')?.split(';')[0] ?? '';
    const me = await api.request('/me', { headers: { cookie } });
    expect(me.status).toBe(200);
    expect(((await me.json()) as { owner: { email: string } }).owner.email).toBe(
      'me@openduet.local',
    );
    // Spent.
    expect((await api.request('/desktop/signin', post({ ticket: one }))).status).toBe(401);
    expect((await api.request('/desktop/signin', post({ ticket: 'made-up' }))).status).toBe(401);
    // A later start signs the same account in again, with no second account made.
    const again = await api.request('/desktop/signin', post({ ticket: await ticket(api) }));
    expect(again.status).toBe(200);
    if (!handle) throw new Error('no db');
    const counts = await handle.sql`select count(*)::int as owners from "owner"`;
    expect(counts?.[0]).toEqual({ owners: 1 });
    // Setup is done, so the setup screen is not offered.
    const setup = (await (await api.request('/setup')).json()) as { needed: boolean };
    expect(setup.needed).toBe(false);
  });

  test('without the key set, the routes do not exist', async () => {
    const api = app(null);
    const response = await api.request('/desktop/ticket', post({}, { 'x-openduet-desktop': KEY }));
    expect(response.status).not.toBe(200);
  });
});
