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
uv run streamlit run app/main.py  # app at http://localhost:8501 (import page)
uv run python -m health_core import ~/Downloads/minha-saude-*.json   # or import from the terminal
uv run playwright install chromium   # once, for the browser test
uv run pytest                     # tests + coverage
./scripts/generate_models.sh      # after any change to contract/sync-file.schema.json
```

The database lives at `~/.minha-saude/health.sqlite3` (override with `--db` or `MINHA_SAUDE_DB`).
Importing is idempotent: the same file can be imported again safely, and a newer edit or deletion
from the phone replaces the stored record.
