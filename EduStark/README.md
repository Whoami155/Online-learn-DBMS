# EduStark

EduStark is a small **online learning platform** built with **Flask** and **MySQL** (SQLite supported for local development). Instructors create courses, assignments, and quizzes; learners enroll, submit work (including file uploads), take auto-graded quizzes, and participate in course discussions.

---

## Features

| Area | What you get |
|------|----------------|
| **Accounts** | Register / login; roles: **student** or **instructor** |
| **Courses** | Create, browse, enroll |
| **Assignments** | Text and/or **file uploads** from the learner’s device; instructors can download submissions |
| **Teacher files** | Optional attachment on assignment creation (slides, PDFs, templates) |
| **Quizzes** | MCQ assessments; auto-scoring; review page with correct answers |
| **Discussion** | Per-course discussion threads |
| **UI** | Responsive layout (Bootstrap + custom CSS) |

---

## Tech stack

- **Backend:** Python 3, Flask, Flask-Login, Flask-SQLAlchemy  
- **Database:** MySQL 8 (default) via PyMySQL; **SQLite** optional via `DATABASE_URL`  
- **Frontend:** Jinja2 templates, Bootstrap 5  
- **Config:** `python-dotenv` (`.env`)

---

## Repository layout

```
EduStark/
├── app/                    # Application package
│   ├── __init__.py         # App factory, DB init, CLI
│   ├── models.py           # SQLAlchemy models
│   ├── routes.py           # HTTP routes (controllers)
│   ├── db_migrate.py       # Lightweight schema patches for existing DBs
│   ├── file_utils.py       # Upload validation & storage helpers
│   ├── static/             # CSS, assets
│   └── templates/          # Jinja HTML
├── sql/
│   └── schema_mysql.sql    # Reference MySQL DDL (VS Code / DBA use)
├── config.py               # Settings (DB URL, uploads, limits)
├── run.py                  # Entry point: `python run.py`
├── docker-compose.yml      # Optional local MySQL
├── requirements.txt
├── dox.md                  # Backend route/controller notes
└── README.md               # This file
```

---

## Prerequisites

- **Python 3.10+** (3.13 works)  
- **MySQL 8** (or Docker — see below), **or** SQLite for quick local runs  
- **Git** (optional)

---

## Quick start (Windows / PowerShell)

```powershell
cd C:\Users\dhruv\EduStark
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
copy .env.example .env
```

### 1) Database

**Option A — MySQL with Docker (matches default `DATABASE_URL`)**

```powershell
docker compose up -d
```

Creates database `edustark`, user `root`, password `password`, port `3306`.

**Option B — Local MySQL**

Create a database:

```sql
CREATE DATABASE edustark CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Set `DATABASE_URL` in `.env` to match your host, user, password, and database.

**Option C — SQLite (development only)**

In `.env`, set for example:

```env
DATABASE_URL=sqlite:///C:/Users/dhruv/EduStark/instance/edustark.db
```

The `instance/` folder is a common place for a local SQLite file. Create it if needed:

```powershell
mkdir instance -Force
```

### 2) Initialize tables

```powershell
python -m flask --app run.py init-db
```

On normal app startup, missing tables are also created (`db.create_all()`), and small **schema patches** run for older databases (`app/db_migrate.py`).

### 3) Run the app

```powershell
python run.py
```

Open **http://127.0.0.1:5000**

Use **Register** to create an instructor or student, then create a course (instructor) or enroll (student).

---

## Environment variables

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY` | Flask session secret — **change in production** |
| `DATABASE_URL` | SQLAlchemy URI (MySQL or SQLite). Default in `config.py` points at local MySQL |

Example (MySQL):

```env
SECRET_KEY=your-long-random-string
DATABASE_URL=mysql+pymysql://root:password@localhost:3306/edustark?charset=utf8mb4
```

---

## File uploads

- Stored under **`uploads/submissions/`** (created automatically; listed in `.gitignore`).  
- **Max size:** 16 MB per request (`MAX_CONTENT_LENGTH` in `config.py`).  
- Allowed extensions are defined in `app/file_utils.py` (PDF, Office, images, ZIP, TXT, CSV, etc.).  
- **Teacher** attachments on assignments and **student** submission files use the same storage folder and validation.

---

## SQL reference & VS Code

- **`sql/schema_mysql.sql`** — full MySQL DDL for reference or manual setup.  
- Recommended extensions (see `.vscode/extensions.json`): **SQLTools** + **MySQL** driver for browsing and running queries.

---

## Troubleshooting

### `sqlite3.DatabaseError: database disk image is malformed`

The SQLite file is corrupted. **Stop all running Flask/Python processes**, then remove the bad file (path is in your `DATABASE_URL`), for example:

```powershell
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
Remove-Item .\instance\edustark.db* -ErrorAction SilentlyContinue
python -m flask --app run.py init-db
python run.py
```

The app tries to quarantine corrupted SQLite files on startup; on Windows, if the file is **locked**, close other terminals/IDE runs using the DB first.

### `PermissionError` when renaming `edustark.db`

Another process still has the database open. Stop Python/Flask, then retry.

### `Can't connect to MySQL server on '@localhost'` / `getaddrinfo failed`

Your `DATABASE_URL` is almost certainly **malformed**. The most common cause is an **`@` inside the password** without URL encoding — the first `@` ends the `user:password` section, so the host becomes garbage like `@localhost`.

Fix by encoding `@` as **`%40`** in the password, for example:

```env
DATABASE_URL=mysql+pymysql://root:myP%40ssword@localhost:3306/edustark?charset=utf8mb4
```

Also avoid `@@` after the password (that is not valid escaping in a URL).

### Uploads fail silently or “OperationalError” on submissions

Older DBs might still have `submission.content` as `NOT NULL`. The app uses a small placeholder when only a file is submitted; for a clean schema, allow NULL on `content` (see `sql/schema_mysql.sql` or run migrations).

### Use the project venv

Always activate `.venv` so you do not mix with global Python packages:

```powershell
.\.venv\Scripts\Activate.ps1
```

---

## CLI

| Command | Description |
|---------|-------------|
| `python -m flask --app run.py init-db` | Create database tables |
| `python run.py` | Run development server (`debug=True`) |

---

## Documentation

- **`dox.md`** — high-level description of routes/controllers in `app/routes.py`.

---

## Production notes (brief)

- Set a strong `SECRET_KEY` and a proper `DATABASE_URL`.  
- Run with a production WSGI server (e.g. Gunicorn on Linux) and put nginx or similar in front.  
- Do not rely on Flask `debug=True` in production.  
- Back up MySQL regularly; store uploads on persistent disk or object storage if you scale.

---

## License

This project is provided as-is for learning and demonstration. Add a `LICENSE` file if you need a specific license.
