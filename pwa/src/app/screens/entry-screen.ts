import type { GlucoseContext } from '../../contract/types';
import { chipRadio, ui } from '../../ui/classes';
import type { HealthDatabase } from '../../db/database';
import { EntryValidationError, type MeasurementsRepository } from '../../db/measurements-repository';
import {
  fromDateTimeLocalValue,
  parseDecimal,
  suggestGlucoseContext,
  toDateTimeLocalValue,
  validateTakenAt,
} from '../../domain/entry-input';
import { daysBetween } from '../../domain/time';
import { validateEntry } from '../../domain/validation';
import { getLastExportAt, isExportOverdue } from '../../sync/export';
import {
  ENTRY_TYPE_LABELS,
  ENTRY_TYPE_UNITS,
  type EntryType,
  GLUCOSE_CONTEXT_LABELS,
  formatValue,
} from '../labels';

export interface EntryScreenDeps {
  db: HealthDatabase;
  repository: MeasurementsRepository;
  now: () => Date;
}

// Static markup only: every interpolated string is a constant label, never user data.
const TEMPLATE = `
  <h1 class="${ui.title}">Registrar</h1>
  <p class="${ui.banner}" data-export-banner hidden>
    <span data-export-banner-text></span> <a href="#/exportar">Exportar agora</a>
  </p>
  <form class="${ui.form}" novalidate>
    <fieldset class="${ui.fieldset} ${ui.chipRow}">
      <legend class="sr-only">Tipo de medida</legend>
      ${(Object.keys(ENTRY_TYPE_LABELS) as EntryType[]).map((t) => chipRadio('type', t, ENTRY_TYPE_LABELS[t], true)).join('')}
    </fieldset>

    <div>
      <label for="entry-value" class="${ui.fieldLabel}">Valor</label>
      <div class="${ui.valueWrapper}">
        <input id="entry-value" name="value" type="text" inputmode="decimal" autocomplete="off"
               enterkeyhint="done" aria-describedby="entry-unit" required class="${ui.fieldBase} ${ui.valueInput}" />
        <span id="entry-unit" class="${ui.valueUnit}"></span>
      </div>
    </div>

    <fieldset class="${ui.fieldset} ${ui.chipRow}" data-context-field>
      <legend class="${ui.fieldLabel}">Contexto</legend>
      ${(Object.keys(GLUCOSE_CONTEXT_LABELS) as GlucoseContext[])
        .map((c) => chipRadio('context', c, GLUCOSE_CONTEXT_LABELS[c]))
        .join('')}
    </fieldset>

    <div>
      <label for="entry-taken-at" class="${ui.fieldLabel}">Quando</label>
      <input id="entry-taken-at" name="takenAt" type="datetime-local" required class="${ui.fieldBase} ${ui.fieldText}" />
    </div>

    <details class="${ui.disclosure}">
      <summary class="${ui.disclosureSummary}">Observação</summary>
      <textarea id="entry-note" name="note" rows="2" maxlength="500" aria-label="Observação" class="${ui.fieldBase} ${ui.fieldText}"></textarea>
    </details>

    <div class="${ui.errors}" role="alert" data-errors></div>
    <button type="submit" class="${ui.buttonPrimary}">Salvar</button>
    <p class="${ui.status}" role="status" data-status></p>
  </form>
`;

