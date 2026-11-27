# Task Manager API

A Django REST Framework API for tasks and one-level subtasks. It supports CRUD, validation with a consistent error body, rule-based reminder parsing, subtask breakdown, idempotent POST requests, filtering, search, ordering, and page-number pagination.

## Run with Docker

Docker Compose starts PostgreSQL and the API. Migrations run when the API container starts.

```powershell
docker compose up --build
```

The API is available at `http://localhost:8000/api/`. To use environment-specific credentials, copy `.env.example` to `.env` and set local values first. `.env` is ignored by Git. Do not put a real API key in the repository.

## Run locally

Start a PostgreSQL 16 database, then create a virtual environment and install dependencies:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Set `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, and `POSTGRES_PORT` for your local database. Apply migrations and start Django:

```powershell
python manage.py migrate
python manage.py runserver
```

## Data model

Tasks have a required title and description, a completion flag, optional due date, low/medium/high priority, an optional self-referencing parent, optional recurrence text, and created/updated timestamps. A task can have subtasks only one level deep. Deleting a parent cascades to its subtasks.

`recurrence` stores a lightweight label (`daily`, `weekly`, `monthly`, or `yearly`) recognized by the text parser. The API does not schedule recurring copies of a task.

## Endpoints

All routes are under `/api/`.

| Method | Path | Behavior |
| --- | --- | --- |
| GET, POST | `/tasks/` | Paginated list / create |
| GET, PUT, PATCH, DELETE | `/tasks/{id}/` | Retrieve, replace, update, or cascade delete |
| POST | `/tasks/from-text/` | Parse reminder text and create a task |
| GET, POST | `/tasks/{id}/subtasks/` | List children / create one child |
| POST | `/tasks/{id}/breakdown/` | Generate and atomically create child tasks |
| GET | `/tasks/priority/{level}/` | Filter by `low`, `medium`, or `high` |

The list endpoint supports `completed`, `priority`, and `parent` filters; `search` searches title and description; `ordering` accepts `created_at`, `updated_at`, `due_date`, `priority`, or `title` (prefix a field with `-` for descending order). Page size is fixed at 10.

## Examples

The examples below use `id: 1` for the parent and `id: 2` for a child. Generated IDs and timestamps will differ.

### List tasks

```http
GET /api/tasks/?page=1&completed=false&priority=high&search=rent&ordering=-created_at
```

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [{
    "id": 1,
    "title": "Pay rent",
    "description": "Pay rent for the apartment",
    "completed": false,
    "due_date": "2026-12-01",
    "priority": "high",
    "parent": null,
    "recurrence": null,
    "created_at": "2026-11-27T08:00:00Z",
    "updated_at": "2026-11-27T08:00:00Z"
  }]
}
```

### Create a task

```http
POST /api/tasks/
Content-Type: application/json
Idempotency-Key: create-rent-001

{
  "title": "Pay rent",
  "description": "Pay rent for the apartment",
  "due_date": "2026-12-01",
  "priority": "high"
}
```

```json
{
  "id": 1,
  "title": "Pay rent",
  "description": "Pay rent for the apartment",
  "completed": false,
  "due_date": "2026-12-01",
  "priority": "high",
  "parent": null,
  "recurrence": null,
  "created_at": "2026-11-27T08:00:00Z",
  "updated_at": "2026-11-27T08:00:00Z"
}
```

### Retrieve, replace, update, and delete

```http
GET /api/tasks/1/
```

Returns the task object shown in the create response.

```http
PUT /api/tasks/1/
Content-Type: application/json

{"title":"Pay rent","description":"Pay rent on time","completed":false,"priority":"medium"}
```

```json
{"id":1,"title":"Pay rent","description":"Pay rent on time","completed":false,"due_date":null,"priority":"medium","parent":null,"recurrence":null,"created_at":"2026-11-27T08:00:00Z","updated_at":"2026-11-27T08:05:00Z"}
```

```http
PATCH /api/tasks/1/
Content-Type: application/json

{"completed":true}
```

Returns HTTP 200 with the updated task object, including `"completed": true` and the current `updated_at`:

```json
{"id":1,"title":"Pay rent","description":"Pay rent on time","completed":true,"due_date":null,"priority":"medium","parent":null,"recurrence":null,"created_at":"2026-11-27T08:00:00Z","updated_at":"2026-11-27T08:06:00Z"}
```

Delete cascades to subtasks and returns HTTP 204 with no response body:

```http
DELETE /api/tasks/1/
```

### Create from reminder text

```http
POST /api/tasks/from-text/
Content-Type: application/json
Idempotency-Key: rent-text-001

{"text": "Remind me to pay rent on the 1st of every month"}
```

```json
{
  "id": 3,
  "title": "Pay rent",
  "description": "Remind me to pay rent on the 1st of every month",
  "completed": false,
  "due_date": "2026-12-01",
  "priority": "medium",
  "parent": null,
  "recurrence": "monthly",
  "created_at": "2026-11-27T08:00:00Z",
  "updated_at": "2026-11-27T08:00:00Z"
}
```

### List and create subtasks

```http
GET /api/tasks/1/subtasks/
```

Returns a JSON array of task objects; with no children it returns `[]`.

