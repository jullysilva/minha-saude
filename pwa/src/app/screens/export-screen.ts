import type { HealthDatabase } from '../../db/database';
import { ui } from '../../ui/classes';
import { daysBetween } from '../../domain/time';
import { type DeliveryPlatform, deliverFile, pickDeliveryMethod, toJsonFile } from '../../sync/deliver';
import { buildSyncFile, getLastExportAt, isExportOverdue, markExported, syncFileName } from '../../sync/export';

export interface ExportScreenDeps {
  db: HealthDatabase;
  now: () => Date;
  platform: DeliveryPlatform;
}

// Static markup only: no user data is interpolated.
const TEMPLATE = `
  <h1 class="${ui.title}">Exportar</h1>
  <p class="${ui.muted}">Gera um arquivo com todos os registros para importar no PC.</p>
  <dl class="${ui.card} my-3 grid gap-2 p-3 [&_dt]:text-muted [&_dd]:text-right [&_dd]:font-semibold">
    <div class="flex justify-between gap-3"><dt>Registros ativos</dt><dd data-active-count></dd></div>
    <div class="flex justify-between gap-3"><dt>Exclusões a enviar</dt><dd data-deleted-count></dd></div>
    <div class="flex justify-between gap-3"><dt>Última exportação</dt><dd data-last-export></dd></div>
  </dl>
  <p class="${ui.banner}" data-overdue hidden>Faz tempo que você não exporta. Exporte para não perder registros.</p>
  <p class="${ui.muted}" data-empty hidden>Ainda não há registros para exportar.</p>
  <button type="button" class="${ui.buttonPrimary}" data-export-button></button>
  <p class="${ui.hint}">O arquivo contém seus dados de saúde. Envie só para um destino seu, como o seu e-mail ou o seu Drive.</p>
  <div class="${ui.errors}" role="alert" data-errors></div>
  <p class="${ui.status}" role="status" data-status></p>
`;

const dateFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' });

function describeLastExport(lastExportAt: Date | null, now: Date): string {
  if (!lastExportAt) return 'Nunca';
  const days = daysBetween(lastExportAt, now);
  const ago = days === 0 ? 'hoje' : days === 1 ? 'há 1 dia' : `há ${days} dias`;
  return `${dateFormat.format(lastExportAt)} (${ago})`;
}

export async function renderExportScreen(container: HTMLElement, deps: ExportScreenDeps): Promise<void> {
  container.innerHTML = TEMPLATE;
  const button = container.querySelector<HTMLButtonElement>('[data-export-button]')!;
  const errors = container.querySelector<HTMLElement>('[data-errors]')!;
  const status = container.querySelector<HTMLElement>('[data-status]')!;
  const set = (selector: string, text: string) => {
    container.querySelector(selector)!.textContent = text;
  };

  const probe = new File(['{}'], 'probe.json', { type: 'application/json' });
  const method = pickDeliveryMethod(deps.platform, probe);
  button.textContent = method === 'share' ? 'Compartilhar arquivo' : 'Baixar arquivo';

  const refreshSummary = async () => {
    const all = await deps.db.measurements.toArray();
    const deleted = all.filter((m) => m.deletedAt).length;
    set('[data-active-count]', String(all.length - deleted));
    set('[data-deleted-count]', String(deleted));
    set('[data-last-export]', describeLastExport(await getLastExportAt(deps.db), deps.now()));
    container.querySelector<HTMLElement>('[data-overdue]')!.hidden = !(await isExportOverdue(deps.db, deps.now()));
    container.querySelector<HTMLElement>('[data-empty]')!.hidden = all.length > 0;
    button.disabled = all.length === 0;
  };

  button.addEventListener('click', async () => {
    errors.textContent = '';
    status.textContent = '';
    button.disabled = true;
    try {
      const now = deps.now();
      const syncFile = await buildSyncFile(deps.db, now);
      const result = await deliverFile(deps.platform, toJsonFile(syncFile, syncFileName(now)));
      if (result === 'delivered') {
        await markExported(deps.db, now);
        const count = syncFile.measurements.length;
        status.textContent = `Arquivo gerado com ${count} ${count === 1 ? 'registro' : 'registros'}.`;
      } else {
        status.textContent = 'Compartilhamento cancelado. Nada foi marcado como exportado.';
      }
    } catch {
      errors.textContent = 'Não foi possível gerar o arquivo. Tente de novo.';
    } finally {
      await refreshSummary();
    }
  });

  await refreshSummary();
}
