"""Pruebas unitarias para el almacenamiento JSON atómico."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from todo.storage import JsonTaskStorage, StorageError
from todo.task import Task


class TestJsonTaskStorage(unittest.TestCase):
    """Comprueba carga, guardado atómico, errores de formato y protección de destinos."""

    def test_load_missing_store_returns_empty_without_creating_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store_path = Path(tmp) / "nuevo" / "tasks.json"
            storage = JsonTaskStorage(store_path)
            self.assertEqual(storage.load(), [])
            self.assertFalse(store_path.exists())
            self.assertFalse(store_path.parent.exists())

    def test_save_creates_parent_dirs_and_leaves_no_temp_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store_path = Path(tmp) / "datos" / "tareas.json"
            storage = JsonTaskStorage(store_path)
            task = Task.create(
                title="Estudiar HPI",
                description="Con tildes áéíóú y ñ",
                priority="high",
                due_date="2026-12-20",
            )
            storage.save([task])

            self.assertTrue(store_path.exists())
            loaded = storage.load()
            self.assertEqual(loaded, [task])
            files_in_dir = [p.name for p in store_path.parent.iterdir()]
            self.assertEqual(files_in_dir, ["tareas.json"])

    def test_atomic_save_failure_preserves_original_and_cleans_tmp(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store_path = Path(tmp) / "tasks.json"
            storage = JsonTaskStorage(store_path)
            original = Task.create(
                title="Original",
                priority="low",
                due_date="2026-12-20",
            )
            storage.save([original])
            before_bytes = store_path.read_bytes()

            replacement = Task.create(
                title="Nuevo",
                priority="high",
                due_date="2026-12-21",
            )
            with patch("todo.storage.os.replace", side_effect=OSError("fallo simulado")):
                with self.assertRaises(StorageError) as ctx:
                    storage.save([replacement])

            self.assertIn(str(store_path), str(ctx.exception))
            self.assertEqual(store_path.read_bytes(), before_bytes)
            files_in_dir = [p.name for p in store_path.parent.iterdir()]
            self.assertEqual(files_in_dir, ["tasks.json"])

    def test_corrupted_files_raise_storage_error_and_stay_intact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t1 = Task.create(title="A", priority="low", due_date="2026-12-20")
            cases: list[tuple[str, bytes]] = [
                ("invalid_json.json", b"{no es json"),
                ("bad_utf8.json", b"\xff\xfe\xfd"),
                ("missing_tasks.json", b'{"items": []}'),
                ("tasks_not_list.json", b'{"tasks": {}}'),
                (
                    "bad_record.json",
                    json.dumps({"tasks": [{"id": t1.id}]}).encode("utf-8"),
                ),
                (
                    "dup_id.json",
                    json.dumps(
                        {"tasks": [t1.to_dict(), t1.to_dict()]}
                    ).encode("utf-8"),
                ),
            ]
            for filename, raw_bytes in cases:
                with self.subTest(filename=filename):
                    path = Path(tmp) / filename
                    path.write_bytes(raw_bytes)
                    storage = JsonTaskStorage(path)
                    with self.assertRaises(StorageError) as ctx:
                        storage.load()
                    self.assertIn(str(path), str(ctx.exception))
                    self.assertEqual(path.read_bytes(), raw_bytes)

    def test_write_export_protects_existing_destination(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store_path = Path(tmp) / "tasks.json"
            dest_path = Path(tmp) / "copia.json"
            dest_path.write_bytes(b"contenido previo")
            storage = JsonTaskStorage(store_path)

            with self.assertRaises(StorageError) as ctx:
                storage.write_export(dest_path, [])

            self.assertIn(str(dest_path), str(ctx.exception))
            self.assertEqual(dest_path.read_bytes(), b"contenido previo")


if __name__ == "__main__":
    unittest.main()
