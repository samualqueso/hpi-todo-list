# Plan de implementación de la To-do list

**Estado** · Revisado, pendiente de aprobación

## Diseño

| Componente | Responsabilidad e interfaz |
| --- | --- |
| Terminal (`todo/__main__.py`) | Usa `argparse` (aceptando `--data-file` antes del subcomando) para recibir opciones y delegar en el servicio. Imprime resultados en `stdout` (`add` imprime únicamente el UUID) y convierte errores de uso, validación o almacén en mensajes en `stderr` (identificando campo, ID o archivo) con código de salida distinto de cero. |
| Modelo (`todo/task.py`) | Representa una tarea con `dataclasses` y concentra la validación y normalización de campos: `title` recortado con `strip()`, `description` como `str`, `priority` y `status` en minúsculas exactas, `due_date` validada con `^\d{4}-\d{2}-\d{2}$` más `datetime.date.fromisoformat`, y `uuid.UUID` en formato canónico en minúsculas. |
| Servicio (`todo/service.py`) | Aplica las operaciones (`add`, `edit`, `complete`, `list`, `export`, `import`) y valida la importación completa antes de guardar. Depende por inversión de dependencias de un contrato de almacenamiento (`load()`, `save(tasks)`, `read_export(path)` y `write_export(path, tasks)`) para no acceder directamente a archivos ni a JSON, y aplica filtros y ordenación (`status`, `priority`, `due-date`, desempate por `id`). |
| Almacenamiento (`todo/storage.py`) | Lee y escribe el formato JSON UTF-8 acordado (`{"tasks": [...]}`) con `pathlib`. Si el almacén no existe al leer (`load()`), devuelve lista vacía sin crear archivo ni directorios padre; al guardar (`save(tasks)`), crea directorios padre si faltan y publica cambios mediante un archivo temporal en el mismo directorio y reemplazo atómico al final. En exportación (`write_export`), protege destinos existentes rechazando la operación si `PATH` ya existe antes de escribir (también de forma atómica) y comparte las reglas de serialización con la importación (`read_export`). |
| Pruebas (`tests/`) | Batería `unittest` (`python -m unittest discover -s tests -v`) con pruebas unitarias de modelo, almacenamiento (atomicidad, almacén dañado, protección de destinos) y servicio, más pruebas de extremo a extremo por subproceso sobre `python -m todo` verificando `stdout`, `stderr` y códigos de salida. |

Python 3.13 y su biblioteca estándar cubren la aplicación y las pruebas. Git gestiona el historial y Docker se usa para la entrega y la verificación en contenedor (incluyendo `.dockerignore` para excluir `.git/`, `tasks.json` local y `evidence/` de la imagen, mientras el `Dockerfile` copia `todo/` y `tests/` en `WORKDIR /app`).

El principio de **responsabilidad única** separa los cambios de sintaxis de terminal, reglas sobre tareas y formato de archivo. El de **inversión de dependencias** permite que el servicio reciba el almacenamiento desde el punto de entrada y dependa solo de su contrato abstracto sin acoplarse al sistema de ficheros.

El patrón **Repository** encapsula el acceso al almacén de tareas y a los archivos de intercambio. Sus participantes son el servicio, el contrato de almacenamiento y su implementación JSON. Permite probar las reglas del servicio con un almacenamiento en memoria o temporal y cambiar la persistencia sin tocar los comandos. La alternativa más sencilla sería que los manejadores llamaran directamente a funciones de lectura y escritura JSON. El repositorio se justifica porque concentra el manejo de errores, el reemplazo atómico, la protección de destinos existentes y evita repetir la lógica de serialización entre persistencia, importación y exportación.

## Secuencia de trabajo y verificación

