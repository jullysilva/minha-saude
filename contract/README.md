# Contract

`sync-file.schema.json` is the single source of truth for the file the phone PWA exports and the desktop app imports.

- Python models in `desktop/health_core/contract_models.py` are **generated** from it (`desktop/scripts/generate_models.sh`). Do not edit them by hand.
- TypeScript types in `pwa/src/contract/types.ts` are **generated** from it (`npm run generate:types` in `pwa/`).
- `plausible-ranges.json` holds the accepted value range per metric type, used by the PWA on entry and by the desktop on import.
- `examples/` holds fixtures used by the tests of both sides.

## Rules

- Any breaking change bumps `schemaVersion`; the desktop keeps accepting older versions.
- Values are stored in canonical units (mg/dL, kg, bpm, minutes, %).
- Every timestamp carries a timezone offset.
- `context` is required for manual glucose readings and forbidden for other metric types.
