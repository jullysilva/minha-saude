"""pt-BR display helpers shared by the Streamlit pages."""

from __future__ import annotations

from datetime import date, datetime

METRIC_LABELS: dict[str, str] = {
    "glucose": "Glicemia",
    "weight": "Peso",
    "steps": "Passos",
    "heart_rate": "Frequência cardíaca",
    "sleep": "Sono",
    "spo2": "SpO2",
    "stress": "Estresse",
    "calories": "Calorias",
}


def format_local_datetime(iso_value: str | None) -> str:
    """ISO timestamp (any offset) shown in the PC's local time, e.g. 28/12/2026 15:36."""
    if not iso_value:
        return "—"
    return datetime.fromisoformat(iso_value).astimezone().strftime("%d/%m/%Y %H:%M")


def format_decimal(value: float, digits: int = 1) -> str:
    """pt-BR decimal comma; trailing zeros dropped (72.0 -> "72", 72.4 -> "72,4")."""
    text = f"{value:.{digits}f}"
    if "." in text:  # never strip the zeros of the integer part (100 must stay 100)
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",")


def plural(count: int, singular: str, plural_form: str) -> str:
    return f"{count} {singular if count == 1 else plural_form}"


GLUCOSE_CONTEXT_LABELS: dict[str | None, str] = {
    "fasting": "Jejum",
    "pre_meal": "Pré-refeição",
    "post_meal": "Pós-refeição",
    "bedtime": "Antes de dormir",
    "other": "Outro",
    None: "Sem contexto",
}

CLASSIFICATION_LABELS: dict[str, str] = {
    "below": "Abaixo da faixa",
    "in_range": "Na faixa",
    "above": "Acima da faixa",
}


def format_date(value: date) -> str:
    return value.strftime("%d/%m/%Y")


def format_signed(value: float, digits: int = 1) -> str:
    """Signed pt-BR number with a true minus sign: +0,5 / −1,2 / 0."""
    text = format_decimal(abs(value), digits)
    if text == "0":
        return "0"
    return ("+" if value > 0 else "−") + text
