# Inventory API with Docker and CI/CD

A small REST service (Flask + SQLite) whose real purpose is the delivery pipeline around it:
every push is linted and tested, and every merge to `main` is built into a Docker image,
pushed to GitHub Container Registry (GHCR) and smoke-tested.

## What the pipeline does

```
push / pull request ──► lint (flake8) ──► unit tests (pytest)
                                              │ (main branch only)
                                              ▼
                       build image (multi-stage) ──► push to ghcr.io ──► run image, curl /health
```

- **Pull requests** run lint + tests only. Nothing is published from a PR.
- **Pushes to `main`** also build and publish `ghcr.io/<you>/<repo>:latest` and `:sha-<commit>`.
- The workflow uses the built-in `GITHUB_TOKEN`; there are no stored secrets.

## Run it

Locally:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q            # 9 tests
flake8 .             # lint
DB_PATH=./inventory.db gunicorn "inventory:create_app()"   # http://127.0.0.1:8000
```

With Docker:

```bash
docker compose up --build        # http://localhost:8000, data kept in a named volume
curl localhost:8000/health
curl -X POST localhost:8000/items -H 'Content-Type: application/json' \
     -d '{"name":"Router","quantity":5}'
curl localhost:8000/items
```

## API

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | liveness check, used by the Docker HEALTHCHECK and the CI smoke test |
| GET | `/items` | list items |
| POST | `/items` | `{"name": str, "quantity": int >= 0}`; 409 on duplicate name |
| PUT | `/items/<id>` | `{"quantity": int >= 0}` |
| DELETE | `/items/<id>` | 204, or 404 |

## Design choices worth explaining in an interview

- **Multi-stage Dockerfile.** Dependencies are installed in a build stage and only the
  virtualenv is copied into the final image, which keeps it small.
- **Non-root container user** (`uid 10001`) and a `/data` volume for the SQLite file.
- **`HEALTHCHECK`** in the image and a **smoke test** in CI, so a broken image fails the
  pipeline instead of being discovered in production.
- **Least-privilege workflow permissions:** `contents: read` by default, `packages: write`
  only on the publish job.
- **Publish gated to `main`** so pull requests from forks can never push images.
- **Layer and build cache** (`cache-from/to: type=gha`) to speed up repeat builds.

## How to put this on your GitHub (do this yourself)

```bash
git init && git add . && git commit -m "Initial commit"
git branch -M main
git remote add origin https://github.com/<your-username>/inventory-cicd.git
git push -u origin main
```

Then open the **Actions** tab, watch the run go green, and check **Packages** for the image.
Make one small change on a branch, open a pull request, and watch only lint + tests run.
That is the experience you will be asked about.

## Known limitations (be honest about these)

- SQLite means one writer at a time; a real deployment would use PostgreSQL.
- No authentication on the API.
- The pipeline builds and publishes an image but does not deploy it anywhere.
  A natural next step is deploying to a small VM or Kubernetes cluster.
