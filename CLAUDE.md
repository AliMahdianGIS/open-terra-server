# CLAUDE.md

Guidance for Claude Code when working in this repository.

## Project

Open Terra Server is a self-hostable platform for publishing city-scale 3D layers (OBJ, glTF, 3D Tiles, SLPK) as 3D Tiles and I3S. Read these before planning work:

- [project-scope.md](project-scope.md): what v1 includes and excludes.
- [implementation-plan.md](implementation-plan.md): phases and tasks. Task IDs like `P1.7` are used in commits and issues.

Current state: early Phase 1 (convert formats to 3D Tiles). There is a Django API with `/api/health/`, `/api/map-config/` and `/api/crs/?q=` (describes a typed CRS), a React + CesiumJS globe, and `apps.conversion` with a `convert` management command for OBJ → 3D Tiles (Obj2Tiles, path from `OBJ2TILES_PATH`). The browser uploads a zip of OBJ or Rhino .3dm files (3DM is turned into OBJ first by `apps.conversion.rhino`, with rhino3dm) through tusd (resumable, pause/resume; Django checks each new upload in tusd's pre-create hook at `/api/uploads/tus-hook/`), then `POST /api/layers/` takes the finished upload's ID (or a zip sent directly) and returns `202` with a `Job`; a Celery worker (Redis broker) extracts it safely, converts it and adds a `Layer` (files under `LAYERS_DIR`). `/api/jobs/` reports progress and `DELETE /api/jobs/{id}/` cancels. The map has an upload panel, and the layers panel shows running jobs. Nothing else is built yet.

## Scope discipline

- Build only what is asked. Don't add plan items that weren't requested, such as Docker, auth or PostGIS models.
- Follow the stack decisions in the plan's "Guiding decisions" table. Don't swap libraries without asking.
- Use the `ponytail` skill for every task: the smallest change that fully solves it, and short replies.

## Worldwide data, never one sample

The system must work for city data from anywhere. Never hard-code a CRS, units, axis order, vertical datum, file layout or attribute structure. Never design, default or test around one dataset (for example New York City). Tests that touch geodata must cover a varied set of datasets.

## Layout

| Path | Contents |
|---|---|
| `backend/` | Django + DRF API. `config/` holds settings and URLs; all apps live in `apps/` (e.g. `apps/core/`, `apps/conversion/`), registered as `apps.<name>` |
| `frontend/` | React + Vite + TypeScript app with CesiumJS |
| `tools/geometry/` | Node.js glTF toolkit (TypeScript, glTF-Transform), CLI `otgeo`. Node runs `src/cli.ts` directly (type stripping, Node 22.18+); the conversion calls `otgeo normals` after Obj2Tiles |
| `docker-compose.yaml` | Dev-only Redis and tusd. The full stack (P2.4) is not built yet |
| `docs/` | Project docs, such as the reference test corpus ([test-corpus.md](docs/test-corpus.md)) |

Planned folder that doesn't exist yet: `docker/`.

## Commands

The backend uses **uv only**. Don't add `requirements.txt` files or use bare `pip`.

```sh
# backend (run in backend/)
uv sync                            # install, dev tools included
uv add <pkg> / uv add --dev <pkg>  # add a dependency; updates pyproject.toml and uv.lock
uv run python manage.py runserver  # serves http://127.0.0.1:8000 (0.0.0.0:8000 on Linux, for tusd's container)
uv run celery -A config worker -l info  # converts uploads; needs Redis (--pool=solo on Windows)
uv run pytest                      # tests
uv run ruff check .                # lint
uv run ruff format .               # format

# Redis and tusd (run in the repo root): docker-compose.yaml, dev only.
# tusd mounts backend/data/uploads (= TUS_UPLOAD_DIR) and calls Django's hook at host.docker.internal,
# so ALLOWED_HOSTS must include host.docker.internal.
docker compose up -d               # start in the background; `docker compose down` stops them

# geometry toolkit (run in tools/geometry/); conversions need it installed and node on PATH
npm install
npm run check                      # type check
node src/cli.ts normals <folder>   # add normals to every .glb below a folder

# frontend (run in frontend/)
npm install
npm run dev                        # serves http://127.0.0.1:5173; forwards /api to :8000, /files to tusd :1080
npm run build                      # type check + production build
```

Before reporting backend work as done, run `uv run pytest` and `uv run ruff check .`. Before reporting frontend work as done, run `npm run build`.

## Conventions

- **Backend settings** come from environment variables via django-environ (`backend/.env`; see `.env.example`). Never hard-code secrets or tokens.
- **Database:** SQLite is the default until PostGIS arrives in P2.1. Don't write SQLite-specific code.
- **API:** DRF views get `extend_schema` annotations so the OpenAPI schema at `/api/schema/` stays accurate. The frontend will generate its API types from that schema.
- **Python:** target 3.12+, type hints on functions, Ruff rules from `pyproject.toml` (line length 100).
- **Frontend:** strict TypeScript, function components and hooks. Cesium's static files are copied by `vite-plugin-static-copy` and found through `CESIUM_BASE_URL`; keep that setup when touching `vite.config.ts`.
- **Frontend structure** (in `frontend/src/`): `main.tsx` sets up providers (React Query, router); `routes.tsx` holds the router (React Router v7, `createBrowserRouter`); `pages/` has route pages (`Layout`, `HomePage`, `ErrorPage`); `components/` has one component per file, grouped by feature in folders (`upload/`, `layers/`, `map/`, `layout/`), with shared ones such as `FormField` at the top level, plus shadcn's `ui/`; `hooks/` has one React Query hook per resource (`useLayers`, `useAddLayer`, ...), grouped in `layers/`, `jobs/` and `map/`; `services/api-client.ts` holds the axios instance and a generic `APIClient<T>`, and other services sit beside it; `entities/` holds API types, one interface per file, in the same `layers/`, `jobs/` and `map/` groups; `store.ts` holds the zustand store for shared client state (such as the Cesium viewer). Components are arrow functions with a default export. Server data goes through React Query hooks, never raw `fetch` in components.
- **Frontend styling:** Tailwind CSS v4 (via `@tailwindcss/vite`) and shadcn/ui (Radix base, `components.json`). Add components with `npx shadcn@latest add <name>`; they land in `src/components/ui/`. Import app code with the `@/` alias (`src/`). The app uses a single light theme; theme tokens live in `src/index.css`. Style with utility classes, not new hand-written CSS.
- **No dark colours:** UI surfaces (backgrounds, headers, bars, panels) stay light, in the app and in the Django admin. Dark tones are for text only.
- **Django admin styling:** `backend/templates/admin/base_site.html` sets the admin's CSS variables from the theme tokens in `frontend/src/index.css`; keep the two in step. Its Poppins font is copied from `@fontsource/poppins` into `backend/static/fonts/poppins/`. Dark mode and the theme switch are turned off.
- **Map without a token:** the map must keep working with no Cesium Ion token, using OpenStreetMap imagery and no terrain.

## Gotchas

- **Use `127.0.0.1`, not `localhost`, in dev server and proxy config.** On this Windows machine, Node resolves `localhost` to IPv6 (`::1`) only, and browsers then get `ERR_CONNECTION_REFUSED`.
- **Editing files from PowerShell 5.1:** `Get-Content` / `Set-Content` corrupt UTF-8 text (the docs contain em dashes), and `-Encoding utf8` adds a BOM. Use the Edit and Write tools instead, or .NET `File.ReadAllText` / `WriteAllText` with a BOM-less `UTF8Encoding`.
- The platform is Windows. Both PowerShell and Git Bash are available.

## Git

- Work on feature branches (for example `feat/<task-id>-<topic>`). `main` is the PR target.
- Commit only when asked.
- Never commit `.env` files, `backend/db.sqlite3`, `.venv/` or `node_modules/`.
- Commit `backend/uv.lock`, `frontend/package-lock.json` and `tools/geometry/package-lock.json`.
