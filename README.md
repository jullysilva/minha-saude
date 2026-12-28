# Minha Saúde

Personal health tracker: quick entry on the phone, analysis on the PC, 100% local.

| Folder | What | Stack |
|---|---|---|
| `contract/` | JSON Schema of the phone → PC sync file (single source of truth) | JSON Schema 2020-12 |
| `pwa/` | Offline phone app for glucose and weight entry | Vite + TypeScript + Dexie, deployed to GitHub Pages |
| `desktop/` | Imports, SQLite storage, analysis, dashboard | Python 3.12+, Pydantic, Streamlit |

## Desktop

```bash
cd desktop
uv sync
uv run pytest                     # tests + coverage
./scripts/generate_models.sh      # after any change to contract/sync-file.schema.json
```
