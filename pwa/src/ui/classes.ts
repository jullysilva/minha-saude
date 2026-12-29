/**
 * Shared Tailwind class lists: the vanilla-TS stand-in for components.
 *
 * Keep every class as a complete literal (no `bg-${x}`): Tailwind finds classes by
 * scanning source text. Hook classes used by scripts and tests (history-item,
 * edit-dialog, ...) are written next to these, unstyled.
 */

const focusRing = 'focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent';
const insetFocusRing = 'focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent';
// Tailwind's preflight turns off the native tap highlight, so pressing needs its own cue.
const pressFeedback = 'active:brightness-90';
const buttonBase = `min-h-12 cursor-pointer rounded-field font-semibold ${pressFeedback} ${focusRing}`;

export const ui = {
  title: 'mb-2 text-title font-bold',
  subtitle: 'text-title font-bold',
  muted: 'text-muted',
  hint: 'my-2 text-label text-muted',
  form: 'flex flex-col gap-3',
  fieldset: 'min-w-0',
  fieldLabel: 'mb-1 block text-label font-semibold text-muted',
  disclosure: 'group',
  disclosureSummary:
    "mb-1 flex min-h-tap cursor-pointer items-center text-label font-semibold text-muted before:w-[1em] before:font-bold before:content-['+'] group-open:before:content-['−']",
  fieldBase: `min-h-tap w-full rounded-field border border-border-control bg-surface px-3 py-2 text-text aria-[invalid=true]:border-danger ${focusRing}`,
  fieldText: 'text-field',
  valueWrapper: 'relative',
  valueInput: 'pr-[72px] text-value font-semibold',
  valueUnit: 'absolute top-1/2 right-3 -translate-y-1/2 text-muted',
  chipRow: 'flex flex-wrap gap-2',
  errors: 'text-small text-danger',
  status: 'min-h-[1.4em] font-medium text-success',
  // Vertical padding on the inline link grows its tap area to 44px without moving the text.
  banner:
    'mb-3 rounded-field bg-warning-soft px-3 py-2 text-small [&_a]:py-3 [&_a]:font-semibold [&_a]:whitespace-nowrap [&_a]:text-accent [&_a]:underline',
  buttonPrimary: `w-full bg-accent text-on-accent disabled:cursor-not-allowed disabled:opacity-50 ${buttonBase}`,
  buttonPrimaryInline: `flex-1 bg-accent text-on-accent ${buttonBase}`,
  buttonSecondary: `border border-border-control bg-surface px-3 text-text ${buttonBase}`,
  buttonDanger: `border border-danger bg-surface px-3 text-danger ${buttonBase}`,
  card: 'rounded-field border border-border bg-surface',
  tab: `flex min-h-tap flex-1 items-center justify-center font-medium text-muted active:bg-accent-soft aria-[current=page]:text-accent aria-[current=page]:shadow-[inset_0_2px_0_var(--accent)] ${insetFocusRing}`,
  listButton: `flex min-h-tap w-full cursor-pointer flex-col gap-0.5 px-3 py-2 text-left active:bg-accent-soft ${insetFocusRing}`,
} as const;

/**
 * A radio rendered as a chip. The native input stays (invisible, covering the chip)
 * for keyboard and screen readers; `stretch` makes chips share the row equally.
 * Only constant labels are interpolated, never user data.
 */
export function chipRadio(name: string, value: string, label: string, stretch = false): string {
  const span =
    'flex min-h-tap items-center justify-center rounded-full border border-border-control bg-surface px-3 font-medium ' +
    'peer-checked:border-accent peer-checked:bg-accent-soft peer-checked:text-accent ' +
    'peer-focus-visible:outline-2 peer-focus-visible:outline-offset-1 peer-focus-visible:outline-accent';
  return (
    `<label class="chip relative active:brightness-90${stretch ? ' flex-1' : ''}">` +
    `<input type="radio" name="${name}" value="${value}" class="peer absolute inset-0 m-0 opacity-0" />` +
    `<span class="${span}">${label}</span></label>`
  );
}
