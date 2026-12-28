# PWA (phone)

Offline entry app: Vite + TypeScript (no framework) + vite-plugin-pwa + Dexie (IndexedDB).

```
src/
├── contract/types.ts            # generated from ../contract/sync-file.schema.json — do not edit
├── domain/                      # time formatting (local offset) and entry validation
├── db/                          # Dexie database and measurements repository
├── sync/export.ts               # sync file builder, device id, export reminder
└── app/                         # hash router and screens
e2e/                             # Playwright (Pixel 7 and iPhone 14 viewports)
```

## Commands

```bash
npm install
npm run dev              # dev server
npm test                 # unit tests + coverage (Vitest, fake-indexeddb, happy-dom)
npm run test:e2e         # build + preview + Playwright (incl. offline check)
npm run typecheck        # app code and Node configs, type-checked separately
npm run generate:types   # after any change to the contract schema
```

Plausible value ranges come from `../contract/plausible-ranges.json`, the same file the desktop uses on import.
