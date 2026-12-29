// @vitest-environment happy-dom
import 'fake-indexeddb/auto';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { Measurement } from '../../contract/types';
import { HealthDatabase } from '../../db/database';
import { EntryValidationError, MeasurementsRepository } from '../../db/measurements-repository';
import { type EditOutcome, openEditDialog } from './edit-dialog';

const NOW = new Date('2026-12-28T18:00:00Z'); // 15:00 local
const TAKEN_AT = new Date('2026-12-28T10:00:00Z'); // 07:00 local

let db: HealthDatabase;
let repository: MeasurementsRepository;
let glucose: Measurement;
let outcome: Promise<EditOutcome>;

const dialog = () => document.querySelector<HTMLDialogElement>('dialog.edit-dialog');
const $ = <T extends Element>(selector: string) => dialog()!.querySelector<T>(selector)!;
const errorsText = () => $<HTMLElement>('[data-errors]').textContent;
const submit = () => $<HTMLFormElement>('form').dispatchEvent(new Event('submit', { cancelable: true }));

beforeEach(async () => {
  document.body.innerHTML = '';
  db = new HealthDatabase(`test-${crypto.randomUUID()}`);
  repository = new MeasurementsRepository(db, () => NOW);
  glucose = await repository.create({
    type: 'glucose',
    value: 98.5,
    context: 'fasting',
    note: 'antes do café',
    takenAt: TAKEN_AT,
  });
});

afterEach(async () => {
  await db.delete();
});

function open(measurement: Measurement = glucose) {
  outcome = openEditDialog(measurement, { repository, now: () => NOW });
}

describe('openEditDialog', () => {
  it('prefills every field and focuses the value', () => {
    open();
    expect($('[data-title]').textContent).toBe('Editar glicemia');
    expect($<HTMLInputElement>('#edit-value').value).toBe('98,5');
    expect($<HTMLInputElement>('#edit-taken-at').value).toBe('2026-12-28T07:00');
    expect($<HTMLTextAreaElement>('#edit-note').value).toBe('antes do café');
    expect($<HTMLInputElement>('input[name="edit-context"]:checked').value).toBe('fasting');
    expect(document.activeElement).toBe($('#edit-value'));
    expect(dialog()!.getAttribute('aria-labelledby')).toBe('edit-title');
  });

  it('hides context for weight', async () => {
    const weight = await repository.create({ type: 'weight', value: 72, takenAt: TAKEN_AT });
    open(weight);
    expect($('[data-title]').textContent).toBe('Editar peso');
    expect($<HTMLFieldSetElement>('[data-context-field]').hidden).toBe(true);
  });

  it('saves the edited values and removes the dialog', async () => {
    open();
    $<HTMLInputElement>('#edit-value').value = '101';
    $<HTMLInputElement>('input[name="edit-context"][value="pre_meal"]').checked = true;
    $<HTMLTextAreaElement>('#edit-note').value = '';
    submit();
    expect(await outcome).toBe('saved');
    expect(dialog()).toBeNull();
    const stored = await db.measurements.get(glucose.id);
    expect(stored).toMatchObject({ value: 101, context: 'pre_meal' });
    expect(stored).not.toHaveProperty('note');
  });

  it('keeps the dialog open with errors for invalid input', async () => {
    open();
    $<HTMLInputElement>('#edit-value').value = '980';
    $<HTMLInputElement>('#edit-taken-at').value = '2026-12-30T08:00';
    submit();
    await vi.waitFor(() => expect(errorsText()).toContain('fora da faixa plausível'));
    expect(errorsText()).toContain('A data não pode estar no futuro.');
    expect(dialog()).not.toBeNull();
    expect((await db.measurements.get(glucose.id))?.value).toBe(98.5);
  });

  it('shows repository errors and generic failures', async () => {
    const update = vi.spyOn(repository, 'update');
    update.mockRejectedValueOnce(new EntryValidationError(['Erro do repositório.']));
    open();
    submit();
    await vi.waitFor(() => expect(errorsText()).toBe('Erro do repositório.'));
    update.mockRejectedValueOnce(new Error('quota'));
    submit();
    await vi.waitFor(() => expect(errorsText()).toBe('Não foi possível salvar. Tente de novo.'));
  });

  it('needs a second tap to delete, then soft deletes', async () => {
    open();
    const deleteButton = $<HTMLButtonElement>('[data-delete]');
    deleteButton.click();
    expect(deleteButton.textContent).toBe('Confirmar exclusão');
    expect((await db.measurements.get(glucose.id))?.deletedAt).toBeUndefined();
    deleteButton.click();
    expect(await outcome).toBe('deleted');
    expect((await db.measurements.get(glucose.id))?.deletedAt).toBeDefined();
  });

  it('saves once when Salvar is tapped twice quickly', async () => {
    const update = vi.spyOn(repository, 'update');
    open();
    submit();
    expect($<HTMLButtonElement>('[data-save]').disabled).toBe(true);
    submit();
    expect(await outcome).toBe('saved');
    expect(update).toHaveBeenCalledTimes(1);
  });

  it('deletes once when the confirmation is tapped twice quickly', async () => {
    const remove = vi.spyOn(repository, 'remove');
    open();
    const deleteButton = $<HTMLButtonElement>('[data-delete]');
    deleteButton.click();
    deleteButton.click();
    deleteButton.click();
    expect(await outcome).toBe('deleted');
    expect(remove).toHaveBeenCalledTimes(1);
  });

  it('re-enables the buttons after a failed save', async () => {
    vi.spyOn(repository, 'update').mockRejectedValueOnce(new Error('quota'));
    open();
    submit();
    await vi.waitFor(() => expect(errorsText()).toBe('Não foi possível salvar. Tente de novo.'));
    expect($<HTMLButtonElement>('[data-save]').disabled).toBe(false);
    expect($<HTMLButtonElement>('[data-delete]').disabled).toBe(false);
  });

  it('reports a failed deletion', async () => {
    vi.spyOn(repository, 'remove').mockRejectedValueOnce(new Error('quota'));
    open();
    $<HTMLButtonElement>('[data-delete]').click();
    $<HTMLButtonElement>('[data-delete]').click();
    await vi.waitFor(() => expect(errorsText()).toBe('Não foi possível excluir. Tente de novo.'));
  });

  it('cancels with the button or Esc without changing anything', async () => {
    open();
    $<HTMLButtonElement>('[data-cancel]').click();
    expect(await outcome).toBe('cancelled');

    open();
    dialog()!.dispatchEvent(new Event('cancel', { cancelable: true }));
    expect(await outcome).toBe('cancelled');
    expect((await db.measurements.get(glucose.id))?.value).toBe(98.5);
  });

  it('falls back to the open attribute when showModal is unavailable', () => {
    const showModal = HTMLDialogElement.prototype.showModal;
    const close = HTMLDialogElement.prototype.close;
    // @ts-expect-error simulating an older browser
    HTMLDialogElement.prototype.showModal = undefined;
    // @ts-expect-error simulating an older browser
    HTMLDialogElement.prototype.close = undefined;
    try {
      open();
      expect(dialog()!.hasAttribute('open')).toBe(true);
      $<HTMLButtonElement>('[data-cancel]').click();
      expect(dialog()).toBeNull();
    } finally {
      HTMLDialogElement.prototype.showModal = showModal;
      HTMLDialogElement.prototype.close = close;
    }
  });
});
