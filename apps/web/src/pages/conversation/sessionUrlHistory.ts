export function syncSessionUrl(
  sessionId: string,
  loc: Pick<Location, 'href'> = window.location,
  hist: Pick<History, 'state' | 'pushState' | 'replaceState'> = window.history,
): 'push' | 'replace' {
  const url = new URL(loc.href);
  const hadSession = Boolean(url.searchParams.get('session'));
  url.searchParams.set('session', sessionId);
  if (hadSession) {
    hist.replaceState(hist.state, '', url);
    return 'replace';
  }
  hist.pushState(hist.state, '', url);
  return 'push';
}

export function subscribeSessionPopstate(
  onHome: () => void,
  onSession: (id: string) => void,
): () => void {
  const handle = () => {
    const id = new URLSearchParams(window.location.search).get('session');
    if (id) onSession(id);
    else onHome();
  };
  window.addEventListener('popstate', handle);
  return () => window.removeEventListener('popstate', handle);
}
