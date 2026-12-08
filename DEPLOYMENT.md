# AgriNex Cloud & Docker Deployment Guide

This guide documents how to deploy **AgriNex** cleanly using Docker Compose or cloud container services (AWS ECS/EC2, Render, Railway, or Fly.io) with managed PostgreSQL and S3 storage.

> **Important:** Live cloud deployment requires your own hosting credentials (`DATABASE_URL`, strong `JWT_SECRET`, `AWS_S3_BUCKET`/IAM credentials if using S3, and `SARVAM_API_KEY` if enabling voice output). Deployment manifests are prepared and syntax-verified locally, not pushed to external cloud infrastructure without your credentials.

---

## 1. Security & Environment Requirements

1. **`ENVIRONMENT=production`** enables strict boot-time security checks in `backend/config.py`:
   - Boot aborts if `JWT_SECRET` is unset, uses an example placeholder, or is `< 32` characters.
   - Generate a production key:
     ```bash
     python3 -c "import secrets; print(secrets.token_urlsafe(48))"
     ```
2. **`ALLOWED_ORIGINS`**: Set to your HTTPS frontend domain(s), comma-separated (e.g., `https://agrinex.yourdomain.com`).
3. **`ALLOW_QUERY_TOKEN_AUTH=false`**: Recommended in production because the React frontend loads images via `Authorization: Bearer` headers (`AuthenticatedImage.jsx`).
4. **`SARVAM_API_KEY`**: Backend-only environment variable. Leave empty if voice synthesis is not provisioned (`POST /api/advisory/tts` safely returns HTTP `503` without breaking reports).

---

## 2. Database Initialization (PostgreSQL)

- Application tables (`users`, `farms`, `soil_images`, `soil_analyses`, `soil_tests`, `soil_advisories`) are created automatically on FastAPI startup via `Base.metadata.create_all(bind=engine)` inside `backend/main.py`.
- For production managed PostgreSQL (e.g., RDS / Cloud SQL / Neon):
  - Supply `DATABASE_URL=postgresql://<user>:<password>@<host>:5432/<db>?sslmode=require`.
  - Ensure PostgreSQL extensions/permissions allow `CREATE TABLE` on first boot or run migrations ahead of rollout.

---

## 3. Storage Configuration (`local` vs `s3`)

- **Single-node Docker (`STORAGE_BACKEND=local`):** Mount persistent volumes on `/app/uploads` and `/app/processed` (configured in `docker-compose.yml`).
- **Multi-instance Cloud (`STORAGE_BACKEND=s3`):**
  1. Create a private S3 bucket (Block All Public Access = **ON**, default SSE-S3 `AES256`).
  2. Set `STORAGE_BACKEND=s3`, `AWS_S3_BUCKET=<bucket-name>`, `AWS_REGION=<region>`, `S3_PRESIGN_EXPIRY_SECONDS=300`.
  3. Attach an IAM role (or pass `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`) granting `s3:PutObject`, `s3:GetObject`, `s3:HeadObject`, and `s3:DeleteObject` scoped to `arn:aws:s3:::<bucket-name>/agrinex/*`.
  4. Existing local file paths stored in `SoilImage` continue resolving transparently without forced migration.

---

## 4. Docker Compose Launch Steps

```bash
# 1. Prepare environment file
cp .env.production.example .env.production
# Edit .env.production with real POSTGRES_PASSWORD, JWT_SECRET, ALLOWED_ORIGINS, and optional API keys

# 2. Build & start PostgreSQL, FastAPI backend, and Nginx SPA frontend
docker compose --env-file .env.production up -d --build

# 3. Verify health
curl -fsS http://localhost/health
```

- **Nginx routing (`nginx.conf`):** Serves the built Vite React SPA on port `80` with React Router `try_files` fallback, keeps `/sw.js` and `/manifest.webmanifest` uncached for PWA updates, and proxies `/api/*` directly to `backend:8000`.

---

## 5. Troubleshooting

- **`RuntimeError: In production, JWT_SECRET must be explicitly set...`** — Check `.env.production` or container env vars; `JWT_SECRET` must be `>= 32` characters and not a default placeholder.
- **CORS error in browser** — Ensure your frontend origin (exact scheme + host + port) is included in `ALLOWED_ORIGINS`.
- **`503` on `/api/advisory/tts`** — Expected when `SARVAM_API_KEY` is blank; set a valid Sarvam subscription key and restart backend.
- **`PWA` not updating after deploy** — Clear site data / unregister old SW once or hard-reload (`nginx.conf` serves `/sw.js` with `no-store`).
