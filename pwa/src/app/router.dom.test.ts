// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { type Route, startRouter } from './router';

let outlet: HTMLElement;
let nav: HTMLElement;
let stop: () => void;

const heading = (text: string) => (container: HTMLElement) => {
  const h1 = document.createElement('h1');
  h1.textContent = text;
  container.append(h1);
};

const routes: Route[] = [
  {
    name: 'entry',
    path: '/',
    label: 'Registrar',
    render: (container) => {
      heading('Registrar')(container);
      const input = document.createElement('input');
      container.append(input);
      input.focus();
    },
  },
  { name: 'history', path: '/historico', label: 'Histórico', render: heading('Histórico') },
  { name: 'export', path: '/exportar', label: 'Exportar', render: heading('Exportar') },
];

const nextRender = () => new Promise((resolve) => setTimeout(resolve, 0));
const navigate = (hash: string) => {
  window.location.hash = hash;
  window.dispatchEvent(new HashChangeEvent('hashchange'));
};

beforeEach(() => {
  document.body.innerHTML = '<main id="outlet" tabindex="-1"></main><nav id="tabs"></nav>';
  outlet = document.querySelector('#outlet')!;
  nav = document.querySelector('#tabs')!;
  for (const route of routes) {
    const link = document.createElement('a');
    link.dataset.route = route.name;
    nav.append(link);
  }
  window.location.hash = '';
});

afterEach(() => {
  stop();
});

describe('startRouter', () => {
  it('renders the default screen and marks its tab as current', async () => {
    stop = startRouter(outlet, nav, routes);
    await nextRender();
    expect(outlet.querySelector('h1')?.textContent).toBe('Registrar');
    expect(nav.querySelector('[data-route="entry"]')?.getAttribute('aria-current')).toBe('page');
  });

  it('keeps the focus a screen placed on its own control', async () => {
    stop = startRouter(outlet, nav, routes);
    await nextRender();
    expect(document.activeElement?.tagName).toBe('INPUT');
  });

  it('focuses the outlet when the screen focuses nothing', async () => {
    window.location.hash = '#/historico';
    stop = startRouter(outlet, nav, routes);
    await nextRender();
    expect(document.activeElement).toBe(outlet);
  });

  it('re-renders on hash change and moves the current marker', async () => {
    stop = startRouter(outlet, nav, routes);
    navigate('#/exportar');
    await nextRender();
    expect(outlet.querySelectorAll('h1')).toHaveLength(1);
    expect(outlet.querySelector('h1')?.textContent).toBe('Exportar');
    expect(nav.querySelector('[data-route="entry"]')?.hasAttribute('aria-current')).toBe(false);
    expect(nav.querySelector('[data-route="export"]')?.classList.contains('active')).toBe(true);
  });

  it('drops a slow render that finishes after the user navigated away', async () => {
    let release!: () => void;
    const slow: Route = {
      name: 'history',
      path: '/historico',
      label: 'Histórico',
      render: async (container) => {
        await new Promise<void>((resolve) => (release = resolve));
        heading('Histórico atrasado')(container);
      },
    };
    window.location.hash = '#/historico';
    stop = startRouter(outlet, nav, [routes[0]!, slow, routes[2]!]);
    navigate('#/exportar');
    await nextRender();
    release();
    await nextRender();
    expect(outlet.textContent).toBe('Exportar');
  });

  it('stops listening after the returned cleanup is called', async () => {
    stop = startRouter(outlet, nav, routes);
    await nextRender();
    stop();
    navigate('#/historico');
    await nextRender();
    expect(outlet.querySelector('h1')?.textContent).toBe('Registrar');
  });
});
