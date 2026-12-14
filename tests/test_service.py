"""Pruebas unitarias para TaskService usando un repositorio en memoria."""

from datetime import date
from pathlib import Path
import unittest

from todo.service import TaskNotFoundError, TaskService
from todo.task import Task, TaskValidationError


class InMemoryStorage:
    """Repositorio en memoria para aislar las pruebas del servicio."""

    def __init__(self, initial: list[Task] | None = None) -> None:
        self.tasks: list[Task] = list(initial or [])
        self.save_calls = 0

    def load(self) -> list[Task]:
        return list(self.tasks)

    def save(self, tasks: list[Task]) -> None:  # type: ignore[override]
        self.tasks = list(tasks)
        self.save_calls += 1

    def read_export(self, path: Path) -> list[Task]:
        return []

    def write_export(self, path: Path, tasks: list[Task]) -> None:  # type: ignore[override]
        pass


class TestTaskService(unittest.TestCase):
    """Comprueba add_task, edit_task y complete_task en TaskService."""

    def test_add_task_persists_pending_task(self) -> None:
        repo = InMemoryStorage()
        service = TaskService(repo)
        created = service.add_task(
            title="  Entregar HPI  ",
            priority="high",
            due_date="2026-12-20",
        )
        self.assertEqual(created.title, "Entregar HPI")
        self.assertEqual(created.description, "")
        self.assertEqual(created.status, "pending")
        self.assertEqual(repo.tasks, [created])
        self.assertEqual(repo.save_calls, 1)

    def test_edit_single_field_preserves_other_fields_and_completed_status(self) -> None:
        repo = InMemoryStorage()
        service = TaskService(repo)
        created = service.add_task(
            title="Inicial",
            description="Detalle",
            priority="low",
            due_date="2026-12-20",
        )
        service.complete_task(created.id)

        edited = service.edit_task(created.id, priority="medium")
        self.assertEqual(edited.id, created.id)
        self.assertEqual(edited.title, "Inicial")
        self.assertEqual(edited.description, "Detalle")
        self.assertEqual(edited.priority, "medium")
        self.assertEqual(edited.due_date, date(2026, 12, 20))
        self.assertEqual(edited.status, "completed")

        cleared = service.edit_task(created.id, description="")
        self.assertEqual(cleared.description, "")
        self.assertEqual(cleared.status, "completed")

    def test_edit_without_options_raises_and_does_not_save(self) -> None:
        repo = InMemoryStorage()
        service = TaskService(repo)
        created = service.add_task(
            title="Tarea",
            priority="low",
            due_date="2026-12-20",
        )
        saves_before = repo.save_calls
        with self.assertRaises(TaskValidationError):
            service.edit_task(created.id)
        self.assertEqual(repo.save_calls, saves_before)

    def test_complete_is_idempotent_and_missing_id_raises(self) -> None:
        repo = InMemoryStorage()
        service = TaskService(repo)
        created = service.add_task(
            title="Tarea",
            priority="medium",
            due_date="2026-12-20",
        )
        first = service.complete_task(created.id)
        self.assertEqual(first.status, "completed")
        saves_after_first = repo.save_calls

        second = service.complete_task(created.id)
        self.assertEqual(second.status, "completed")
        self.assertEqual(repo.save_calls, saves_after_first)

        missing_id = "00000000-0000-0000-0000-000000000001"
        with self.assertRaises(TaskNotFoundError) as ctx:
            service.complete_task(missing_id)
        self.assertIn(missing_id, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
