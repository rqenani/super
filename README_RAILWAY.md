# Pa Merak – Deploy to Railway (Docker)

This repo contains a **FastAPI** backend in `backend/`. We added a `Dockerfile` so you can deploy to **Railway** quickly.

## One-time setup
1. Create a new empty GitHub repo and push these files (including the `backend/` folder).
2. On Railway:
   - Click **New Project → Deploy from GitHub** and select your repo.
   - Railway will detect the **Dockerfile**.
   - Set environment variables under **Variables**:
     - `ADMIN_PASSWORD` – password for the default admin user `rubin`.
     - `JWT_SECRET` – a long random string.
     - *(optional)* `DATABASE_URL` –
       - Leave **unset** to use local SQLite inside the container (good for quick tests).
       - Or set a **Postgres** connection string from a Railway Postgres plugin.
3. Deploy. Railway will build the image and start the app.

## Default port
Railway injects `$PORT`. Our Dockerfile starts `uvicorn main:app --port $PORT`. Locally you can run:
```bash
docker build -t pa-merak .
docker run -p 8080:8080 --env PORT=8080 --env ADMIN_PASSWORD=changeme --env JWT_SECRET=dev pa-merak
```

## API quick-check
- Health: `GET /api/health`
- Swagger: `/docs`
- Public articles: `/api/articles?status=published`
- Demo login: `POST /api/auth/login` with JSON `{"username":"rubin","password":"<ADMIN_PASSWORD>"}`

## Notes
- The app stores data in SQLite by default (`pa_merak.db` inside the container). For production, attach a Railway **Postgres** and set `DATABASE_URL` accordingly (e.g. `postgresql+psycopg://...`). The code already supports non-SQLite engines.
- Templates are under `backend/templates/`, and static files mount from `backend/static/` if you add that folder.
