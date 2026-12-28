import { type Page, expect, test } from '@playwright/test';

test.use({ timezoneId: 'America/Sao_Paulo' });

async function register(page: Page, value: string, context?: string) {
  await page.getByLabel('Valor').fill(value);
  if (context) await page.getByRole('radio', { name: context, exact: true }).check();
  await page.getByRole('button', { name: 'Salvar' }).click();
  await expect(page.getByRole('status')).toContainText('Salvo:');
}

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date('2026-12-28T18:00:00Z')); // 15:00 local
  await page.goto('/');
  await register(page, '142', 'Pós-refeição');
  await page.getByRole('radio', { name: 'Peso', exact: true }).check();
  await register(page, '72,4');
  await page.getByRole('navigation').getByRole('link', { name: 'Histórico' }).click();
});

test('lists today entries newest first and filters by type', async ({ page }) => {
  await expect(page.getByRole('heading', { level: 2, name: 'Hoje' })).toBeVisible();
  const items = page.locator('.history-item');
  await expect(items).toHaveCount(2);

  await page.getByRole('radio', { name: 'Peso', exact: true }).check();
  await expect(items).toHaveCount(1);
  await expect(items.first()).toContainText('72,4 kg');
});

test('edits a reading through the dialog', async ({ page }) => {
  await page.getByRole('button', { name: /Glicemia 142 mg\/dL/ }).click();
  const dialog = page.getByRole('dialog', { name: 'Editar glicemia' });
  await expect(dialog).toBeVisible();
  await expect(dialog.getByLabel('Valor')).toBeFocused();

  await dialog.getByLabel('Valor').fill('138');
  await dialog.getByRole('radio', { name: 'Pré-refeição', exact: true }).check();
  await dialog.getByRole('button', { name: 'Salvar' }).click();

  await expect(dialog).toBeHidden();
  await expect(page.getByRole('status')).toHaveText('Registro atualizado.');
  await expect(page.getByRole('button', { name: /Glicemia 138 mg\/dL.*Pré-refeição/ })).toBeVisible();
});

test('deletes only after confirmation and keeps it for export', async ({ page }) => {
  await page.getByRole('button', { name: /Peso 72,4 kg/ }).click();
  const dialog = page.getByRole('dialog', { name: 'Editar peso' });
  await dialog.getByRole('button', { name: 'Excluir' }).click();
  await expect(dialog.getByRole('button', { name: 'Confirmar exclusão' })).toBeFocused();
  await dialog.getByRole('button', { name: 'Confirmar exclusão' }).click();

  await expect(page.getByRole('status')).toHaveText('Registro excluído. A exclusão vai na próxima exportação.');
  await expect(page.locator('.history-item')).toHaveCount(1);

  await page.getByRole('navigation').getByRole('link', { name: 'Exportar' }).click();
  await expect(page.locator('[data-deleted-count]')).toHaveText('1');
});

test('Esc closes the dialog without changes and returns focus', async ({ page }) => {
  const item = page.getByRole('button', { name: /Glicemia 142 mg\/dL/ });
  await item.click();
  await page.getByRole('dialog').getByLabel('Valor').fill('999');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
  await expect(item).toBeFocused();
  await expect(item).toContainText('142 mg/dL');
});
