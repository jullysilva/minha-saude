import { type Page, expect, test } from '@playwright/test';

test.use({ timezoneId: 'America/Sao_Paulo' });

/** Reads the stored measurements straight from IndexedDB, as the export would. */
async function storedMeasurements(page: Page) {
  return page.evaluate(
    () =>
      new Promise<Array<Record<string, unknown>>>((resolve, reject) => {
        const open = indexedDB.open('minha-saude');
        open.onerror = () => reject(open.error);
        open.onsuccess = () => {
          const request = open.result.transaction('measurements').objectStore('measurements').getAll();
          request.onsuccess = () => resolve(request.result);
          request.onerror = () => reject(request.error);
        };
      }),
  );
}

test.beforeEach(async ({ page }) => {
  // 15:00 local: outside the suggestion windows, so the context must be chosen.
  await page.clock.setFixedTime(new Date('2026-12-28T18:00:00Z'));
  await page.goto('/');
});

test('registers a glucose reading in three steps', async ({ page }) => {
  const value = page.getByLabel('Valor');
  await expect(value).toBeFocused();

  await value.fill('142');
  await page.getByRole('radio', { name: 'Pós-refeição', exact: true }).check();
  await page.getByRole('button', { name: 'Salvar' }).click();

  await expect(page.getByRole('status')).toHaveText('Salvo: glicemia de 142 mg/dL.');
  await expect(value).toHaveValue('');
  const [saved] = await storedMeasurements(page);
  expect(saved).toMatchObject({ type: 'glucose', value: 142, context: 'post_meal', source: 'manual' });
  expect(saved?.startAt).toBe('2026-12-28T15:00:00-03:00');
});

test('registers weight with a comma decimal and remembers the type', async ({ page }) => {
  await page.getByRole('radio', { name: 'Peso', exact: true }).check();
  await expect(page.getByRole('group', { name: 'Contexto' })).toBeHidden();

  await page.getByLabel('Valor').fill('72,4');
  await page.getByLabel('Valor').press('Enter');
  await expect(page.getByRole('status')).toHaveText('Salvo: peso de 72,4 kg.');

  await page.reload();
  await expect(page.getByRole('radio', { name: 'Peso' })).toBeChecked();
});

test('blocks an implausible value and a missing context', async ({ page }) => {
  await page.getByLabel('Valor').fill('980');
  await page.getByRole('button', { name: 'Salvar' }).click();

  const alert = page.getByRole('alert');
  await expect(alert).toContainText('fora da faixa plausível (20 a 600 mg/dL)');
  await expect(alert).toContainText('Escolha o contexto da medição.');
  await expect(page.getByLabel('Valor')).toHaveAttribute('aria-invalid', 'true');
  expect(await storedMeasurements(page)).toHaveLength(0);
});

test('shows the export reminder after the first entry', async ({ page }) => {
  await page.getByLabel('Valor').fill('98');
  await page.getByRole('radio', { name: 'Jejum', exact: true }).check();
  await page.getByRole('button', { name: 'Salvar' }).click();

  await expect(page.getByText('Você ainda não exportou seus registros.')).toBeVisible();
  await page.getByRole('link', { name: 'Exportar agora' }).click();
  await expect(page).toHaveURL(/#\/exportar$/);
});

test('saves while offline', async ({ page, context }) => {
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
  });
  await page.reload();
  await context.setOffline(true);
  await page.reload();

  await page.getByLabel('Valor').fill('105');
  await page.getByRole('radio', { name: 'Outro', exact: true }).check();
  await page.getByRole('button', { name: 'Salvar' }).click();
  await expect(page.getByRole('status')).toHaveText('Salvo: glicemia de 105 mg/dL.');
  await context.setOffline(false);
});
