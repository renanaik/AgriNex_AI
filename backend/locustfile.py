"""
Locust Load Testing Suite for AgriNex FastAPI Endpoints.

Usage (headless smoke benchmark):
  locust -f backend/locustfile.py --host=http://127.0.0.1:8000 \
         --headless -u 10 -r 2 -t 20s

Interactive web UI:
  locust -f backend/locustfile.py --host=http://127.0.0.1:8000
"""

import random
import uuid
from locust import HttpUser, between, task


class AgriNexUser(HttpUser):
    wait_time = between(0.4, 1.2)

    def on_start(self):
        self.email = f"locust_{uuid.uuid4().hex[:10]}@example.com"
        self.password = "LocustTest123!"
        self.headers = {}
        self.farm_id = None

        signup_res = self.client.post(
            "/api/auth/signup",
            json={
                "email": self.email,
                "password": self.password,
                "full_name": "Locust Benchmark User",
                "language_preference": "en",
            },
            name="/api/auth/signup",
        )
        signup_body = signup_res.json() if signup_res.ok else {}
        token = signup_body.get("token") or signup_body.get("access_token")

        if not token:
            login_res = self.client.post(
                "/api/auth/login",
                json={"email": self.email, "password": self.password},
                name="/api/auth/login",
            )
            login_body = login_res.json() if login_res.ok else {}
            token = login_body.get("token") or login_body.get("access_token")
        else:
            # Also exercise login path once per user warmup
            self.client.post(
                "/api/auth/login",
                json={"email": self.email, "password": self.password},
                name="/api/auth/login",
            )

        if token:
            self.headers = {"Authorization": f"Bearer {token}"}
            farm_res = self.client.post(
                "/api/farms",
                headers=self.headers,
                json={
                    "farm_name": "Load Test Farm",
                    "field_name": "Plot A",
                    "location": "Anand, Gujarat",
                    "area": 3.0,
                    "soil_type": "Alluvial",
                },
                name="/api/farms [create]",
            )
            if farm_res.status_code in (200, 201):
                self.farm_id = farm_res.json().get("id")

    @task(3)
    def read_dashboard_endpoints(self):
        if not self.headers:
            return
        self.client.get("/api/farms", headers=self.headers, name="/api/farms [list]")
        self.client.get("/api/soil-tests/stats", headers=self.headers, name="/api/soil-tests/stats")

    @task(3)
    def predict_nutrient_deficiency(self):
        if not self.headers:
            return
        self.client.post(
            "/api/soil-tests/predict-deficiency",
            headers=self.headers,
            json={
                "nitrogen": round(random.uniform(35.0, 160.0), 1),
                "phosphorus": round(random.uniform(10.0, 55.0), 1),
                "potassium": round(random.uniform(60.0, 220.0), 1),
                "ph": round(random.uniform(5.2, 8.2), 2),
                "organic_matter": round(random.uniform(0.5, 2.5), 2),
                "moisture": round(random.uniform(12.0, 40.0), 1),
            },
            name="/api/soil-tests/predict-deficiency",
        )

    @task(2)
    def compute_fertilizer_plan(self):
        if not self.headers:
            return
        self.client.post(
            "/api/advisory/fertilizer-plan",
            headers=self.headers,
            json={
                "farm_id": self.farm_id,
                "crop_name": random.choice(["Wheat (ઘઉં)", "Cotton (કપાસ)", "Groundnut (મગફળી)"]),
                "area_acres": 3.0,
                "nitrogen": round(random.uniform(40.0, 140.0), 1),
                "phosphorus": round(random.uniform(12.0, 45.0), 1),
                "potassium": round(random.uniform(75.0, 200.0), 1),
                "ph": round(random.uniform(5.6, 8.0), 2),
                "organic_matter": 1.1,
            },
            name="/api/advisory/fertilizer-plan",
        )

    @task(2)
    def soil_history_and_degradation_trends(self):
        if not self.headers or not self.farm_id:
            return
        self.client.get(
            f"/api/farms/{self.farm_id}/history",
            headers=self.headers,
            name="/api/farms/{id}/history",
        )

    @task(1)
    def hybrid_fusion_predict_tabular(self):
        if not self.headers:
            return
        self.client.post(
            "/api/fusion/predict",
            headers=self.headers,
            json={
                "inline_soil_test": {
                    "nitrogen": 58.0,
                    "phosphorus": 19.0,
                    "potassium": 115.0,
                    "ph": 6.4,
                    "organic_matter": 0.9,
                    "moisture": 20.0,
                },
                "include_explainability": False,
            },
            name="/api/fusion/predict",
        )
