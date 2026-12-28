// Token intentionally lives only in module memory, not Redux or persistent storage.
let current: { address: string; token: string } | null = null;
export function localAddress(input: string): string {
  const u = new URL(input.trim());
  if (u.protocol !== 'http:' || !['127.0.0.1', 'localhost'].includes(u.hostname) ||
      u.username || u.password || u.search || u.hash || u.pathname !== '/') {
    throw new Error('Enter a local HTTP address, for example http://127.0.0.1:8000.');
  }
  return u.origin;
}
export function setSession(address: string, token: string) {
  const cleanToken = token.trim();
  if (!cleanToken || !/^[\x21-\x7E]+$/.test(cleanToken)) throw new Error('Enter a valid local access token.');
  current = { address: localAddress(address), token: cleanToken };
}
export function session() { return current; }
export function clearSession() { current = null; }
