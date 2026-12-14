"""Lógica de negocio de la aplicación To-do list."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from todo.storage import TaskRepository
from todo.task import (
    Task,
    TaskValidationError,
    TodoError,
    validate_description,
    validate_due_date,
    validate_id,
    validate_priority,
    validate_status,
    validate_title,
)

SORT_FIELDS: tuple[str, ...] = ("status", "priority", "due-date")
_STATUS_ORDER: dict[str, int] = {"pending": 0, "completed": 1}
_PRIORITY_ORDER: dict[str, int] = {"high": 0, "medium": 1, "low": 2}


class TaskNotFoundError(TodoError):
    """Se produce cuando no existe una tarea con el ID indicado."""


class TaskDuplicateError(TodoError):
    """Se produce al intentar importar una tarea cuyo ID ya existe en el almacén."""


class TaskService:
    """Coordina las operaciones sobre tareas delegando la persistencia al repositorio."""

    def __init__(self, storage: TaskRepository) -> None:
        self._storage = storage

    def add_task(
        self,
        *,
        title: str,
        priority: str,
        due_date: str,
        description: str = "",
    ) -> Task:
        """Crea y persiste una tarea nueva en estado 'pending'."""
        task = Task.create(
            title=title,
            description=description,
            priority=priority,
            due_date=due_date,
        )
        tasks = self._storage.load()
        tasks.append(task)
        self._storage.save(tasks)
        return task

    def _find_task_index(self, tasks: list[Task], task_id: str) -> int:
        """Devuelve el índice de la tarea o lanza TaskNotFoundError."""
        for index, existing in enumerate(tasks):
            if existing.id == task_id:
                return index
        raise TaskNotFoundError(
            f"No existe ninguna tarea con el ID '{task_id}'."
        )

    def edit_task(
        self,
        task_id: str,
        *,
        title: str | None = None,
        description: str | None = None,
        priority: str | None = None,
        due_date: str | None = None,
    ) -> Task:
        """Modifica uno o más campos editables de una tarea existente."""
        normalized_id = validate_id(task_id)
        if (
            title is None
            and description is None
            and priority is None
            and due_date is None
        ):
            raise TaskValidationError(
                "El comando 'edit' requiere al menos una opción de modificación "
                "(--title, --description, --priority o --due-date)."
            )

        validated_title = validate_title(title) if title is not None else None
        validated_description = (
            validate_description(description) if description is not None else None
        )
        validated_priority = (
            validate_priority(priority) if priority is not None else None
        )
        validated_due_date = (
            validate_due_date(due_date) if due_date is not None else None
        )

        tasks = self._storage.load()
        index = self._find_task_index(tasks, normalized_id)
        existing = tasks[index]
        updated = Task(
            id=existing.id,
            title=(
                validated_title
                if validated_title is not None
                else existing.title
            ),
            description=(
                validated_description
                if validated_description is not None
                else existing.description
            ),
            priority=(
                validated_priority
                if validated_priority is not None
                else existing.priority
            ),
            due_date=(
                validated_due_date
                if validated_due_date is not None
                else existing.due_date
            ),
            status=existing.status,
        )
        tasks[index] = updated
        self._storage.save(tasks)
        return updated

    def complete_task(self, task_id: str) -> Task:
        """Marca una tarea como 'completed' de forma idempotente."""
        normalized_id = validate_id(task_id)
        tasks = self._storage.load()
        index = self._find_task_index(tasks, normalized_id)
        existing = tasks[index]
        if existing.status == "completed":
            return existing
        completed = Task(
            id=existing.id,
            title=existing.title,
            description=existing.description,
            priority=existing.priority,
            due_date=existing.due_date,
            status="completed",
        )
        tasks[index] = completed
        self._storage.save(tasks)
        return completed

    def list_tasks(
        self,
        *,
        status: str | None = None,
        priority: str | None = None,
        due_date: str | date | None = None,
        search: str | None = None,
        sort_by: str = "due-date",
    ) -> list[Task]:
        """Devuelve las tareas filtradas y ordenadas según el criterio indicado."""
        validated_status = validate_status(status) if status is not None else None
        validated_priority = (
            validate_priority(priority) if priority is not None else None
        )
        validated_due_date = (
            validate_due_date(due_date) if due_date is not None else None
        )
        validated_search: str | None = None
        if search is not None:
            if not isinstance(search, str) or not search.strip():
                raise TaskValidationError(
                    "Filtro '--search' inválido: debe contener al menos un carácter "
                    "distinto de espacio."
                )
            validated_search = search.strip().casefold()
        if sort_by not in SORT_FIELDS:
            raise TaskValidationError(
                f"Criterio de ordenación '--sort' inválido: {sort_by!r}. "
                f"Valores permitidos: {', '.join(SORT_FIELDS)}."
            )

        tasks = self._storage.load()
        filtered = [
            task
            for task in tasks
            if (validated_status is None or task.status == validated_status)
            and (validated_priority is None or task.priority == validated_priority)
            and (validated_due_date is None or task.due_date == validated_due_date)
            and (
                validated_search is None
                or validated_search in task.title.casefold()
                or validated_search in task.description.casefold()
            )
        ]

        return sorted(
            filtered,
            key=lambda task: _task_sort_key(task, sort_by),
        )

    def export_tasks(self, path: str | Path) -> list[Task]:
        """Exporta todas las tareas del almacén a un archivo JSON nuevo."""
        tasks = self._storage.load()
        self._storage.write_export(Path(path), tasks)
        return tasks

    def import_tasks(self, path: str | Path) -> list[Task]:
        """Valida e importa tareas nuevas desde un archivo JSON al almacén."""
        imported = self._storage.read_export(Path(path))
        existing = self._storage.load()
        existing_ids = {task.id for task in existing}
        for task in imported:
            if task.id in existing_ids:
                raise TaskDuplicateError(
                    f"La tarea con ID '{task.id}' ya existe en el almacén; "
                    "no se importó ninguna tarea."
                )
        self._storage.save([*existing, *imported])
        return imported


def _task_sort_key(task: Task, sort_by: str) -> tuple[object, str]:
    """Construye la clave de ordenación con desempate ascendente por ID."""
    if sort_by == "status":
        return (_STATUS_ORDER[task.status], task.id)
    if sort_by == "priority":
        return (_PRIORITY_ORDER[task.priority], task.id)
    return (task.due_date, task.id)
