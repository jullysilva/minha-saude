import type { Route } from './router';
import { renderEntryScreen } from './screens/entry-screen';
import { renderExportScreen } from './screens/export-screen';
import { renderHistoryScreen } from './screens/history-screen';
import { services } from './services';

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
    render: (container) => renderHistoryScreen(container, services),
  },
  {
    name: 'export',
    path: '/exportar',
    label: 'Exportar',
    render: (container) => renderExportScreen(container, services),
  },
];
