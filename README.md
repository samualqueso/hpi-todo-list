# To-do list CLI (HPI)

Aplicación de gestión de tareas en línea de comandos implementada con Python 3.13 y su biblioteca estándar.

## Estructura del proyecto

- `todo/`: paquete de la aplicación (`task.py`, `storage.py`, `service.py`, `__main__.py`).
- `tests/`: batería de pruebas unitarias y de extremo a extremo con `unittest`.
- `requirements.md`: requisitos funcionales, reglas de validación y ejemplos de aceptación.
- `implementation-plan.md`: diseño técnico y secuencia de verificación.
- `Dockerfile` y `.dockerignore`: empaquetado y ejecución aislada en contenedor.

## Uso en local (Python 3.13)

El punto de entrada es `python -m todo`. La opción `--data-file RUTA` (por defecto `tasks.json`) debe indicarse **antes** del subcomando:

```powershell
python -m todo --help
python -m todo add --title "Entregar HPI" --priority high --due-date 2026-12-20
python -m todo edit ID --priority medium
python -m todo complete ID
python -m todo list --status pending --priority medium --due-date 2026-12-20 --sort priority
python -m todo list --search "HPI" --status pending
python -m todo --data-file datos/tareas.json export copia.json
python -m todo --data-file datos/tareas-nuevas.json import copia.json
```

### Ejecutar las pruebas en local

```powershell
python -m unittest discover -s tests -v
```

## Uso y pruebas con Docker

### Construir la imagen

```powershell
docker build -t hpi-todo .
```

### Comprobar la ayuda y ejecutar las pruebas en contenedor

```powershell
docker run --rm hpi-todo --help
docker run --rm --entrypoint python hpi-todo -m unittest discover -s tests -v
```

### Ejecutar la aplicación con volumen persistente

```powershell
docker volume create hpi-todo-data
docker run --rm -v hpi-todo-data:/data hpi-todo --data-file /data/tasks.json add --title "Entregar HPI" --priority high --due-date 2026-12-20
docker run --rm -v hpi-todo-data:/data hpi-todo --data-file /data/tasks.json complete ID
docker run --rm -v hpi-todo-data:/data hpi-todo --data-file /data/tasks.json list --status completed
```

Sustituye `ID` por el UUID impreso en `stdout` por el comando `add`.
