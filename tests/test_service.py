"""Pruebas unitarias para TaskService usando un repositorio en memoria."""

from datetime import date
from pathlib import Path
import unittest

from todo.service import TaskDuplicateError, TaskNotFoundError, TaskService
from todo.storage import StorageError
from todo.task import Task, TaskValidationError


class InMemoryStorage:
    """Repositorio en memoria para aislar las pruebas del servicio."""

    def __init__(self, initial: list[Task] | None = None) -> None:
        self.tasks: list[Task] = list(initial or [])
        self.save_calls = 0
        self.exports: dict[Path, list[Task]] = {}

    def load(self) -> list[Task]:
        return list(self.tasks)

    def save(self, tasks: list[Task]) -> None:  # type: ignore[override]
        self.tasks = list(tasks)
        self.save_calls += 1

    def read_export(self, path: Path) -> list[Task]:
        if path not in self.exports:
            raise StorageError(f"El archivo '{path}' no existe.")
        return list(self.exports[path])

    def write_export(self, path: Path, tasks: list[Task]) -> None:  # type: ignore[override]
        if path in self.exports:
            raise StorageError(f"El archivo de destino '{path}' ya existe.")
        self.exports[path] = list(tasks)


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

    def test_list_tasks_filters_and_sorts_with_id_tiebreaker(self) -> None:
        id_a = "00000000-0000-4000-8000-00000000000a"
        id_b = "00000000-0000-4000-8000-00000000000b"
        id_c = "00000000-0000-4000-8000-00000000000c"
        id_d = "00000000-0000-4000-8000-00000000000d"
        tasks = [
            Task(
                id=id_d,
                title="Completada",
                description="",
                priority="high",
                due_date=date(2026, 12, 10),
                status="completed",
            ),
            Task(
                id=id_c,
                title="Media empate",
                description="Segunda en id",
                priority="medium",
                due_date=date(2026, 12, 20),
                status="pending",
            ),
            Task(
                id=id_b,
                title="Media primera",
                description="Primera en id",
                priority="medium",
                due_date=date(2026, 12, 20),
                status="pending",
            ),
            Task(
                id=id_a,
                title="Alta tardía",
                description="",
                priority="high",
                due_date=date(2026, 12, 25),
                status="pending",
            ),
        ]
        service = TaskService(InMemoryStorage(tasks))

        self.assertEqual(
            [t.id for t in service.list_tasks()],
            [id_d, id_b, id_c, id_a],
        )
        self.assertEqual(
            [t.id for t in service.list_tasks(sort_by="priority")],
            [id_a, id_d, id_b, id_c],
        )
        self.assertEqual(
            [t.id for t in service.list_tasks(sort_by="status")],
            [id_a, id_b, id_c, id_d],
        )
        self.assertEqual(
            [t.id for t in service.list_tasks(status="pending", sort_by="priority")],
            [id_a, id_b, id_c],
        )
        self.assertEqual(
            [
                t.id
                for t in service.list_tasks(
                    status="pending",
                    priority="medium",
                    due_date="2026-12-20",
                )
            ],
            [id_b, id_c],
        )

    def test_list_tasks_rejects_invalid_filter_or_sort(self) -> None:
        service = TaskService(InMemoryStorage())
        with self.assertRaises(TaskValidationError):
            service.list_tasks(status="done")
        with self.assertRaises(TaskValidationError):
            service.list_tasks(priority="urgent")
        with self.assertRaises(TaskValidationError):
            service.list_tasks(due_date="2026-02-30")
        with self.assertRaises(TaskValidationError):
            service.list_tasks(search="   ")
        with self.assertRaises(TaskValidationError):
            service.list_tasks(sort_by="title")

    def test_export_and_import_preserve_existing_and_reject_duplicate_ids(self) -> None:
        existing = Task.create(
            title="Existente",
            priority="low",
            due_date="2026-12-15",
        )
        imported_new = Task(
            id="00000000-0000-4000-8000-000000000010",
            title="Importada",
            description="Con ñ y tilde á",
            priority="high",
            due_date=date(2026, 12, 20),
            status="completed",
        )
        repo = InMemoryStorage([existing])
        service = TaskService(repo)

        export_path = Path("copia.json")
        exported = service.export_tasks(export_path)
        self.assertEqual(exported, [existing])
        self.assertEqual(repo.exports[export_path], [existing])

        other_path = Path("nuevas.json")
        repo.exports[other_path] = [imported_new]
        imported = service.import_tasks(other_path)
        self.assertEqual(imported, [imported_new])
        self.assertEqual(repo.tasks, [existing, imported_new])

        saves_before = repo.save_calls
        dup_path = Path("duplicada.json")
        another_new = Task(
            id="00000000-0000-4000-8000-000000000011",
            title="Otra nueva",
            description="",
            priority="medium",
            due_date=date(2026, 12, 22),
            status="pending",
        )
        repo.exports[dup_path] = [another_new, existing]
        with self.assertRaises(TaskDuplicateError) as ctx:
            service.import_tasks(dup_path)
        self.assertIn(existing.id, str(ctx.exception))
        self.assertEqual(repo.save_calls, saves_before)
        self.assertEqual(repo.tasks, [existing, imported_new])

    def test_list_tasks_search_matches_title_and_description_case_insensitive(
        self,
    ) -> None:
        t1 = Task(
            id="00000000-0000-4000-8000-000000000021",
            title="Entregar HPI",
            description="Memoria final",
            priority="high",
            due_date=date(2026, 12, 20),
            status="pending",
        )
        t2 = Task(
            id="00000000-0000-4000-8000-000000000022",
            title="Preparar slides",
            description="Demo de HPI en 7 minutos",
            priority="medium",
            due_date=date(2026, 12, 21),
            status="completed",
        )
        t3 = Task(
            id="00000000-0000-4000-8000-000000000023",
            title="Otra asignatura",
            description="Sin relación",
            priority="low",
            due_date=date(2026, 12, 19),
            status="pending",
        )
        service = TaskService(InMemoryStorage([t1, t2, t3]))

        self.assertEqual(
            [t.id for t in service.list_tasks(search="hpi")],
            [t1.id, t2.id],
        )
        self.assertEqual(
            [t.id for t in service.list_tasks(search="  DEMO ", status="completed")],
            [t2.id],
        )


if __name__ == "__main__":
    unittest.main()
