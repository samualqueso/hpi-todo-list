# HPI Unit 3 · To-do list

Javier Quesada, Samuel Quesada, Daniel Díaz, Norberto Cabrillo and Pedro Galindo

A Python command-line app for creating, editing, completing and finding tasks. Tasks are stored in JSON and can be imported and exported.

## Submission

- [Critical report (PDF)](submission/Report.pdf) · [LaTeX source](submission/Report.tex)
- [Presentation (PDF)](submission/Presentation.pdf) · [Editable LaTeX slides](submission/Presentation.tex)
- [Requirements](requirements.md) · [Implementation plan](implementation-plan.md)
- [Application](todo/) · [Tests](tests/) · [Dockerfile](Dockerfile) · [Evidence](evidence/)

The assessed release is [v1.1.0](https://github.com/samualqueso/hpi-todo-list/tree/v1.1.0) at `c586b81`. The final documentation commit adds the submission files and verification notes. The original development records are in Spanish. To compile the documents, run `tectonic Report.tex` and `tectonic Presentation.tex` from the submission folder.

## Get the project

```powershell
git clone https://github.com/samualqueso/hpi-todo-list.git
Set-Location hpi-todo-list
git log --all --graph --oneline --decorate
git diff --stat v1.0.0..v1.1.0
```

## Run the application and tests

Use Python 3.13 from the project root. The first line sets the output encoding for this PowerShell session.

```powershell
$env:PYTHONIOENCODING = 'utf-8'
python -m todo --help
python -m unittest discover -s tests -v
docker build -t hpi-todo .
docker run --rm hpi-todo --help
docker run --rm --entrypoint python hpi-todo -m unittest discover -s tests -v
```

## Repeat the storage check in Docker

The following example uses a new named volume. Each run removes its container when it finishes. All three containers use the same file on that volume.

```powershell
$volume = 'hpi-demo-' + [guid]::NewGuid().ToString('N')
docker volume create $volume
$id = (docker run --rm -v "${volume}:/data" hpi-todo --data-file /data/tasks.json add --title 'Entregar HPI' --priority high --due-date 2026-12-20).Trim()
docker run --rm -v "${volume}:/data" hpi-todo --data-file /data/tasks.json complete $id
docker run --rm -v "${volume}:/data" hpi-todo --data-file /data/tasks.json list --search hpi --status completed
```

The last command should return the same task ID with status completed. In the original volume check the ID was c2b71e26-5b0a-4f68-b1f1-e3e8ad60df06. A new run generates a new ID.
