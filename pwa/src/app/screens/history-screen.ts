import type { Measurement } from '../../contract/types';
import { chipRadio, ui } from '../../ui/classes';
import type { MeasurementsRepository } from '../../db/measurements-repository';
import { type DayGroup, formatTime, groupByDay, notePreview } from '../history-format';
import { ENTRY_TYPE_LABELS, ENTRY_TYPE_UNITS, type EntryType, GLUCOSE_CONTEXT_LABELS, formatValue } from '../labels';
import { type EditOutcome, openEditDialog } from './edit-dialog';

export const HISTORY_DAYS = 30;

export interface HistoryScreenDeps {
  repository: MeasurementsRepository;
  now: () => Date;
  openEditor?: (measurement: Measurement) => Promise<EditOutcome>;
}

type Filter = 'all' | EntryType;

const FILTER_LABELS: Record<Filter, string> = { all: 'Todos', glucose: 'Glicemia', weight: 'Peso' };

const filterChips = (Object.keys(FILTER_LABELS) as Filter[])
  .map((f) => chipRadio('history-filter', f, FILTER_LABELS[f]))
  .join('');

// Static markup only; measurement data is rendered with textContent in renderItem.
const TEMPLATE = `
  <h1 class="${ui.title}">Histórico</h1>
  <p class="${ui.muted}">Últimos ${HISTORY_DAYS} dias. Toque em um registro para editar ou excluir.</p>
  <fieldset class="filter my-3 ${ui.fieldset} ${ui.chipRow}">
    <legend class="sr-only">Filtrar por tipo</legend>
    ${filterChips}
  </fieldset>
  <p class="${ui.status}" role="status" data-status></p>
  <div data-list></div>
  <p class="${ui.muted}" data-empty hidden></p>
`;

function el<K extends keyof HTMLElementTagNameMap>(tag: K, className: string, text = ''): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function renderItem(measurement: Measurement, onOpen: () => void): HTMLLIElement {
  const type = measurement.type as EntryType;
  const item = document.createElement('li');
  const button = el('button', `history-item ${ui.listButton}`);
  button.type = 'button';
  button.dataset.id = measurement.id;

  const time = formatTime(new Date(measurement.startAt));
  const value = `${formatValue(measurement.value)} ${ENTRY_TYPE_UNITS[type]}`;
  const context = measurement.context ? GLUCOSE_CONTEXT_LABELS[measurement.context] : '';

  const main = el('span', 'history-main flex items-baseline gap-3');
  main.append(
    el('span', 'history-time text-muted tabular-nums', time),
    el('span', 'history-type', ENTRY_TYPE_LABELS[type]),
    el('strong', 'history-value ml-auto tabular-nums', value),
  );
  button.append(main);

  const details = [context, notePreview(measurement.note)].filter(Boolean).join(' · ');
  if (details) button.append(el('span', 'history-details text-label text-muted', details));

  button.setAttribute(
    'aria-label',
    `${ENTRY_TYPE_LABELS[type]} ${value} às ${time}${context ? `, ${context}` : ''}. Editar`,
  );
  button.addEventListener('click', onOpen);
  item.append(button);
  return item;
}

function renderGroups(groups: DayGroup[], onOpen: (m: Measurement) => void): HTMLElement[] {
  return groups.map((group) => {
    const section = el('section', 'history-day not-first:mt-4');
    const heading = el('h2', 'history-day-label mb-2 text-label font-semibold text-muted', group.label);
    const list = el('ul', `history-list divide-y divide-border overflow-hidden ${ui.card}`);
    list.append(...group.items.map((m) => renderItem(m, () => onOpen(m))));
    section.append(heading, list);
    return section;
  });
}

const OUTCOME_MESSAGES: Record<Exclude<EditOutcome, 'cancelled'>, string> = {
  saved: 'Registro atualizado.',
  deleted: 'Registro excluído. A exclusão vai na próxima exportação.',
};

export async function renderHistoryScreen(container: HTMLElement, deps: HistoryScreenDeps): Promise<void> {
  container.innerHTML = TEMPLATE;
  const list = container.querySelector<HTMLElement>('[data-list]')!;
  const empty = container.querySelector<HTMLElement>('[data-empty]')!;
  const status = container.querySelector<HTMLElement>('[data-status]')!;
  const openEditor = deps.openEditor ?? ((m: Measurement) => openEditDialog(m, deps));
  let filter: Filter = 'all';

  const refresh = async () => {
    const recent = await deps.repository.listRecent(HISTORY_DAYS);
    const visible = filter === 'all' ? recent : recent.filter((m) => m.type === filter);
    list.replaceChildren(...renderGroups(groupByDay(visible, deps.now()), onOpen));
    empty.hidden = visible.length > 0;
    empty.textContent =
      recent.length === 0 ? 'Nenhum registro nos últimos 30 dias.' : 'Nenhum registro deste tipo no período.';
  };

  async function onOpen(measurement: Measurement) {
    status.textContent = '';
    const outcome = await openEditor(measurement);
    if (outcome === 'cancelled') {
      list.querySelector<HTMLButtonElement>(`[data-id="${measurement.id}"]`)?.focus();
      return;
    }
    status.textContent = OUTCOME_MESSAGES[outcome];
    await refresh();
  }

  container.querySelector<HTMLInputElement>('input[name="history-filter"][value="all"]')!.checked = true;
  container.querySelector('.filter')!.addEventListener('change', async (event) => {
    filter = (event.target as HTMLInputElement).value as Filter;
    await refresh();
  });

  await refresh();
}
