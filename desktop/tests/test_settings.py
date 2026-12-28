from dataclasses import replace
from pathlib import Path

import pytest

from health_core.settings import (
    Settings,
    SettingsError,
    backup_folder,
    body_mass_index,
    load_settings,
    save_settings,
    validate_settings,
)


def test_defaults_when_nothing_is_stored(connection):
    assert load_settings(connection) == Settings()


def test_saves_and_loads_every_field(connection, tmp_path: Path):
    wanted = Settings(fasting_min=80, fasting_max=130, post_meal_max=180, height_cm=165, backup_dir=str(tmp_path))
    assert save_settings(connection, wanted) == wanted
    assert load_settings(connection) == wanted


def test_numbers_always_load_as_floats(connection):
    save_settings(connection, Settings(fasting_min=80, height_cm=165))
    loaded = load_settings(connection)
    assert isinstance(loaded.fasting_min, float)
    assert isinstance(loaded.height_cm, float)


def test_saving_again_overwrites(connection):
    save_settings(connection, Settings(height_cm=160))
    save_settings(connection, Settings(height_cm=None))
    assert load_settings(connection).height_cm is None


def test_ignores_keys_written_by_a_newer_app(connection):
    connection.execute("INSERT INTO settings (key, value) VALUES ('future_option', 'true')")
    assert load_settings(connection) == Settings()


def test_blank_backup_folder_means_default(connection):
    assert save_settings(connection, Settings(backup_dir="   ")).backup_dir is None


def test_invalid_settings_are_not_saved(connection):
    with pytest.raises(SettingsError) as error:
        save_settings(connection, Settings(fasting_min=120, fasting_max=100, height_cm=300))
    assert "O mínimo de jejum precisa ser menor que o máximo." in error.value.messages
    assert load_settings(connection) == Settings()


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"fasting_min": 10}, "Jejum mínimo precisa estar entre 20 e 600 mg/dL."),
        ({"post_meal_max": 700}, "Pós-refeição máximo precisa estar entre 20 e 600 mg/dL."),
        ({"fasting_min": 99, "fasting_max": 99}, "O mínimo de jejum precisa ser menor que o máximo."),
        ({"post_meal_max": 60}, "O máximo pós-refeição precisa ser maior que o mínimo de jejum."),
        ({"height_cm": 30}, "A altura precisa estar entre 50 e 250 cm."),
        ({"backup_dir": "Backups"}, "Informe o caminho completo da pasta de backup, por exemplo /home/voce/Backups."),
    ],
)
def test_validation_messages(changes, message):
    assert message in validate_settings(replace(Settings(), **changes))


def test_home_relative_backup_folder_is_accepted():
    assert validate_settings(Settings(backup_dir="~/Backups")) == []
    assert backup_folder(Settings(backup_dir="~/Backups"), Path("/x/db.sqlite3")) == Path.home() / "Backups"


def test_default_backup_folder_sits_next_to_the_database():
    assert backup_folder(Settings(), Path("/data/health.sqlite3")) == Path("/data/backups")


def test_body_mass_index():
    assert body_mass_index(72.4, 165) == pytest.approx(26.59, abs=0.01)