```http
POST /api/tasks/1/subtasks/
Content-Type: application/json
Idempotency-Key: rent-child-001

{"title":"Check account balance","description":"Confirm funds are available"}
```

Returns HTTP 201 with a task object whose `parent` is `1`.

```json
{"id":2,"title":"Check account balance","description":"Confirm funds are available","completed":false,"due_date":null,"priority":"medium","parent":1,"recurrence":null,"created_at":"2026-11-27T08:10:00Z","updated_at":"2026-11-27T08:10:00Z"}
```

### Break down a task

```http
POST /api/tasks/1/breakdown/
Idempotency-Key: rent-breakdown-001
```

Returns HTTP 201 with a JSON array of generated child task objects. For a task titled `Pay rent` with description `Pay rent for the apartment`, an example response is:

```json
[
  {"id":4,"title":"Plan Pay rent for the apartment","description":"Plan Pay rent for the apartment","completed":false,"due_date":"2026-12-01","priority":"high","parent":1,"recurrence":null,"created_at":"2026-11-27T08:15:00Z","updated_at":"2026-11-27T08:15:00Z"},
  {"id":5,"title":"Complete Pay rent for the apartment","description":"Complete Pay rent for the apartment","completed":false,"due_date":"2026-12-01","priority":"high","parent":1,"recurrence":null,"created_at":"2026-11-27T08:15:00Z","updated_at":"2026-11-27T08:15:00Z"},
  {"id":6,"title":"Review Pay rent for the apartment","description":"Review Pay rent for the apartment","completed":false,"due_date":"2026-12-01","priority":"high","parent":1,"recurrence":null,"created_at":"2026-11-27T08:15:00Z","updated_at":"2026-11-27T08:15:00Z"}
]
```

Each child has `parent: 1`; all generated children are validated before any are saved.

### Filter by priority

```http
GET /api/tasks/priority/high/?page=1
```

Returns the same paginated response shape as `GET /api/tasks/`, filtered to high-priority tasks.

```json
{"count":1,"next":null,"previous":null,"results":[{"id":1,"title":"Pay rent","description":"Pay rent for the apartment","completed":false,"due_date":"2026-12-01","priority":"high","parent":null,"recurrence":null,"created_at":"2026-11-27T08:00:00Z","updated_at":"2026-11-27T08:00:00Z"}]}
```

### Validation error

```http
POST /api/tasks/
Content-Type: application/json

{"title":" ","description":"","due_date":"2026-02-30","priority":"urgent"}
```

Returns HTTP 400. The error contract is consistent for validation failures and missing task IDs:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Validation failed",
    "details": [
      {"field": "title", "issue": "must not be empty"},
      {"field": "description", "issue": "must not be empty"},
      {"field": "due_date", "issue": "must be a real YYYY-MM-DD date"},
      {"field": "priority", "issue": "\"urgent\" is not a valid choice."}
    ]
  }
}
```

### Text parser behavior

The rule-based parser recognizes today, tomorrow, ISO dates, ordinal days of a month, and daily/weekly/monthly/yearly recurrence phrases. Its swappable signature is `parse_task_text(text, today=None)` in `tasks/api.py`. Parsed output is passed through `TaskSerializer` before saving. Invalid parser output returns 502 in the standard error shape and saves no task. If you replace it with an LLM-backed parser, set `LLM_API_KEY` in your local `.env` or process environment; the default parser does not read or require that key.

An idempotency key is optional on task create, text create, subtask create, and breakdown. A successful response is retained in process memory. Repeating the same key for the same route and body replays the response; using it with a different body returns 422. This store is intentionally in-memory for the assignment and does not share keys across API worker processes or survive a restart.

## Validation and errors

Titles and descriptions cannot be blank, `completed` must be boolean, dates must be real `YYYY-MM-DD` dates, and priority must be `low`, `medium`, or `high`. Invalid task IDs return 404. Every 400 or 404 response uses this shape, with string `code` and `message` values:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Validation failed",
    "details": [{"field": "title", "issue": "must not be empty"}]
  }
}
```

The same envelope is used for parser and idempotency errors at 422 or 502. Breakdown validates every proposed child before writing any; its writes run in a database transaction.

## API docs and Postman

- Hand-authored OpenAPI document: [`openapi.yaml`](openapi.yaml)
- Postman collection: [`postman/Task Manager API.postman_collection.json`](postman/Task%20Manager%20API.postman_collection.json)

Import the collection and set `base_url` if the API is hosted elsewhere. It includes CRUD, invalid input, text parsing, subtasks, breakdown, filtering, idempotency replay/conflict examples, and the priority route. Its page-2 check creates eleven high-priority fixture tasks; run it against a disposable database or remove those fixtures afterward.

With the Compose API running, the collection can also be run from PowerShell:

```powershell
postman collection run "postman/Task Manager API.postman_collection.json" --no-report-events --env-var "base_url=http://localhost:8000/api"
```

## Checklist hardening notes

The AI-generated checklist did not cover comparing request bodies for a reused idempotency key or ensuring a breakdown saves no partial children. I added body matching, validation of every child before any write, a database transaction, and a one-level hierarchy check. The collection and error contract capture those cases along with invalid dates, unknown IDs, parser output, and priority values.
