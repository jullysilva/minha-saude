import './styles/app.css';
import { startRouter } from './app/router';
import { routes } from './app/views';
import { ui } from './ui/classes';

function renderNav(nav: HTMLElement): void {
  const links = routes.map((route) => {
    const link = document.createElement('a');
    link.href = `#${route.path}`;
    link.dataset.route = route.name;
    link.className = ui.tab;
    link.textContent = route.label;
    return link;
  });
  nav.replaceChildren(...links);
}

async function requestPersistentStorage(): Promise<void> {
  // Asks the browser not to evict IndexedDB under storage pressure (Safari evicts after inactivity).
  if (navigator.storage?.persist && !(await navigator.storage.persisted())) {
    await navigator.storage.persist();
  }
}

const outlet = document.querySelector<HTMLElement>('#outlet')!;
const nav = document.querySelector<HTMLElement>('#tabs')!;
renderNav(nav);
startRouter(outlet, nav, routes);
void requestPersistentStorage();
