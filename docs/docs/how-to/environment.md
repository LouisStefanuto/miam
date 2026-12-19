# Environment

All configuration lives in **a single `.env` file at the root of the repository**, shared by Docker Compose, the backend and the frontend. The committed [`.env.template`](https://github.com/LouisStefanuto/miam/blob/main/.env.template) lists every variable with comments. Copy it and fill in the values:

```bash
cp .env.template .env     # or: make env
```

`.env` is git-ignored: never commit it. On Portainer, set the same variables in **Stacks > your stack > Environment variables** instead.

Docker Compose is always launched with an explicit pointer to this file:

```bash
docker compose --env-file .env up -d
```

`make start`, `make stop`, `make clean` and `make db-dump` already do this.

## Variables

| Variable | Purpose |
| --- | --- |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Credentials used by the Postgres container at first boot. `POSTGRES_PASSWORD` is required; the user and database default to `postgres` / `recipes`. Docker Compose builds the backend's `DATABASE_URL` from them. Use a hex password (`openssl rand -hex 24`): characters such as `@` or `/` would break the connection URL |
| `DATABASE_URL` *(optional)* | Only for running the backend **outside Docker** (see [Local development](local.md)): SQLAlchemy connection string pointing to `localhost`. Ignored by Docker Compose |
| `JWT_SECRET_KEY` | HMAC secret used to sign app JWTs. **Generate a random string** for anything beyond local development |
| `GOOGLE_CLIENT_ID` | Google OAuth client ID — see [Google Sign-In](#google-sign-in) below. Shared by the backend and the frontend (Compose passes it to both as `VITE_GOOGLE_CLIENT_ID` for the frontend), so there is only one value to set |
| `CORS_ORIGINS` *(optional)* | Comma-free Python-list-style list of allowed origins. Defaults to `["http://localhost", "http://localhost:3000"]`. **Must be overridden** for non-local deployments |

Generate a strong JWT secret:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

!!! note "How each part reads the file"

    - **Docker Compose** reads `.env` through `--env-file` and injects only the variables each service needs (the frontend never sees `JWT_SECRET_KEY`).
    - **Backend run manually** (`uv run ...` from `backend/`) loads `../.env`.
    - **Frontend run manually** (`npm run dev` from `frontend/`) loads `GOOGLE_CLIENT_ID` from `../.env` through `vite.config.ts`.
    - The frontend image generates `window.__RUNTIME_CONFIG__` at container startup (see `frontend/docker-entrypoint.sh`), so a single pre-built image can be re-used across environments.
    - `VITE_API_BASE_URL` *(optional, frontend)* defaults to `/api` (nginx proxies `/api` to the backend). Override it only when serving the frontend and backend on **different origins**.

## Google Sign-In

Authentication is delegated to Google (see [Authentication](../concepts/auth.md) for the full flow). You need an OAuth Client ID before the app will let you log in.

1. Open the [Google Cloud Console](https://console.cloud.google.com) and create (or pick) a project.
2. Go to **Google Auth Platform > Clients**, click **Create Client**, and choose **Web application**.
3. Under **Authorized JavaScript origins**, add **every** URL the frontend will be served from:

    | Environment | Origins to add |
    | --- | --- |
    | Local Docker | `http://localhost:3000` |
    | Local manual (Vite dev server) | `http://localhost:5173` |
    | Staging | `https://staging.your-domain.com` |
    | Production | `https://your-domain.com` |

    !!! warning "HTTPS in non-local deployments"

        Google refuses non-`localhost` origins served over plain HTTP. Any deployed environment **must** use HTTPS — the app's JWT cookie is also marked `secure=True`, so it will not be sent over an unencrypted connection either way.

4. Copy the generated **Client ID** and paste it into `.env`:

    ```env
    GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
    ```

5. While the app is in **Testing** mode in Google Auth Platform, add each user's email under **Audience > Test users** — otherwise Google will refuse to issue a token. Once you publish the app, this restriction lifts.

Next:

- [Run locally](local.md) on your machine, or
- [Deploy to a remote server](production.md).
