# AgriNex Performance & Load Testing Guide

**Locust Script:** `backend/locustfile.py`

## How to Run Locally

1. Start PostgreSQL and the FastAPI server:
   ```bash
   PYTHONPATH=backend backend/venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000
   ```
2. Run a headless smoke load test:
   ```bash
   backend/venv/bin/locust -f backend/locustfile.py \
     --host=http://127.0.0.1:8000 \
     --headless -u 10 -r 2 -t 30s --only-summary
   ```
3. Or open Locust's live web UI:
   ```bash
   backend/venv/bin/locust -f backend/locustfile.py --host=http://127.0.0.1:8000
   ```

---

## Measured Local Smoke Benchmark (2026-12-07)

- **Configuration:** `5` concurrent simulated users, spawn rate `2/s`, `12s` duration, single local `uvicorn` worker connected to local PostgreSQL (`macOS arm64`).
- **Total Requests:** `107` | **Failures:** `0` (`0.00%`) | **Aggregated Throughput:** `9.24 req/s` | **Median Latency:** `7 ms` (`p95`: `170 ms`)

| Endpoint | Reqs | Fails | Avg (ms) | Median (ms) | p95 (ms) |
|---|---:|---:|---:|---:|---:|
| `GET /api/soil-tests/stats` | 23 | 0 | 4 | 5 | 6 |
| `GET /api/farms` | 23 | 0 | 5 | 6 | 8 |
| `POST /api/farms` | 5 | 0 | 5 | 4 | 8 |
| `GET /api/farms/{id}/history` | 11 | 0 | 7 | 8 | 10 |
| `POST /api/advisory/fertilizer-plan` | 15 | 0 | 7 | 7 | 19 |
| `POST /api/soil-tests/predict-deficiency` | 13 | 0 | 9 | 8 | 21 |
| `POST /api/fusion/predict` | 7 | 0 | 11 | 11 | 17 |
| `POST /api/auth/login` | 5 | 0 | 172 | 170 | 170 |
| `POST /api/auth/signup` | 5 | 0 | 196 | 200 | 200 |

**Notes:**
- `signup`/`login` latency (`~170-200 ms`) reflects synchronous `bcrypt` password hashing overhead, which protects credential security.
- Production deployments behind Nginx/cloud load balancers should configure multiple `uvicorn` / `gunicorn` workers (`--workers 2..4`) matching available CPU cores, especially for image upload/Grad-CAM inference concurrency.
