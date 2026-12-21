import { afterEach, expect, mock, test } from 'bun:test';
import { desktopSignIn } from './desktop-signin.ts';

const realFetch = globalThis.fetch;
const realWindow = (globalThis as { window?: unknown }).window;
afterEach(() => {
  globalThis.fetch = realFetch;
  (globalThis as { window?: unknown }).window = realWindow;
});

test('the window trades its ticket once and takes it out of the address', async () => {
  const replaced: string[] = [];
  (globalThis as { window?: unknown }).window = {
    history: {
      state: null,
      replaceState: (_s: unknown, _t: string, url: string) => replaced.push(url),
    },
  };
  const calls: { url: string; body: string }[] = [];
  globalThis.fetch = mock(async (url: string | URL | Request, init?: RequestInit) => {
    calls.push({ url: String(url), body: String(init?.body) });
    return new Response('{}', { status: 201 });
  }) as unknown as typeof fetch;
  await desktopSignIn({ href: 'http://localhost:3101/?signin=abc123#/chat' } as Location);
  expect(calls).toHaveLength(1);
  expect(calls[0]?.url.endsWith('/desktop/signin')).toBe(true);
  expect(JSON.parse(calls[0]?.body ?? '{}')).toEqual({ ticket: 'abc123' });
  expect(replaced).toEqual(['http://localhost:3101/#/chat']);

  calls.length = 0;
  await desktopSignIn({ href: 'http://localhost:3101/#/chat' } as Location);
  expect(calls).toHaveLength(0);
});
