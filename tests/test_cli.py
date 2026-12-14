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


if __name__ == "__main__":
    unittest.main()
