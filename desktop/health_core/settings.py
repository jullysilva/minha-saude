"""User settings stored in the SQLite database (so a backup carries them too).

Messages are pt-BR because they are shown as-is on the settings page.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path

from health_core.contract import PLAUSIBLE_RANGES

HEIGHT_RANGE_CM = (50.0, 250.0)
BACKUP_FOLDER_NAME = "backups"


@dataclass(frozen=True)
class Settings:
    # Common references for people without diabetes; meant to be adjusted with a doctor.
    fasting_min: float = 70.0
    fasting_max: float = 99.0
    post_meal_max: float = 140.0
    height_cm: float | None = None
    backup_dir: str | None = None  # None: "backups" next to the database file


class SettingsError(ValueError):
    def __init__(self, messages: list[str]):
        super().__init__("; ".join(messages))
        self.messages = messages


def validate_settings(settings: Settings) -> list[str]:
    messages: list[str] = []
    low, high = PLAUSIBLE_RANGES["glucose"]
    glucose_fields = {
        "Jejum mínimo": settings.fasting_min,
        "Jejum máximo": settings.fasting_max,
        "Pós-refeição máximo": settings.post_meal_max,
    }
    for label, value in glucose_fields.items():
        if not low <= value <= high:
            messages.append(f"{label} precisa estar entre {low:g} e {high:g} mg/dL.")
    if settings.fasting_min >= settings.fasting_max:
        messages.append("O mínimo de jejum precisa ser menor que o máximo.")
    if settings.post_meal_max <= settings.fasting_min:
        messages.append("O máximo pós-refeição precisa ser maior que o mínimo de jejum.")
    if settings.height_cm is not None and not HEIGHT_RANGE_CM[0] <= settings.height_cm <= HEIGHT_RANGE_CM[1]:
        messages.append(f"A altura precisa estar entre {HEIGHT_RANGE_CM[0]:g} e {HEIGHT_RANGE_CM[1]:g} cm.")
    if settings.backup_dir is not None and not Path(settings.backup_dir).expanduser().is_absolute():
        messages.append("Informe o caminho completo da pasta de backup, por exemplo /home/voce/Backups.")
    return messages


def normalize(settings: Settings) -> Settings:
    """Trim the backup folder; blank means the default folder."""
    folder = (settings.backup_dir or "").strip()
    return replace(settings, backup_dir=folder or None)


def load_settings(connection: sqlite3.Connection) -> Settings:
    """Stored values over defaults. Unknown keys (from a newer app) are ignored."""
    known = {f.name for f in fields(Settings)}
    stored = {
        key: json.loads(value)
        for key, value in connection.execute("SELECT key, value FROM settings")
        if key in known
    }
    # JSON turns 165.0 into 165; callers (e.g. Streamlit number inputs) need floats.
    for key in ("fasting_min", "fasting_max", "post_meal_max", "height_cm"):
        if stored.get(key) is not None:
            stored[key] = float(stored[key])
    return Settings(**stored)


def save_settings(connection: sqlite3.Connection, settings: Settings) -> Settings:
    settings = normalize(settings)
    messages = validate_settings(settings)
    if messages:
        raise SettingsError(messages)
    with connection:
        connection.executemany(
            "INSERT INTO settings (key, value) VALUES (?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            [(key, json.dumps(value)) for key, value in asdict(settings).items()],
        )
    return settings


def backup_folder(settings: Settings, db_path: Path) -> Path:
    if settings.backup_dir:
        return Path(settings.backup_dir).expanduser()
    return db_path.parent / BACKUP_FOLDER_NAME


def body_mass_index(weight_kg: float, height_cm: float) -> float:
    meters = height_cm / 100
    return weight_kg / (meters * meters)
