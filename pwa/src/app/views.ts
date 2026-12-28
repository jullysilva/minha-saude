import type { Route } from './router';
import { renderEntryScreen } from './screens/entry-screen';
import { renderExportScreen } from './screens/export-screen';
import { services } from './services';

/** Placeholder screens: each one is implemented in its own F1 step. */
function placeholder(title: string, description: string) {
  return (container: HTMLElement) => {
    const heading = document.createElement('h1');
    heading.textContent = title;
    const text = document.createElement('p');
    text.className = 'muted';
    text.textContent = description;
    container.append(heading, text);
  };
}

export const routes: Route[] = [
  {
    name: 'entry',
    path: '/',
    label: 'Registrar',
    render: (container) => renderEntryScreen(container, services),
  },
  {
    name: 'history',
    path: '/historico',
    label: 'Histórico',
    render: placeholder('Histórico', 'Registros dos últimos 30 dias, com edição e exclusão.'),
  },
  {
    name: 'export',
    path: '/exportar',
    label: 'Exportar',
    render: (container) => renderExportScreen(container, services),
  },
];