export async function renderEntryScreen(container: HTMLElement, deps: EntryScreenDeps): Promise<void> {
  container.innerHTML = TEMPLATE;
  const form = container.querySelector<HTMLFormElement>('form')!;
  const valueInput = form.querySelector<HTMLInputElement>('#entry-value')!;
  const unit = form.querySelector<HTMLElement>('#entry-unit')!;
  const contextField = form.querySelector<HTMLFieldSetElement>('[data-context-field]')!;
  const takenAtInput = form.querySelector<HTMLInputElement>('#entry-taken-at')!;
  const noteInput = form.querySelector<HTMLTextAreaElement>('#entry-note')!;
  const errorsBox = form.querySelector<HTMLElement>('[data-errors]')!;
  const status = form.querySelector<HTMLElement>('[data-status]')!;

  const selectedType = (): EntryType => (form.elements.namedItem('type') as RadioNodeList).value as EntryType;
  const selectedContext = (): GlucoseContext | undefined =>
    ((form.elements.namedItem('context') as RadioNodeList).value as GlucoseContext) || undefined;

  const setContext = (context: GlucoseContext | undefined) => {
    for (const input of contextField.querySelectorAll<HTMLInputElement>('input')) {
      input.checked = input.value === context;
    }
  };

  const applyType = (type: EntryType) => {
    form.querySelector<HTMLInputElement>(`input[name="type"][value="${type}"]`)!.checked = true;
    unit.textContent = ENTRY_TYPE_UNITS[type];
    contextField.hidden = type !== 'glucose';
    contextField.disabled = type !== 'glucose';
  };

  const showErrors = (errors: string[]) => {
    errorsBox.replaceChildren(
      ...errors.map((message) => {
        const line = document.createElement('p');
        line.textContent = message;
        return line;
      }),
    );
    valueInput.setAttribute('aria-invalid', String(errors.length > 0));
  };

  const resetForNextEntry = () => {
    const now = deps.now();
    valueInput.value = '';
    noteInput.value = '';
    takenAtInput.value = toDateTimeLocalValue(now);
    takenAtInput.max = toDateTimeLocalValue(now);
    setContext(suggestGlucoseContext(now));
    showErrors([]);
    valueInput.focus();
  };

  const refreshExportBanner = async () => {
    const banner = container.querySelector<HTMLElement>('[data-export-banner]')!;
    const overdue = await isExportOverdue(deps.db, deps.now());
    banner.hidden = !overdue;
    if (!overdue) return;
    const lastExportAt = await getLastExportAt(deps.db);
    container.querySelector('[data-export-banner-text]')!.textContent = lastExportAt
      ? `Última exportação há ${daysBetween(lastExportAt, deps.now())} dias.`
      : 'Você ainda não exportou seus registros.';
  };

  form.addEventListener('change', (event) => {
    const target = event.target as HTMLInputElement;
    if (target.name !== 'type') return;
    applyType(selectedType());
    void deps.db.meta.put({ key: 'lastEntryType', value: selectedType() });
    valueInput.focus();
  });

  const saveButton = form.querySelector<HTMLButtonElement>('button[type="submit"]')!;
  // A second tap while the first save is pending would read the not-yet-reset form
  // and store a duplicate; the flag is the guarantee, disabled is the visible cue.
  let saving = false;

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (saving) return;
    status.textContent = '';
    const type = selectedType();
    const takenAt = fromDateTimeLocalValue(takenAtInput.value);
    const draft = {
      type,
      value: parseDecimal(valueInput.value),
      context: type === 'glucose' ? selectedContext() : undefined,
      note: noteInput.value,
    };

    const errors = [...validateEntry(draft), ...validateTakenAt(takenAt, deps.now())];
    if (errors.length > 0) {
      showErrors(errors);
      return;
    }

    saving = true;
    saveButton.disabled = true;
    try {
      const saved = await deps.repository.create({ ...draft, takenAt });
      const label = ENTRY_TYPE_LABELS[type].toLowerCase();
      status.textContent = `Salvo: ${label} de ${formatValue(saved.value)} ${ENTRY_TYPE_UNITS[type]}.`;
      resetForNextEntry();
      await refreshExportBanner();
    } catch (error) {
      showErrors(error instanceof EntryValidationError ? error.errors : ['Não foi possível salvar. Tente de novo.']);
    } finally {
      saving = false;
      saveButton.disabled = false;
    }
  });

  const lastType = (await deps.db.meta.get('lastEntryType'))?.value as EntryType | undefined;
  applyType(lastType && lastType in ENTRY_TYPE_LABELS ? lastType : 'glucose');
  resetForNextEntry();
  await refreshExportBanner();
}
