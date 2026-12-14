"""Punto de entrada de línea de comandos para la aplicación To-do list."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Sequence

from todo.service import SORT_FIELDS, TaskService
from todo.storage import JsonTaskStorage
from todo.task import (
    Task,
    TodoError,
    VALID_PRIORITIES,
    VALID_STATUSES,
)


def build_parser() -> argparse.ArgumentParser:
    """Construye el analizador de argumentos CLI para `python -m todo`."""
    parser = argparse.ArgumentParser(
        prog="todo",
        description="Gestor de tareas (To-do list) en línea de comandos.",
    )
    parser.add_argument(
        "--data-file",
        default="tasks.json",
        help="Ruta al archivo JSON de tareas (por defecto: tasks.json).",
    )

    subparsers = parser.add_subparsers(
        dest="command",
        required=True,
        metavar="COMANDO",
    )

    add_parser = subparsers.add_parser("add", help="Crear una nueva tarea.")
    add_parser.add_argument("--title", required=True, help="Título de la tarea.")
    add_parser.add_argument(
        "--description",
        default="",
        help="Descripción opcional de la tarea (por defecto vacía).",
    )
    add_parser.add_argument(
        "--priority",
        required=True,
        choices=VALID_PRIORITIES,
        help="Prioridad de la tarea.",
    )
    add_parser.add_argument(
        "--due-date",
        required=True,
        help="Fecha de vencimiento en formato YYYY-MM-DD.",
    )

    edit_parser = subparsers.add_parser("edit", help="Editar una tarea existente.")
    edit_parser.add_argument("id", metavar="ID", help="UUID de la tarea a editar.")
    edit_parser.add_argument("--title", default=None, help="Nuevo título.")
    edit_parser.add_argument(
        "--description", default=None, help="Nueva descripción."
    )
    edit_parser.add_argument(
        "--priority",
        default=None,
        choices=VALID_PRIORITIES,
        help="Nueva prioridad.",
    )
    edit_parser.add_argument(
        "--due-date",
        default=None,
        help="Nueva fecha de vencimiento (YYYY-MM-DD).",
    )

    complete_parser = subparsers.add_parser(
        "complete", help="Marcar una tarea como completada."
    )
    complete_parser.add_argument(
        "id", metavar="ID", help="UUID de la tarea a completar."
    )

    list_parser = subparsers.add_parser(
        "list", help="Listar tareas con filtros y ordenación opcionales."
    )
    list_parser.add_argument(
        "--status",
        default=None,
        choices=VALID_STATUSES,
        help="Filtrar por estado.",
    )
    list_parser.add_argument(
        "--priority",
        default=None,
        choices=VALID_PRIORITIES,
        help="Filtrar por prioridad.",
    )
    list_parser.add_argument(
        "--due-date",
        default=None,
        help="Filtrar por fecha exacta (YYYY-MM-DD).",
    )
    list_parser.add_argument(
        "--search",
        default=None,
        help="Filtrar por texto en título o descripción (sin distinguir mayúsculas).",
    )
    list_parser.add_argument(
        "--sort",
        default="due-date",
        choices=SORT_FIELDS,
        help="Criterio de ordenación (por defecto: due-date).",
    )

    export_parser = subparsers.add_parser(
        "export", help="Exportar todas las tareas a un archivo JSON nuevo."
    )
    export_parser.add_argument(
        "path", metavar="PATH", help="Ruta del archivo JSON de destino."
    )

    import_parser = subparsers.add_parser(
        "import", help="Importar tareas desde un archivo JSON."
    )
    import_parser.add_argument(
        "path", metavar="PATH", help="Ruta del archivo JSON a importar."
    )

    return parser


def format_task(task: Task) -> str:
    """Formatea una tarea mostrando sus seis campos de forma legible."""
    return "\n".join(
        [
            f"id: {task.id}",
            f"title: {task.title}",
            f"description: {task.description}",
            f"priority: {task.priority}",
            f"due_date: {task.due_date.isoformat()}",
            f"status: {task.status}",
        ]
    )


def _dispatch(args: argparse.Namespace, service: TaskService) -> int:
    """Ejecuta el subcomando indicado usando el servicio de tareas."""
    if args.command == "add":
        task = service.add_task(
            title=args.title,
            description=args.description,
            priority=args.priority,
            due_date=args.due_date,
        )
        print(task.id)
        return 0
    if args.command == "edit":
        task = service.edit_task(
            args.id,
            title=args.title,
            description=args.description,
            priority=args.priority,
            due_date=args.due_date,
        )
        print(f"Tarea actualizada: {task.id}")
        return 0
    if args.command == "complete":
        task = service.complete_task(args.id)
        print(f"Tarea completada: {task.id}")
        return 0
    if args.command == "list":
        tasks = service.list_tasks(
            status=args.status,
            priority=args.priority,
            due_date=args.due_date,
            search=args.search,
            sort_by=args.sort,
        )
        if not tasks:
            print("No hay tareas.")
            return 0
        print("\n\n".join(format_task(task) for task in tasks))
        return 0
    if args.command == "export":
        exported = service.export_tasks(args.path)
        print(f"Tareas exportadas ({len(exported)}) a '{args.path}'.")
        return 0
    if args.command == "import":
        imported = service.import_tasks(args.path)
        print(f"Tareas importadas ({len(imported)}) desde '{args.path}'.")
        return 0
    raise TodoError(
        f"El comando '{args.command}' no está reconocido."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecuta la CLI y devuelve el código de salida apropiado."""
    parser = build_parser()
    args = parser.parse_args(argv)
    service = TaskService(JsonTaskStorage(Path(args.data_file)))
    try:
        return _dispatch(args, service)
    except TodoError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
