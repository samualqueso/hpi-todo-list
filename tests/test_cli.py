"""Pruebas de extremo a extremo de la interfaz de línea de comandos."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import uuid

PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)


def run_cli(*args: str, cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    """Ejecuta `python -m todo` con los argumentos dados y captura salidas."""
    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{PROJECT_ROOT}{os.pathsep}{existing_pythonpath}"
        if existing_pythonpath
        else PROJECT_ROOT
    )
    return subprocess.run(
        [sys.executable, "-m", "todo", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=cwd,
        env=env,
    )


class TestCliPaso1(unittest.TestCase):
    """Comprueba ayuda, códigos de salida y mensajes en stderr ante entradas inválidas."""

    def test_help_exits_zero_and_prints_commands(self) -> None:
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        for cmd in ("add", "edit", "complete", "list", "export", "import"):
            self.assertIn(cmd, result.stdout)

    def test_add_rejects_blank_title_without_creating_store(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli(
                "add",
                "--title",
                "   ",
                "--priority",
                "high",
                "--due-date",
                "2026-12-20",
                cwd=tmp,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn("title", result.stderr)
            self.assertFalse((Path(tmp) / "tasks.json").exists())

    def test_add_rejects_impossible_and_non_hyphenated_dates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for bad_date in ("2026-02-30", "20261220"):
                with self.subTest(bad_date=bad_date):
                    result = run_cli(
                        "add",
                        "--title",
                        "Entregar HPI",
                        "--priority",
                        "high",
                        "--due-date",
                        bad_date,
                        cwd=tmp,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("due_date", result.stderr)
            self.assertFalse((Path(tmp) / "tasks.json").exists())

    def test_add_rejects_invalid_priority_with_stderr(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = run_cli(
                "add",
                "--title",
                "Entregar HPI",
                "--priority",
                "urgent",
                "--due-date",
                "2026-12-20",
                cwd=tmp,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertIn("--priority", result.stderr)

    def test_unknown_subcommand_fails_on_stderr(self) -> None:
        result = run_cli("delete", "123")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertNotEqual(result.stderr.strip(), "")

    def test_edit_without_options_and_invalid_id_fail_on_stderr(self) -> None:
        bad_id = run_cli("edit", "no-es-uuid", "--priority", "low")
        self.assertNotEqual(bad_id.returncode, 0)
        self.assertEqual(bad_id.stdout, "")
        self.assertIn("id", bad_id.stderr)

        no_opts = run_cli("edit", "00000000-0000-0000-0000-000000000001")
        self.assertNotEqual(no_opts.returncode, 0)
        self.assertEqual(no_opts.stdout, "")
        self.assertIn("edit", no_opts.stderr)


class TestCliPaso2(unittest.TestCase):
    """Comprueba persistencia y flujo CLI de add, edit y complete."""

    def _read_store(self, path: Path) -> list[dict[str, str]]:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data["tasks"]

    def test_add_edit_and_complete_across_invocations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "tasks.json"

            res_add_1 = run_cli(
                "add",
                "--title",
                "  Entregar HPI  ",
                "--priority",
                "high",
                "--due-date",
                "2026-12-20",
                cwd=tmp,
            )
            self.assertEqual(res_add_1.returncode, 0)
            self.assertEqual(res_add_1.stderr, "")
            task_id_1 = res_add_1.stdout.strip()
            self.assertEqual(str(uuid.UUID(task_id_1)), task_id_1)

            res_add_2 = run_cli(
                "add",
                "--title",
                "Repasar",
                "--description",
                "Tema anterior",
                "--priority",
                "low",
                "--due-date",
                "2020-01-15",
                cwd=tmp,
            )
            self.assertEqual(res_add_2.returncode, 0)
            task_id_2 = res_add_2.stdout.strip()

            tasks = self._read_store(store)
            self.assertEqual(len(tasks), 2)
            self.assertEqual(tasks[0]["title"], "Entregar HPI")
            self.assertEqual(tasks[0]["description"], "")
            self.assertEqual(tasks[0]["status"], "pending")
            self.assertEqual(tasks[1]["description"], "Tema anterior")
            self.assertEqual(tasks[1]["due_date"], "2020-01-15")

            res_edit = run_cli("edit", task_id_1, "--priority", "medium", cwd=tmp)
            self.assertEqual(res_edit.returncode, 0)
            self.assertEqual(res_edit.stderr, "")
            tasks = self._read_store(store)
            self.assertEqual(tasks[0]["priority"], "medium")
            self.assertEqual(tasks[0]["title"], "Entregar HPI")
            self.assertEqual(tasks[0]["description"], "")
            self.assertEqual(tasks[0]["due_date"], "2026-12-20")
            self.assertEqual(tasks[0]["status"], "pending")

            res_complete = run_cli("complete", task_id_1, cwd=tmp)
            self.assertEqual(res_complete.returncode, 0)
            self.assertEqual(res_complete.stderr, "")
            tasks = self._read_store(store)
            self.assertEqual(tasks[0]["status"], "completed")

            res_complete_again = run_cli("complete", task_id_1, cwd=tmp)
            self.assertEqual(res_complete_again.returncode, 0)
            self.assertEqual(self._read_store(store)[0]["status"], "completed")

            res_edit_completed = run_cli(
                "edit", task_id_2, "--description", "", cwd=tmp
            )
            self.assertEqual(res_edit_completed.returncode, 0)
            res_complete_2 = run_cli("complete", task_id_2, cwd=tmp)
            self.assertEqual(res_complete_2.returncode, 0)
            res_edit_after_complete = run_cli(
                "edit", task_id_2, "--title", "Repasado", cwd=tmp
            )
            self.assertEqual(res_edit_after_complete.returncode, 0)
            t2 = self._read_store(store)[1]
            self.assertEqual(t2["title"], "Repasado")
            self.assertEqual(t2["description"], "")
            self.assertEqual(t2["status"], "completed")

    def test_custom_data_file_creates_parent_directories(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            custom_rel = Path("datos") / "tareas.json"
            res = run_cli(
                "--data-file",
                str(custom_rel),
                "add",
                "--title",
                "Con ruta",
                "--priority",
                "low",
                "--due-date",
                "2026-12-20",
                cwd=tmp,
            )
            self.assertEqual(res.returncode, 0)
            self.assertTrue((Path(tmp) / custom_rel).exists())
            self.assertFalse((Path(tmp) / "tasks.json").exists())

    def test_errors_keep_existing_store_intact_and_no_temp_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "tasks.json"
            res_add = run_cli(
                "add",
                "--title",
                "Intacta",
                "--priority",
                "low",
                "--due-date",
                "2026-12-20",
                cwd=tmp,
            )
            self.assertEqual(res_add.returncode, 0)
            task_id = res_add.stdout.strip()
            before_bytes = store.read_bytes()

            missing_uuid = "00000000-0000-0000-0000-000000000001"
            failed_cases = [
                (("complete", missing_uuid), missing_uuid),
                (("edit", missing_uuid, "--title", "X"), missing_uuid),
                (("complete", "id-invalido"), "id"),
                (("edit", task_id, "--due-date", "2026-02-30"), "due_date"),
                (
                    (
                        "add",
                        "--title",
                        "   ",
                        "--priority",
                        "low",
                        "--due-date",
                        "2026-12-20",
                    ),
                    "title",
                ),
            ]
            for args, expected_stderr in failed_cases:
                with self.subTest(args=args):
                    res = run_cli(*args, cwd=tmp)
                    self.assertNotEqual(res.returncode, 0)
                    self.assertEqual(res.stdout, "")
                    self.assertIn(expected_stderr, res.stderr)
                    self.assertEqual(store.read_bytes(), before_bytes)

            self.assertEqual([p.name for p in Path(tmp).iterdir()], ["tasks.json"])

    def test_corrupted_store_reports_file_and_stays_intact(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "tasks.json"
            for raw in (b"{roto", b"\xff\xfe", b'{"otro": []}'):
                with self.subTest(raw=raw):
                    store.write_bytes(raw)
                    res = run_cli(
                        "complete",
                        "00000000-0000-0000-0000-000000000001",
                        cwd=tmp,
                    )
                    self.assertNotEqual(res.returncode, 0)
                    self.assertEqual(res.stdout, "")
                    self.assertIn("tasks.json", res.stderr)
                    self.assertEqual(store.read_bytes(), raw)


class TestCliPaso3(unittest.TestCase):
    """Comprueba list, filtros combinables, ordenación y manejo de errores."""

    def _write_store(self, path: Path, tasks: list[dict[str, str]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps({"tasks": tasks}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def test_list_without_store_exits_zero_and_does_not_create_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            custom = Path("datos") / "inexistente.json"
            res = run_cli("--data-file", str(custom), "list", cwd=tmp)
            self.assertEqual(res.returncode, 0)
            self.assertEqual(res.stderr, "")
            self.assertIn("no hay tareas", res.stdout.lower())
            self.assertFalse((Path(tmp) / "datos").exists())
            self.assertFalse((Path(tmp) / "tasks.json").exists())

    def test_list_displays_all_six_fields_and_supports_sorts_and_tiebreaker(self) -> None:
        id_1 = "00000000-0000-4000-8000-000000000001"
        id_2 = "00000000-0000-4000-8000-000000000002"
        id_3 = "00000000-0000-4000-8000-000000000003"
        id_4 = "00000000-0000-4000-8000-000000000004"
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "tasks.json"
            self._write_store(
                store,
                [
                    {
                        "id": id_4,
                        "title": "Media B",
                        "description": "",
                        "priority": "medium",
                        "due_date": "2026-12-20",
                        "status": "pending",
                    },
                    {
                        "id": id_2,
                        "title": "Media A",
                        "description": "Con detalle",
                        "priority": "medium",
                        "due_date": "2026-12-20",
                        "status": "pending",
                    },
                    {
                        "id": id_3,
                        "title": "Completada urgente",
                        "description": "Ya hecha",
                        "priority": "high",
                        "due_date": "2026-12-10",
                        "status": "completed",
                    },
                    {
                        "id": id_1,
                        "title": "Baja futura",
                        "description": "",
                        "priority": "low",
                        "due_date": "2026-12-30",
                        "status": "pending",
                    },
                ],
            )

            default_res = run_cli("list", cwd=tmp)
            self.assertEqual(default_res.returncode, 0)
            self.assertEqual(default_res.stderr, "")
            blocks = [b for b in default_res.stdout.strip().split("\n\n") if b.strip()]
            self.assertEqual(len(blocks), 4)
            # Verifica orden por defecto (due-date) y desempate por id ascendente
            self.assertIn(id_3, blocks[0])
            self.assertIn(id_2, blocks[1])
            self.assertIn(id_4, blocks[2])
            self.assertIn(id_1, blocks[3])
            # Verifica los 6 campos incluida descripción vacía
            for field in ("id:", "title:", "description:", "priority:", "due_date:", "status:"):
                self.assertIn(field, blocks[3])

            sort_priority = run_cli("list", "--sort", "priority", cwd=tmp)
            self.assertEqual(sort_priority.returncode, 0)
            p_blocks = sort_priority.stdout.strip().split("\n\n")
            self.assertIn(id_3, p_blocks[0])
            self.assertIn(id_2, p_blocks[1])
            self.assertIn(id_4, p_blocks[2])
            self.assertIn(id_1, p_blocks[3])

            sort_status = run_cli("list", "--sort", "status", cwd=tmp)
            self.assertEqual(sort_status.returncode, 0)
            s_blocks = sort_status.stdout.strip().split("\n\n")
            self.assertIn(id_1, s_blocks[0])
            self.assertIn(id_2, s_blocks[1])
            self.assertIn(id_4, s_blocks[2])
            self.assertIn(id_3, s_blocks[3])

            sort_due = run_cli("list", "--sort", "due-date", cwd=tmp)
            self.assertEqual(sort_due.returncode, 0)
            self.assertEqual(sort_due.stdout, default_res.stdout)

    def test_list_filters_individual_combined_and_empty_match(self) -> None:
        id_1 = "00000000-0000-4000-8000-000000000001"
        id_2 = "00000000-0000-4000-8000-000000000002"
        id_3 = "00000000-0000-4000-8000-000000000003"
        with tempfile.TemporaryDirectory() as tmp:
            store = Path(tmp) / "tasks.json"
            self._write_store(
                store,
                [
                    {
                        "id": id_1,
                        "title": "Pendiente baja",
                        "description": "",
                        "priority": "low",
                        "due_date": "2026-12-18",
                        "status": "pending",
                    },
                    {
                        "id": id_2,
                        "title": "Pendiente alta",
                        "description": "",
                        "priority": "high",
                        "due_date": "2026-12-20",
                        "status": "pending",
                    },
                    {
                        "id": id_3,
                        "title": "Completada media",
                        "description": "",
                        "priority": "medium",
                        "due_date": "2026-12-20",
                        "status": "completed",
                    },
                ],
            )

            # Ejemplo de aceptación R04: pending ordenadas por priority
            r04 = run_cli("list", "--status", "pending", "--sort", "priority", cwd=tmp)
            self.assertEqual(r04.returncode, 0)
            r04_blocks = r04.stdout.strip().split("\n\n")
            self.assertEqual(len(r04_blocks), 2)
            self.assertIn(id_2, r04_blocks[0])
            self.assertIn(id_1, r04_blocks[1])

            only_priority = run_cli("list", "--priority", "medium", cwd=tmp)
            self.assertEqual(only_priority.returncode, 0)
            self.assertIn(id_3, only_priority.stdout)
            self.assertNotIn(id_1, only_priority.stdout)

            only_date = run_cli("list", "--due-date", "2026-12-20", cwd=tmp)
            self.assertEqual(only_date.returncode, 0)
            self.assertIn(id_2, only_date.stdout)
            self.assertIn(id_3, only_date.stdout)
            self.assertNotIn(id_1, only_date.stdout)

            combined = run_cli(
                "list",
                "--status",
                "pending",
                "--priority",
                "high",
                "--due-date",
                "2026-12-20",
                cwd=tmp,
            )
            self.assertEqual(combined.returncode, 0)
            self.assertEqual(len(combined.stdout.strip().split("\n\n")), 1)
            self.assertIn(id_2, combined.stdout)

            empty = run_cli(
                "list",
                "--status",
                "completed",
                "--priority",
                "high",
                cwd=tmp,
            )
            self.assertEqual(empty.returncode, 0)
            self.assertEqual(empty.stderr, "")
            self.assertIn("no hay tareas", empty.stdout.lower())

    def test_list_rejects_invalid_filters_and_sort(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_cases = [
                (("list", "--status", "archived"), "--status"),
                (("list", "--priority", "urgent"), "--priority"),
                (("list", "--due-date", "2026-02-30"), "due_date"),
                (("list", "--due-date", "20261220"), "due_date"),
                (("list", "--sort", "title"), "--sort"),
            ]
            for args, expected_stderr in bad_cases:
                with self.subTest(args=args):
                    res = run_cli(*args, cwd=tmp)
                    self.assertNotEqual(res.returncode, 0)
                    self.assertEqual(res.stdout, "")
                    self.assertIn(expected_stderr, res.stderr)
            self.assertFalse((Path(tmp) / "tasks.json").exists())

    def test_add_complete_and_list_end_to_end_and_corrupted_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res_add = run_cli(
                "add",
                "--title",
                "Entregar HPI",
                "--priority",
                "high",
                "--due-date",
                "2026-12-20",
                cwd=tmp,
            )
            self.assertEqual(res_add.returncode, 0)
            task_id = res_add.stdout.strip()

            listed_pending = run_cli("list", "--status", "pending", cwd=tmp)
            self.assertEqual(listed_pending.returncode, 0)
            self.assertIn(task_id, listed_pending.stdout)
            self.assertIn("Entregar HPI", listed_pending.stdout)
            self.assertIn("status: pending", listed_pending.stdout)

            res_complete = run_cli("complete", task_id, cwd=tmp)
            self.assertEqual(res_complete.returncode, 0)

            listed_completed = run_cli("list", "--status", "completed", cwd=tmp)
            self.assertEqual(listed_completed.returncode, 0)
            self.assertIn(task_id, listed_completed.stdout)
            self.assertIn("status: completed", listed_completed.stdout)

            store = Path(tmp) / "tasks.json"
            corrupted = b"{corrupto"
            store.write_bytes(corrupted)
            bad_list = run_cli("list", cwd=tmp)
            self.assertNotEqual(bad_list.returncode, 0)
            self.assertEqual(bad_list.stdout, "")
            self.assertIn("tasks.json", bad_list.stderr)
            self.assertEqual(store.read_bytes(), corrupted)


if __name__ == "__main__":
    unittest.main()
