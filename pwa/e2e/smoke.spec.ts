import { expect, test } from '@playwright/test';

test('opens on the entry screen and navigates between tabs', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { level: 1, name: 'Registrar' })).toBeVisible();

  const nav = page.getByRole('navigation', { name: 'Navegação principal' });
  await nav.getByRole('link', { name: 'Histórico' }).click();
  await expect(page).toHaveURL(/#\/historico$/);
  await expect(page.getByRole('heading', { level: 1, name: 'Histórico' })).toBeVisible();
  await expect(nav.getByRole('link', { name: 'Histórico' })).toHaveAttribute('aria-current', 'page');

  await nav.getByRole('link', { name: 'Exportar' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Exportar' })).toBeVisible();
});

test('tab bar keeps tap targets of at least 44px', async ({ page }) => {
  await page.goto('/');
  for (const link of await page.locator('#tabs a').all()) {
    const box = await link.boundingBox();
    expect(box?.height).toBeGreaterThanOrEqual(44);
  }
});

test('exposes an installable manifest', async ({ page, request }) => {
  await page.goto('/');
  const href = await page.locator('link[rel="manifest"]').getAttribute('href');
  expect(href).toBeTruthy();
  const manifest = await (await request.get(href!)).json();
  expect(manifest).toMatchObject({ name: 'Minha Saúde', lang: 'pt-BR', display: 'standalone' });
  expect(manifest.icons.map((icon: { sizes: string }) => icon.sizes)).toEqual(
    expect.arrayContaining(['192x192', '512x512']),
  );
});

test('works offline after the first visit', async ({ page, context }) => {
  await page.goto('/');
  await page.evaluate(async () => {
    await navigator.serviceWorker.ready;
  });
  await page.reload(); // let the service worker take control of the page
  await context.setOffline(true);
  await page.reload();
  await expect(page.getByRole('heading', { level: 1, name: 'Registrar' })).toBeVisible();
  await context.setOffline(false);
});
