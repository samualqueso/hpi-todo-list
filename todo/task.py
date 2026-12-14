"""Modelo de tarea y reglas de validación de campos."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re
import uuid

VALID_PRIORITIES: tuple[str, ...] = ("low", "medium", "high")
VALID_STATUSES: tuple[str, ...] = ("pending", "completed")
TASK_FIELDS: tuple[str, ...] = (
    "id",
    "title",
    "description",
    "priority",
    "due_date",
    "status",
)

_UUID_CANONICAL_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
_DATE_STRICT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class TodoError(Exception):
    """Error base de dominio y almacenamiento de la aplicación."""


class TaskValidationError(TodoError):
    """Error de validación en los campos de una tarea."""


def validate_id(value: object) -> str:
    """Valida que el identificador sea un UUID canónico en minúsculas (8-4-4-4-12)."""
    if not isinstance(value, str) or not _UUID_CANONICAL_RE.fullmatch(value):
        raise TaskValidationError(
            f"Campo 'id' inválido: {value!r}. Debe ser un UUID canónico en minúsculas."
        )
    try:
        parsed = uuid.UUID(value)
    except ValueError as exc:
        raise TaskValidationError(
            f"Campo 'id' inválido: {value!r}. No es un UUID válido."
        ) from exc
    if str(parsed) != value:
        raise TaskValidationError(
            f"Campo 'id' inválido: {value!r}. Debe usar formato UUID canónico en minúsculas."
        )
    return value


def validate_title(value: object) -> str:
    """Valida que el título sea texto no vacío tras recortar espacios en los extremos."""
    if not isinstance(value, str):
        raise TaskValidationError(
            f"Campo 'title' inválido: {value!r}. Debe ser una cadena de texto."
        )
    stripped = value.strip()
    if not stripped:
        raise TaskValidationError(
            "Campo 'title' inválido: no puede estar vacío ni contener solo espacios."
        )
    return stripped


def validate_description(value: object) -> str:
    """Valida que la descripción sea una cadena de texto (puede estar vacía)."""
    if not isinstance(value, str):
        raise TaskValidationError(
            f"Campo 'description' inválido: {value!r}. Debe ser una cadena de texto."
        )
    return value


def validate_priority(value: object) -> str:
    """Valida que la prioridad sea 'low', 'medium' o 'high' en minúsculas exactas."""
    if not isinstance(value, str) or value not in VALID_PRIORITIES:
        raise TaskValidationError(
            f"Campo 'priority' inválido: {value!r}. Valores permitidos: {', '.join(VALID_PRIORITIES)}."
        )
    return value


def validate_status(value: object) -> str:
    """Valida que el estado sea 'pending' o 'completed' en minúsculas exactas."""
    if not isinstance(value, str) or value not in VALID_STATUSES:
        raise TaskValidationError(
            f"Campo 'status' inválido: {value!r}. Valores permitidos: {', '.join(VALID_STATUSES)}."
        )
    return value


def validate_due_date(value: object) -> date:
    """Valida que la fecha sea real y cumpla el formato estricto YYYY-MM-DD."""
    if type(value) is date:
        return value
    if not isinstance(value, str) or not _DATE_STRICT_RE.fullmatch(value):
        raise TaskValidationError(
            f"Campo 'due_date' inválido: {value!r}. Debe tener formato estricto YYYY-MM-DD."
        )
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise TaskValidationError(
            f"Campo 'due_date' inválido: {value!r}. La fecha no existe en el calendario."
        ) from exc


@dataclass
class Task:
    """Representación validada de una tarea de la To-do list."""

    id: str
    title: str
    description: str
    priority: str
    due_date: date
    status: str = "pending"

    def __post_init__(self) -> None:
        self.id = validate_id(self.id)
        self.title = validate_title(self.title)
        self.description = validate_description(self.description)
        self.priority = validate_priority(self.priority)
        self.due_date = validate_due_date(self.due_date)
        self.status = validate_status(self.status)

    @classmethod
    def create(
        cls,
        *,
        title: str,
        priority: str,
        due_date: str | date,
        description: str = "",
    ) -> Task:
        """Crea una tarea nueva con UUID v4 asignado y estado inicial 'pending'."""
        return cls(
            id=str(uuid.uuid4()),
            title=title,
            description=description,
            priority=priority,
            due_date=due_date,
            status="pending",
        )

    def to_dict(self) -> dict[str, str]:
        """Serializa la tarea a un diccionario con los seis campos acordados."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "priority": self.priority,
            "due_date": self.due_date.isoformat(),
            "status": self.status,
        }

    @classmethod
    def from_dict(cls, raw: object) -> Task:
        """Construye y valida una tarea a partir de un objeto JSON deserializado."""
        if not isinstance(raw, dict):
            raise TaskValidationError(
                f"Registro de tarea inválido: se esperaba un objeto JSON, se recibió {type(raw).__name__}."
            )
        expected = set(TASK_FIELDS)
        actual = set(raw.keys())
        missing = sorted(expected - actual)
        if missing:
            raise TaskValidationError(
                f"Registro de tarea inválido: faltan los campos {', '.join(missing)}."
            )
        extra = sorted(actual - expected)
        if extra:
            raise TaskValidationError(
                f"Registro de tarea inválido: campos no permitidos {', '.join(extra)}."
            )
        return cls(
            id=raw["id"],
            title=raw["title"],
            description=raw["description"],
            priority=raw["priority"],
            due_date=raw["due_date"],
            status=raw["status"],
        )
