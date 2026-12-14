"""Contrato de almacenamiento e implementación JSON atómica para tareas."""

from __future__ import annotations

from collections.abc import Sequence
import json
import os
from pathlib import Path
import tempfile
from typing import Protocol

from todo.task import Task, TaskValidationError, TodoError


class StorageError(TodoError):
    """Error al leer, validar o escribir un archivo de tareas."""


class TaskRepository(Protocol):
    """Contrato abstracto del repositorio de tareas."""

    def load(self) -> list[Task]:
        """Carga las tareas del almacén local."""

    def save(self, tasks: Sequence[Task]) -> None:
        """Guarda las tareas en el almacén local."""

    def read_export(self, path: Path) -> list[Task]:
        """Lee y valida tareas desde un archivo JSON externo."""

    def write_export(self, path: Path, tasks: Sequence[Task]) -> None:
        """Escribe tareas en un archivo JSON nuevo sin sobrescribir destinos."""


def parse_tasks_file(path: Path) -> list[Task]:
    """Lee y valida un documento JSON UTF-8 con clave 'tasks' y sin IDs repetidos."""
    try:
        raw_text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise StorageError(
            f"El archivo '{path}' no tiene codificación UTF-8 válida."
        ) from exc
    except OSError as exc:
        raise StorageError(
            f"No se pudo leer el archivo '{path}': {exc}."
        ) from exc

    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise StorageError(
            f"Archivo JSON dañado '{path}': {exc.msg} (línea {exc.lineno})."
        ) from exc

    if not isinstance(payload, dict) or "tasks" not in payload:
        raise StorageError(
            f"Estructura inválida en '{path}': se esperaba un objeto JSON con la clave 'tasks'."
        )
    raw_tasks = payload["tasks"]
    if not isinstance(raw_tasks, list):
        raise StorageError(
            f"Estructura inválida en '{path}': la clave 'tasks' debe contener una lista."
        )

    tasks: list[Task] = []
    seen_ids: set[str] = set()
    for index, item in enumerate(raw_tasks):
        try:
            task = Task.from_dict(item)
        except TaskValidationError as exc:
            raise StorageError(
                f"Registro inválido en '{path}' (posición {index}): {exc}"
            ) from exc
        if task.id in seen_ids:
            raise StorageError(
                f"ID duplicado '{task.id}' en el archivo '{path}'."
            )
        seen_ids.add(task.id)
        tasks.append(task)
    return tasks


def write_tasks_file(
    path: Path,
    tasks: Sequence[Task],
    *,
    create_parents: bool,
    allow_overwrite: bool,
) -> None:
    """Serializa y escribe tareas mediante archivo temporal en el mismo directorio."""
    encoded = (
        json.dumps(
            {"tasks": [task.to_dict() for task in tasks]},
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )

    if not allow_overwrite and (path.exists() or path.is_symlink()):
        raise StorageError(
            f"El archivo de destino '{path}' ya existe; no se sobrescribe."
        )

    if create_parents:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageError(
                f"No se pudo crear el directorio para '{path}': {exc}."
            ) from exc
    elif not path.parent.exists():
        raise StorageError(
            f"El directorio de destino '{path.parent}' no existe para '{path}'."
        )

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp_file:
            tmp_path = Path(tmp_file.name)
            tmp_file.write(encoded)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())

        if not allow_overwrite and (path.exists() or path.is_symlink()):
            raise StorageError(
                f"El archivo de destino '{path}' ya existe; no se sobrescribe."
            )
        os.replace(tmp_path, path)
    except StorageError:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise
    except OSError as exc:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise StorageError(
            f"No se pudo escribir el archivo '{path}': {exc}."
        ) from exc


class JsonTaskStorage:
    """Implementación en JSON local del repositorio de tareas."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> list[Task]:
        """Carga las tareas; si el almacén no existe, devuelve lista vacía sin crearlo."""
        if not self.path.exists() and not self.path.is_symlink():
            return []
        return parse_tasks_file(self.path)

    def save(self, tasks: Sequence[Task]) -> None:
        """Guarda las tareas de forma atómica creando directorios padre si faltan."""
        write_tasks_file(
            self.path,
            tasks,
            create_parents=True,
            allow_overwrite=True,
        )

    def read_export(self, path: Path) -> list[Task]:
        """Lee y valida un archivo JSON de exportación existente."""
        target = Path(path)
        if not target.exists() and not target.is_symlink():
            raise StorageError(f"El archivo '{target}' no existe.")
        return parse_tasks_file(target)

    def write_export(self, path: Path, tasks: Sequence[Task]) -> None:
        """Escribe una copia JSON en un archivo nuevo protegiendo destinos existentes."""
        write_tasks_file(
            Path(path),
            tasks,
            create_parents=False,
            allow_overwrite=False,
        )
