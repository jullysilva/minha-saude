import type { GlucoseContext, Measurement } from '../../contract/types';
import { chipRadio, ui } from '../../ui/classes';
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
  .map((c) => chipRadio('edit-context', c, GLUCOSE_CONTEXT_LABELS[c]))
  .join('');

const TEMPLATE = `
  <form method="dialog" class="${ui.form}" novalidate>
    <h2 class="${ui.subtitle}" data-title></h2>
    <div>
      <label for="edit-value" class="${ui.fieldLabel}">Valor</label>
      <div class="${ui.valueWrapper}">
        <input id="edit-value" type="text" inputmode="decimal" autocomplete="off" aria-describedby="edit-unit" class="${ui.fieldBase} ${ui.valueInput}" />
        <span id="edit-unit" class="${ui.valueUnit}"></span>
      </div>
    </div>
    <fieldset class="${ui.fieldset} ${ui.chipRow}" data-context-field>
      <legend class="${ui.fieldLabel}">Contexto</legend>
      ${contextOptions}
    </fieldset>
    <div>
      <label for="edit-taken-at" class="${ui.fieldLabel}">Quando</label>
      <input id="edit-taken-at" type="datetime-local" class="${ui.fieldBase} ${ui.fieldText}" />
    </div>
    <div>
      <label for="edit-note" class="${ui.fieldLabel}">Observação</label>
      <textarea id="edit-note" rows="2" maxlength="500" class="${ui.fieldBase} ${ui.fieldText}"></textarea>
    </div>
    <div class="${ui.errors}" role="alert" data-errors></div>
    <div class="flex gap-2">
      <button type="button" class="${ui.buttonDanger}" data-delete>Excluir</button>
      <button type="button" class="${ui.buttonSecondary}" data-cancel>Cancelar</button>
      <button type="submit" class="${ui.buttonPrimaryInline}" data-save>Salvar</button>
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
  // Preflight zeroes margins, so m-auto restores the native centring of a modal dialog.
  dialog.className =
    'edit-dialog m-auto w-[min(100%-32px,480px)] rounded-dialog border border-border bg-bg p-4 text-text backdrop:bg-black/45';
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

    // Blocks double taps: a second save or delete while one is pending would repeat it.
    const actionButtons = [deleteButton, $<HTMLButtonElement>('[data-save]')];
    let busy = false;
    const run = async (action: () => Promise<void>) => {
      if (busy) return;
      busy = true;
      actionButtons.forEach((button) => (button.disabled = true));
      try {
        await action();
      } finally {
        busy = false;
        actionButtons.forEach((button) => (button.disabled = false));
      }
    };

    let confirmingDelete = false;
    deleteButton.addEventListener('click', async () => {
      if (busy) return;
      if (!confirmingDelete) {
        confirmingDelete = true;
        deleteButton.textContent = 'Confirmar exclusão';
        deleteButton.focus();
        return;
      }
      await run(async () => {
        try {
          await deps.repository.remove(measurement.id);
          finish('deleted');
        } catch {
          showErrors(['Não foi possível excluir. Tente de novo.']);
        }
      });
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
      await run(async () => {
        try {
          await deps.repository.update(measurement.id, changes);
          finish('saved');
        } catch (error) {
          showErrors(error instanceof EntryValidationError ? error.errors : ['Não foi possível salvar. Tente de novo.']);
        }
      });
    });

    openModal(dialog);
    valueInput.focus();
  });
}
