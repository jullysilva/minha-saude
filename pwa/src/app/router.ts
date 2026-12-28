export type RouteName = 'entry' | 'history' | 'export';

export interface Route {
  name: RouteName;
  path: string;
  label: string;
  render: (container: HTMLElement) => void | Promise<void>;
}

export const DEFAULT_ROUTE: RouteName = 'entry';

export function resolveRoute(hash: string, routes: Route[]): Route {
  const path = hash.replace(/^#/, '') || '/';
  return routes.find((route) => route.path === path) ?? routes.find((r) => r.name === DEFAULT_ROUTE)!;
}

function markCurrentTab(nav: HTMLElement, route: Route): void {
  for (const link of nav.querySelectorAll<HTMLAnchorElement>('a[data-route]')) {
    const active = link.dataset.route === route.name;
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
}

/** Hash routing: works offline and from any static host without server rewrites. */
export function startRouter(outlet: HTMLElement, nav: HTMLElement, routes: Route[]): () => void {
  const renderCurrent = async () => {
    const route = resolveRoute(window.location.hash, routes);
    markCurrentTab(nav, route);

    // Each render gets its own view element: a slow render that finishes after the
    // user navigated away writes into a detached node instead of the live screen.
    const view = document.createElement('div');
    outlet.replaceChildren(view);
    await route.render(view);

    // Screens may focus their main control (e.g. the value input); only fall back
    // to the outlet so screen readers announce the new screen.
    if (view.isConnected && !outlet.contains(document.activeElement)) outlet.focus();
  };

  window.addEventListener('hashchange', renderCurrent);
  void renderCurrent();
  return () => window.removeEventListener('hashchange', renderCurrent);
}
