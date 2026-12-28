import { readFile } from 'node:fs/promises';
import { expect, test } from '@playwright/test';
import Ajv2020 from 'ajv/dist/2020.js';
import addFormats from 'ajv-formats';

test.use({ timezoneId: 'America/Sao_Paulo' });

const schemaUrl = new URL('../../contract/sync-file.schema.json', import.meta.url);

test.beforeEach(async ({ page }) => {
  await page.clock.setFixedTime(new Date('2026-12-28T11:00:00Z')); // 08:00 local
  await page.goto('/');
});

test('starts empty with the export disabled', async ({ page }) => {
  await page.goto('/#/exportar');
  await expect(page.getByText('Ainda não há registros para exportar.')).toBeVisible();
  await expect(page.getByRole('button', { name: /arquivo/ })).toBeDisabled();
});

test('downloads a contract-valid file and clears the reminder', async ({ page }) => {
  // Fasting is pre-selected at 08:00, so this is the three-tap path.
  await page.getByLabel('Valor').fill('98');
  await page.getByRole('button', { name: 'Salvar' }).click();
  await expect(page.getByRole('status')).toHaveText('Salvo: glicemia de 98 mg/dL.');

  await page.getByRole('link', { name: 'Exportar agora' }).click();
  await expect(page.getByText('Faz tempo que você não exporta.')).toBeVisible();

  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Baixar arquivo' }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe('minha-saude-20261228-0800.json');

  const content = JSON.parse(await readFile((await download.path())!, 'utf-8'));
  const ajv = new Ajv2020({ allErrors: true, strict: false });
  addFormats(ajv);
  const validate = ajv.compile(JSON.parse(await readFile(schemaUrl, 'utf-8')));
  expect(validate(content), JSON.stringify(validate.errors)).toBe(true);
  expect(content.measurements).toHaveLength(1);

  await expect(page.getByRole('status')).toHaveText('Arquivo gerado com 1 registro.');
  await expect(page.getByText('Faz tempo que você não exporta.')).toBeHidden();

  await page.getByRole('link', { name: 'Registrar' }).click();
  await expect(page.getByText('Exportar agora')).toBeHidden();
});
