"""Pruebas de la interfaz de línea de comandos (Paso 1: ayuda y errores)."""

import subprocess
import sys
import unittest


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    """Ejecuta `python -m todo` con los argumentos dados y captura salidas."""
    return subprocess.run(
        [sys.executable, "-m", "todo", *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class TestCliPaso1(unittest.TestCase):
    """Comprueba ayuda, códigos de salida y mensajes en stderr ante entradas inválidas."""

    def test_help_exits_zero_and_prints_commands(self) -> None:
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        for cmd in ("add", "edit", "complete", "list", "export", "import"):
            self.assertIn(cmd, result.stdout)

    def test_add_rejects_blank_title_with_stderr(self) -> None:
        result = run_cli(
            "add", "--title", "   ", "--priority", "high", "--due-date", "2026-12-20"
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn("title", result.stderr)

    def test_add_rejects_impossible_and_non_hyphenated_dates(self) -> None:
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
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn("due_date", result.stderr)

    def test_add_rejects_invalid_priority_with_stderr(self) -> None:
        result = run_cli(
            "add",
            "--title",
            "Entregar HPI",
            "--priority",
            "urgent",
            "--due-date",
            "2026-12-20",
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


if __name__ == "__main__":
    unittest.main()
