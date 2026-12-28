import type { GlucoseContext, Measurement } from '../../contract/types';
import { EntryValidationError, type MeasurementsRepository } from '../../db/measurements-repository';
import { fromDateTimeLocalValue, parseDecimal, toDateTimeLocalValue, validateTakenAt } from '../../domain/entry-input';
import { validateEntry } from '../../domain/validation';
import { ENTRY_TYPE_LABELS, ENTRY_TYPE_UNITS, type EntryType, GLUCOSE_CONTEXT_LABELS, formatValue } from '../labels';

export interface EditDialogDeps {
  repository: MeasurementsRepository;
  now: () => Date;
}

export type EditOutcome = 'saved' | 'deleted' | 'cancelled';

// Static markup only; user data is set through value/textContent below.
const contextOptions = (Object.keys(GLUCOSE_CONTEXT_LABELS) as GlucoseContext[])
  .map(
    (c) =>
      `<label class="chip"><input type="radio" name="edit-context" value="${c}" /><span>${GLUCOSE_CONTEXT_LABELS[c]}</span></label>`,
  )
  .join('');

const TEMPLATE = `
  <form method="dialog" class="entry-form" novalidate>
    <h2 data-title></h2>
    <div class="field">
      <label for="edit-value">Valor</label>
      <div class="value-input">
        <input id="edit-value" type="text" inputmode="decimal" autocomplete="off" aria-describedby="edit-unit" />
        <span id="edit-unit" class="unit"></span>
      </div>
    </div>
    <fieldset class="field chips" data-context-field>
      <legend>Contexto</legend>
      ${contextOptions}
    </fieldset>
    <div class="field">
      <label for="edit-taken-at">Quando</label>
      <input id="edit-taken-at" type="datetime-local" />
    </div>
    <div class="field">
      <label for="edit-note">Observação</label>
      <textarea id="edit-note" rows="2" maxlength="500"></textarea>
    </div>
    <div class="errors" role="alert" data-errors></div>
    <div class="dialog-actions">
      <button type="button" class="danger" data-delete>Excluir</button>
      <button type="button" class="secondary" data-cancel>Cancelar</button>
      <button type="submit" class="primary" data-save>Salvar</button>
    </div>
  </form>
`;

function openModal(dialog: HTMLDialogElement): void {
  if (typeof dialog.showModal === 'function') dialog.showModal();
  else dialog.setAttribute('open', '');
}

function closeModal(dialog: HTMLDialogElement): void {
  if (typeof dialog.close === 'function') dialog.close();
  dialog.remove();
}

/** Opens a modal editor for one measurement and resolves with what the user did. */
export function openEditDialog(measurement: Measurement, deps: EditDialogDeps): Promise<EditOutcome> {
  const type = measurement.type as EntryType;
  const dialog = document.createElement('dialog');
  dialog.className = 'edit-dialog';
  dialog.setAttribute('aria-labelledby', 'edit-title');
  dialog.innerHTML = TEMPLATE;
  document.body.append(dialog);

  const $ = <T extends Element>(selector: string) => dialog.querySelector<T>(selector)!;
  const form = $<HTMLFormElement>('form');
  const valueInput = $<HTMLInputElement>('#edit-value');
  const takenAtInput = $<HTMLInputElement>('#edit-taken-at');
  const noteInput = $<HTMLTextAreaElement>('#edit-note');
  const contextField = $<HTMLFieldSetElement>('[data-context-field]');
  const errorsBox = $<HTMLElement>('[data-errors]');
  const deleteButton = $<HTMLButtonElement>('[data-delete]');

  const title = $<HTMLElement>('[data-title]');
  title.id = 'edit-title';
  title.textContent = `Editar ${ENTRY_TYPE_LABELS[type].toLowerCase()}`;
  $('#edit-unit').textContent = ENTRY_TYPE_UNITS[type];
  valueInput.value = formatValue(measurement.value);
  takenAtInput.value = toDateTimeLocalValue(new Date(measurement.startAt));
  takenAtInput.max = toDateTimeLocalValue(deps.now());
  noteInput.value = measurement.note ?? '';
  contextField.hidden = type !== 'glucose';
  contextField.disabled = type !== 'glucose';
  for (const input of contextField.querySelectorAll<HTMLInputElement>('input')) {
    input.checked = input.value === measurement.context;
  }

  const showErrors = (errors: string[]) => {
    errorsBox.replaceChildren(
      ...errors.map((message) => Object.assign(document.createElement('p'), { textContent: message })),
    );
  };

  return new Promise<EditOutcome>((resolve) => {
    const finish = (outcome: EditOutcome) => {
      closeModal(dialog);
      resolve(outcome);
    };

    // Esc closes a modal dialog natively; treat it as cancel.
    dialog.addEventListener('cancel', (event) => {
      event.preventDefault();
      finish('cancelled');
    });
    $<HTMLButtonElement>('[data-cancel]').addEventListener('click', () => finish('cancelled'));

    let confirmingDelete = false;
    deleteButton.addEventListener('click', async () => {
      if (!confirmingDelete) {
        confirmingDelete = true;
        deleteButton.textContent = 'Confirmar exclusão';
        deleteButton.focus();
        return;
      }
      try {
        await deps.repository.remove(measurement.id);
        finish('deleted');
      } catch {
        showErrors(['Não foi possível excluir. Tente de novo.']);
      }
    });

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      const takenAt = fromDateTimeLocalValue(takenAtInput.value);
      const context =
        type === 'glucose'
          ? ((contextField.querySelector<HTMLInputElement>('input:checked')?.value as GlucoseContext) ?? undefined)
          : undefined;
      const changes = { value: parseDecimal(valueInput.value), context, note: noteInput.value, takenAt };
      const errors = [...validateEntry({ type, ...changes }), ...validateTakenAt(takenAt, deps.now())];
      if (errors.length > 0) {
        showErrors(errors);
        return;
      }
      try {
        await deps.repository.update(measurement.id, changes);
        finish('saved');
      } catch (error) {
        showErrors(error instanceof EntryValidationError ? error.errors : ['Não foi possível salvar. Tente de novo.']);
      }
    });

    openModal(dialog);
    valueInput.focus();
  });
}
