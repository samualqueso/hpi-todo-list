"""Pruebas unitarias para el modelo Task y sus reglas de validación."""

from datetime import date
import unittest
import uuid

from todo.task import Task, TaskValidationError


class TestTaskModel(unittest.TestCase):
    """Comprueba creación, normalización y validación de campos de Task."""

    def test_create_defaults_and_strips_title(self) -> None:
        task = Task.create(
            title="  Entregar HPI  ",
            priority="high",
            due_date="2026-12-20",
        )
        self.assertEqual(task.title, "Entregar HPI")
        self.assertEqual(task.description, "")
        self.assertEqual(task.priority, "high")
        self.assertEqual(task.due_date, date(2026, 12, 20))
        self.assertEqual(task.status, "pending")
        parsed_uuid = uuid.UUID(task.id)
        self.assertEqual(parsed_uuid.version, 4)
        self.assertEqual(str(parsed_uuid), task.id)

    def test_accepts_valid_past_due_date(self) -> None:
        task = Task.create(
            title="Repasar apuntes",
            description="Tema 1",
            priority="low",
            due_date="2020-01-05",
        )
        self.assertEqual(task.due_date, date(2020, 1, 5))
        self.assertEqual(task.description, "Tema 1")

    def test_rejects_blank_or_whitespace_title(self) -> None:
        for bad_title in ("", "   ", "\t\n"):
            with self.subTest(bad_title=bad_title):
                with self.assertRaises(TaskValidationError) as ctx:
                    Task.create(
                        title=bad_title,
                        priority="medium",
                        due_date="2026-12-20",
                    )
                self.assertIn("title", str(ctx.exception))

    def test_rejects_invalid_dates_and_non_strict_formats(self) -> None:
        for bad_date in ("2026-02-30", "20261220", "2026-2-5", "2026-W51-7", ""):
            with self.subTest(bad_date=bad_date):
                with self.assertRaises(TaskValidationError) as ctx:
                    Task.create(
                        title="Leer",
                        priority="low",
                        due_date=bad_date,
                    )
                self.assertIn("due_date", str(ctx.exception))

    def test_rejects_invalid_or_uppercase_priority(self) -> None:
        for bad_priority in ("urgent", "HIGH", "Medium", ""):
            with self.subTest(bad_priority=bad_priority):
                with self.assertRaises(TaskValidationError) as ctx:
                    Task.create(
                        title="Leer",
                        priority=bad_priority,
                        due_date="2026-12-20",
                    )
                self.assertIn("priority", str(ctx.exception))

    def test_rejects_invalid_id_description_and_status(self) -> None:
        valid_id = str(uuid.uuid4())
        with self.assertRaises(TaskValidationError) as ctx_id:
            Task(
                id=valid_id.upper(),
                title="Tarea",
                description="",
                priority="low",
                due_date="2026-12-20",
            )
        self.assertIn("id", str(ctx_id.exception))

        with self.assertRaises(TaskValidationError) as ctx_desc:
            Task(
                id=valid_id,
                title="Tarea",
                description=None,  # type: ignore[arg-type]
                priority="low",
                due_date="2026-12-20",
            )
        self.assertIn("description", str(ctx_desc.exception))

        with self.assertRaises(TaskValidationError) as ctx_status:
            Task(
                id=valid_id,
                title="Tarea",
                description="",
                priority="low",
                due_date="2026-12-20",
                status="PENDING",
            )
        self.assertIn("status", str(ctx_status.exception))

    def test_roundtrip_dict_and_strict_keys(self) -> None:
        task = Task.create(
            title="Práctica",
            description="Con ñ y tildes",
            priority="medium",
            due_date="2026-12-20",
        )
        data = task.to_dict()
        restored = Task.from_dict(data)
        self.assertEqual(restored, task)

        missing = dict(data)
        del missing["description"]
        with self.assertRaises(TaskValidationError) as ctx_missing:
            Task.from_dict(missing)
        self.assertIn("description", str(ctx_missing.exception))

        extra = dict(data)
        extra["unexpected"] = "x"
        with self.assertRaises(TaskValidationError) as ctx_extra:
            Task.from_dict(extra)
        self.assertIn("unexpected", str(ctx_extra.exception))


if __name__ == "__main__":
    unittest.main()
