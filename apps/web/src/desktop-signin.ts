import { API_BASE_URL } from './experience/adapter.ts';

/**
 * The portable app opens its window at `/?signin=<ticket>`. The ticket came
 * from the launcher and works once, so it is traded for a session before the
 * app draws anything, then taken out of the address so a reload or a copied
 * link does not carry it. Any failure falls through to the usual sign-in page.
 */
export async function desktopSignIn(location: Location = window.location): Promise<void> {
  const url = new URL(location.href);
  const ticket = url.searchParams.get('signin');
  if (!ticket) return;
  url.searchParams.delete('signin');
  window.history.replaceState(window.history.state, '', url.toString());
  await fetch(`${API_BASE_URL}/desktop/signin`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ticket }),
  }).catch(() => undefined);
}