| Paso | Implementación | Requisitos | Comprobación |
| --- | --- | --- | --- |
| 1 | Definir la tarea, sus validaciones y el punto de entrada con la ayuda y manejo de errores CLI. Crear pruebas base en `tests/`. | R01, R07 | `python -m todo --help` (código `0`). Verificar errores en `stderr` con código `!= 0` para título vacío o solo espacios, fecha imposible (`2026-02-30`), fecha sin guiones (`20261220`), prioridad inválida y subcomando desconocido. Comprobar `strip()` en título y fecha pasada válida. |
| 2 | Implementar el almacén JSON atómico y los comandos `add`, `edit` y `complete`. Ampliar `tests/`. | R01–R03, R05, R07 | Crear tareas con y sin `--description` (verificando salida de solo UUID en `stdout`, `""` por defecto y fecha pasada). Editar un único campo conservando los otros 5, vaciar descripción (`--description ""`), editar tarea `completed` conservando estado y rechazar `edit` sin opciones. Completar y repetir `complete ID` (código `0`). Probar `--data-file` en subdirectorio nuevo. Verificar en `stderr` (código `!= 0`) ID inexistente, UUID mal formado, valor inválido y almacén dañado (JSON inválido, no UTF-8 o sin `tasks`), comprobando que el almacén previo conserva exactamente su contenido y no quedan archivos temporales. |
| 3 | Añadir `list`, filtros combinados y ordenación. Ampliar `tests/`. | R04, R07 | Ejecutar `list` sin archivo de almacén previo (código `0` y sin crear `tasks.json`). Usar tareas con distintos estados, fechas y prioridades verificando que se muestran los 6 campos (incluida descripción vacía), el orden por defecto (`due-date`), cada `--sort` (`status`, `priority`, `due-date`), empates por `id` ascendente, filtros individuales y los 3 combinados, resultado vacío con código `0` y error en `stderr` (código `!= 0`) ante filtros o `--sort` inválidos. |
| 4 | Añadir `import` y `export` con validación previa a la escritura y protección de destinos existentes. Ampliar `tests/`. | R05–R07 | Ejecutar `export vacia.json` cuando `tasks.json` (o `--data-file`) no existe: comprobar código `0`, `{"tasks": []}` en `vacia.json` y que el almacén sigue sin existir. Crear previamente `destino.json` con contenido conocido (p. ej. `"no-sobrescribir"`), ejecutar `export destino.json` y comprobar código `!= 0`, mensaje en `stderr` con `destino.json` y conservación exacta del archivo previo (y lo mismo si el almacén está dañado). Exportar UTF-8 (tildes/ñ) e importar tanto en almacén vacío como en almacén con tareas previas (y probar `{"tasks": []}`). Importar archivo inexistente, JSON inválido, no UTF-8, registro con campos faltantes/extra/nulos, ID repetido en el archivo tras filas válidas e ID ya existente en el almacén, verificando código `!= 0`, `stderr` e integridad exacta del almacén antes y después. |
| 5 | Ejecutar toda la batería automatizada, corregir defectos y preparar `README.md`, `Dockerfile` y `.dockerignore`. | R01–R07 | Ejecutar `python -m unittest discover -s tests -v` en local y en Docker (`WORKDIR /app`). Confirmar que `.dockerignore` excluye `tasks.json` local, `.git/` y `evidence/`. Revisar código, códigos de salida, `stderr` frente a `stdout` y todos los ejemplos de aceptación. |
| 6 | Verificar el uso normal de la imagen y la persistencia en un volumen. | R05–R07 | Crear y completar una tarea en un contenedor, sustituirlo por otro que monte el mismo volumen y ejecutar `list`. Comprobar en el volumen `export` a ruta nueva y rechazo de `export` sobre destino ya existente. Guardar comandos y salidas en `evidence/`. |

El README deberá incluir los comandos exactos de construcción, ejecución y pruebas. Los siguientes comandos asumen un Dockerfile con `ENTRYPOINT ["python", "-m", "todo"]` y `WORKDIR /app`.

```text
docker build -t hpi-todo .
docker run --rm hpi-todo --help
docker run --rm --entrypoint python hpi-todo -m unittest discover -s tests -v
docker volume create hpi-todo-data
docker run --rm -v hpi-todo-data:/data hpi-todo --data-file /data/tasks.json add --title "Entregar HPI" --priority high --due-date 2026-12-20
docker run --rm -v hpi-todo-data:/data hpi-todo --data-file /data/tasks.json complete ID
docker run --rm -v hpi-todo-data:/data hpi-todo --data-file /data/tasks.json list --status completed
```

## GitFlow y evidencias

1. Pedir a Antigravity que señale ambigüedades en estos documentos. Revisarlas y guardar los documentos aprobados en un commit antes de iniciar la implementación.
2. Partir de `main`, crear `develop` y encargar cambios en ramas `feature/*`. Revisar diffs y pruebas antes de fusionar en `develop`.
3. Llevar la primera versión verificada a `main`, etiquetarla como `v1.0.0` e incorporar los ajustes de la versión a `develop` si los hubo.
4. Después de la etiqueta, acordar un requisito pequeño y desarrollarlo en otra rama. Revisar el cambio, repetir las comprobaciones pertinentes y registrar las diferencias con `v1.0.0`.
5. Guardar en `evidence/` los identificadores de los commits de entrada, instrucciones y respuestas seleccionadas, resultados de pruebas, comprobaciones propias, diffs e intervenciones manuales. Usar esas evidencias en el informe para distinguir lo solicitado de lo obtenido y explicar los hallazgos observados.
