# PropertyHub API (FastAPI)

Standalone service for the PropertyHub / Swastik Property app. Deploy this repository **separately** from the Next.js frontend (`swastik_property/`).

## Repository layout

```
roshan/
  swastik_property/      # Next.js app (Prisma/SQLite + NextAuth by default)
  swastik_property_api/  # This API (FastAPI + Supabase Postgres + Cloudinary)
```

No code in the Next app references this folder; integration is via **HTTP** and **environment variables** only.

## Migrate Prisma SQLite → Postgres

If you have data in `swastik_property/prisma/dev.db` (from Prisma) and want it in the API’s Postgres:

1. Ensure the API has run at least once against Postgres so tables exist (`AUTO_CREATE_TABLES=true` or migrations).
2. From **`swastik_property_api`** (venv active, `DATABASE_URL` set to Postgres):

```bash
python scripts/migrate_sqlite_to_postgres.py --truncate --sqlite "D:/path/to/swastik_property/prisma/dev.db"
```

`--truncate` clears existing rows in the API database (use only when you intend to replace). Omit `--sqlite` to use the default path next to this repo (`../swastik_property/prisma/dev.db`).

## Setup

1. Create a virtual environment and install dependencies:

```bash
cd swastik_property_api
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

2. Copy `.env.example` to `.env` in **`swastik_property_api/`** (same folder as `app/` and `requirements.txt`).

3. **`DATABASE_URL`** and **`JWT_SECRET`** are required. On startup, `app/config.py` calls **`load_dotenv()`** so your `.env` is merged into the process environment (existing real env vars are not overwritten). In production, set **`LOAD_DOTENV=false`** and inject variables in Docker/K8s instead of using a file.

4. Set **`DATABASE_URL`**. Supabase’s dashboard often shows **`postgresql://...`** (no driver in the scheme). This app rewrites that to **`postgresql+asyncpg://`** so you do not need `psycopg2`. Example:

`postgresql+asyncpg://postgres.[PROJECT-REF]:[PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres?ssl=require`

5. **`AUTO_CREATE_TABLES`** (default `true`): on each application startup, SQLAlchemy runs **`create_all()`** so all tables exist. Set to `false` if you manage schema only with **Alembic** (recommended for production once you add migrations).

**Note:** Defaults in `Settings` only apply when a variable is **missing** from the environment. They do not override values from `.env` or from the host.

### Troubleshooting: `getaddrinfo failed` / Windows 11003

The database **hostname** could not be resolved. Common fixes:

1. **Copy the URI again** from Supabase → **Project Settings → Database** (use **Session pooler** or **Direct** URI as documented there). Ensure the host looks like `db.<project-ref>.supabase.co` or `...pooler.supabase.com`, not a placeholder.
2. **URL-encode the password** if it contains `@`, `#`, `:`, or spaces (`@` → `%40`, `#` → `%23`).
3. **One line in `.env`**: no unquoted line breaks inside `DATABASE_URL=...`.
4. **Network**: VPN/DNS/offline can block resolution — try `ping` on the host part (without credentials).

The app logs `Database host=...` on startup from your URL (password redacted in SQLAlchemy logs). If that line shows a wrong host, fix `.env`.

## Starting the server

**Option A — scripts (recommended)**

- Windows: `.\scripts\start.ps1` from `swastik_property_api`
- Linux/macOS: `./scripts/start.sh` (after `chmod +x`)

Scripts set `PYTHONPATH` to the project root and bind `0.0.0.0`. Override port with `PORT=9000`.

**Option B — manual**

From `swastik_property_api`:

```bash
set PYTHONPATH=.
set DATABASE_URL=postgresql+asyncpg://...
set JWT_SECRET=your-secret
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

OpenAPI docs: **http://127.0.0.1:8000/docs**

## Database URL and environment switching

- Settings are loaded from **`.env`** in **`swastik_property_api/`** (path is resolved from `app/config.py`, so it works even if your shell’s current directory differs).
- `DATABASE_URL` is read when the **async engine** is first created. **Changing the env file or deployment env requires restarting the Python process** (or container) so a new connection pool is built.
- For **tests** only, you can call `reload_settings()` in `app/config.py` to clear the settings cache and the cached engine; production should always **restart** the service.

## Frontend changes (when you use this API)

The Next.js app does **not** need path changes after moving the API here. When you wire the UI to this backend:

1. Set a public base URL, e.g. `NEXT_PUBLIC_API_URL=https://api.yourdomain.com`.
2. Point `fetch` / React Query to that host instead of relative `/api/...`.
3. Use **`Authorization: Bearer <token>`** from `POST /api/auth/login` (or keep NextAuth and proxy to this API).

## API overview

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/health` | — | Liveness |
| POST | `/api/auth/register` | — | Register (BUYER / SELLER) |
| POST | `/api/auth/login` | — | `{ access_token, user }` |
| GET | `/api/properties` | — | List / filter |
| POST | `/api/properties` | Seller JWT | Create (`images` = URLs) |
| GET | `/api/properties/{id}` | — | Detail |
| PUT / DELETE | `/api/properties/{id}` | JWT | Seller (own) or Admin |
| GET | `/api/enquiries` | Admin JWT | List |
| POST | `/api/enquiries` | Buyer JWT | Create |
| PUT | `/api/enquiries/{id}` | Admin JWT | Update status |
| GET | `/api/users` | Admin JWT | List users |
| PUT | `/api/users/{id}` | Admin JWT | Toggle `active` |
| POST | `/api/upload/image` | JWT | Multipart → Cloudinary `{ url }` |

## Images

1. `POST /api/upload/image` with `multipart/form-data` field `file`.
2. Or upload from the browser to Cloudinary and pass URLs into `POST /api/properties`.

## Cloudinary

Set `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` in `.env`.
