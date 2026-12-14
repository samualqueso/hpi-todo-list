# Requisitos de la To-do list

**Estado** · Revisado, pendiente de aprobación

La aplicación está dirigida a estudiantes que gestionan sus propias tareas en un equipo. Se usará en el terminal con Python 3.13 y la biblioteca estándar. El comando de pruebas será `python -m unittest discover -s tests -v`.

## Datos de una tarea

| Campo | Valores válidos |
| --- | --- |
| `id` | UUID v4 en formato canónico en minúsculas (`8-4-4-4-12`), asignado al crear la tarea y conservado al editar, importar y exportar. Cualquier `ID` que no sea un UUID válido se rechaza con error. |
| `title` | Texto (`str`) con al menos un carácter después de quitar los espacios de los extremos (`strip()`). Se guarda ya recortado. |
| `description` | Texto (`str`, nunca `null`). Puede estar vacío (`""`). |
| `priority` | `low`, `medium` o `high` en minúsculas exactas. |
| `due_date` | Fecha real en formato estricto `YYYY-MM-DD` (cuatro dígitos de año, dos de mes y dos de día). Se admiten fechas pasadas. |
| `status` | `pending` o `completed` en minúsculas exactas. Una tarea nueva empieza en `pending`. |

## Requisitos funcionales

| ID | Requisito y ejemplo de aceptación |
| --- | --- |
| R01 | `add` requiere `--title`, `--priority` y `--due-date`, guarda una descripción vacía (`""`) si se omite `--description` e imprime únicamente su ID en `stdout`. Crear «Entregar HPI» con prioridad `high` y fecha `2026-12-20` hace que aparezca como pendiente en `list`. Un título en blanco (o solo espacios), una prioridad desconocida o una fecha imposible o sin guiones (`2026-02-30`, `20261220`) producen un error y dejan el almacén intacto (sin crearlo si no existía). |
| R02 | `edit ID` requiere al menos uno de `--title`, `--description`, `--priority` o `--due-date` y modifica solo los campos indicados (se permite `--description ""` para vaciar la descripción). Editar solo la prioridad conserva los demás campos, el ID y el estado (incluso si la tarea ya está `completed`). Un ID inválido o inexistente, omitir opciones de modificación o pasar un valor inválido producen un error y dejan el almacén intacto. |
| R03 | `complete ID` marca la tarea como `completed`. Repetir la acción sobre una tarea ya completada conserva ese estado y termina con código `0`. Un ID inválido o inexistente produce un error y deja el almacén intacto. |
| R04 | `list` muestra en `stdout` de forma legible el ID y los cinco campos de cada tarea (incluida `description` aunque esté vacía). Si no hay tareas o ninguna coincide, termina con código `0` e informa que no hay tareas. Admite filtros combinables por `--status`, `--priority`, `--due-date` exacta y `--search TEXTO` (búsqueda sin distinguir mayúsculas/minúsculas en `title` y `description`; rechaza texto vacío o solo espacios). `--sort` admite `status` (pendientes primero), `priority` (`high`, `medium`, `low`) o `due-date` (la fecha más antigua primero). Sin `--sort`, ordena por `due-date`. Los empates se resuelven por `id` lexicográfico ascendente. Valores inválidos en filtros o `--sort` producen un error. Con dos tareas pendientes de prioridades distintas y una completada, filtrar por `pending` y ordenar por `priority` muestra solo las dos pendientes, con la de prioridad alta al principio. |
| R05 | Las tareas se guardan en JSON UTF-8 local con el mismo formato `{"tasks": [...]}` de R06. `--data-file` (indicado antes del subcomando) permite configurar la ruta y el valor por defecto es `tasks.json` en el directorio de trabajo. Si el archivo todavía no existe, las consultas (`list`, `export`) lo tratan como lista vacía sin crear el archivo ni sus directorios padre; las escrituras (`add`, `edit`, `complete`, `import`) crean los directorios padre si faltan. Una tarea completada debe aparecer como completada en una invocación posterior y al reemplazar el contenedor si se usa el mismo volumen. Si el archivo almacenado está dañado (JSON inválido, codificación no UTF-8, ausencia de lista `tasks`, registro inválido o ID duplicado), se informa del problema identificando el archivo y se conserva intacto en disco. |
| R06 | `export PATH` guarda todas las tareas en un archivo nuevo JSON UTF-8 y `import PATH` añade tareas con sus IDs y estados al almacén existente sin perder las previas. Ambos usan un documento con una clave `tasks` que contiene una lista de objetos con exactamente los seis campos definidos arriba (`import` acepta `{"tasks": []}`). Si el almacén todavía no existe, `export` genera una copia JSON vacía (`{"tasks": []}`) sin crear `tasks.json` (ni el archivo de `--data-file`). Para proteger los archivos existentes, si `PATH` ya existe (o si el almacén está dañado), `export` falla sin sobrescribir ni modificar el destino. Exportar a un archivo e importarlo en un almacén vacío recupera todos los campos. Un archivo `PATH` inexistente, JSON inválido, no UTF-8, registro inválido (campos faltantes, extra o tipos erróneos), un ID repetido en el archivo o un ID que ya existe en el almacén rechazan toda la importación y dejan el almacén intacto. |
| R07 | Los comandos devuelven código `0` cuando terminan correctamente y código distinto de cero con un mensaje en `stderr` (sin salida de éxito en `stdout`) si fallan, incluidos los errores de sintaxis o argumentos CLI. Los mensajes identifican el campo, ID o archivo que causó el error. Por ejemplo, completar un UUID válido que no existe identifica el ID en el mensaje, y un destino ya existente en `export` identifica `PATH`. |

El punto de entrada será `python -m todo`. Los siguientes comandos muestran cómo se utilizará.

```text
python -m todo add --title "Entregar HPI" --priority high --due-date 2026-12-20
python -m todo edit ID --priority medium
python -m todo complete ID
python -m todo list --status pending --priority medium --due-date 2026-12-20 --sort priority
python -m todo --data-file datos/tareas.json export copia.json
python -m todo --data-file datos/tareas-nuevas.json import copia.json
```

## Fuera de alcance

Interfaz gráfica o web, autenticación, colaboración, sincronización en la nube, notificaciones, recurrencias, borrado de tareas y reapertura de tareas completadas.
