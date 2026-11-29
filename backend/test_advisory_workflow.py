"""
Comprehensive tests for the Unified AI Soil Health & Crop Advisory feature.
Tests:
1. Combined image + soil test advisory generation & PostgreSQL persistence.
2. Sensitivity to NPK, pH, organic matter, and moisture changes.
3. Contextual soil class synthesis (e.g., Black Soil + low N warning, Laterite + acidic pH).
4. Missing readings handling (never invented).
5. Cross-farm mismatch blocking (400) and cross-user isolation (404).
6. Persistence across backend restarts (two sequential uvicorn servers).
"""

import os
import time
import uuid
import subprocess
import httpx
from sqlalchemy import text

from database import engine, Base
from advisory_engine import generate_combined_advisory

Base.metadata.create_all(bind=engine)


def test_advisory_engine_sensitivity():
    farm = {"farm_name": "Test Farm", "field_name": "North", "location": "Gujarat", "area": 3.0, "soil_type": "Laterite"}
    real_img = "/Users/rena/Downloads/Laterite soil.jpeg"

    # Case 1: Laterite real image + Acidic, N-deficient, low-OM, dry soil
    adv1 = generate_combined_advisory(
        farm=farm,
        image_path=real_img,
        predicted_soil_type="Laterite_Soil",
        confidence=97.34,
        soil_test={"nitrogen": 40.0, "phosphorus": 12.0, "potassium": 95.0, "ph": 5.2, "organic_matter": 0.6, "moisture": 12.0},
        season="Kharif",
        irrigation_available="No",
    )
    r1 = adv1["report_data"]
    assert r1["image_observations"]["image_analyzed"] is True
    assert adv1["overall_status"] == "Critical"
    codes1 = {p["code"] for p in r1["identified_problems"]}
    assert "nitrogen_deficiency" in codes1
    assert "phosphorus_deficiency" in codes1
    assert "acidic_soil" in codes1
    assert "low_organic_matter" in codes1
    # Check Laterite + acidic pH synthesis
    assert any("iron-rich soil" in s.lower() or "laterite" in s.lower() for s in r1["combined_assessment"]["cross_source_synthesis"])
    # Paddy (High water) must NOT be High suitability when irrigation="No"
    paddy1 = [c for c in r1["recommended_crops"]["crops"] if "Paddy" in c["crop_name"]]
    if paddy1:
        assert paddy1[0]["suitability"] != "High"

    # Case 2: Same farm, Optimal NPK & neutral pH, missing OM & moisture
    adv2 = generate_combined_advisory(
        farm=farm,
        image_path=real_img,
        predicted_soil_type="Black_Soil",
        confidence=85.0,
        soil_test={"nitrogen": 180.0, "phosphorus": 38.0, "potassium": 180.0, "ph": 6.8, "organic_matter": None, "moisture": None},
        season="Kharif",
        irrigation_available="Yes",
    )
    r2 = adv2["report_data"]
    # With optimal chemical readings and coarse/cracked visual texture on Laterite image, status is Healthy or Moderate
    assert adv2["overall_status"] in ("Healthy", "Moderate")
    assert r2["soil_test_interpretation"]["parameters"]["organic_matter"]["status"] == "Not provided"
    assert r2["soil_test_interpretation"]["parameters"]["moisture"]["status"] == "Not provided"
    assert "Organic Matter (%)" in r2["soil_test_interpretation"]["missing_parameters"]

    # Case 3: Black Soil + Low Nitrogen -> must warn dark colour != high fertility
    adv3 = generate_combined_advisory(
        farm=farm,
        image_path=None,
        predicted_soil_type="Black_Soil",
        confidence=90.0,
        soil_test={"nitrogen": 45.0, "phosphorus": 30.0, "potassium": 150.0, "ph": 7.0, "organic_matter": 0.9, "moisture": 25.0},
    )
    r3 = adv3["report_data"]
    assert any("does not guarantee" in s.lower() for s in r3["combined_assessment"]["cross_source_synthesis"])
    print("[Unit] Advisory engine sensitivity, missing readings, and cross-source rules PASSED.")


def start_uvicorn(port: int):
    env = os.environ.copy()
    env["PYTHONPATH"] = "backend"
    proc = subprocess.Popen(
        ["venv/bin/uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd="backend",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    base = f"http://127.0.0.1:{port}"
    for _ in range(40):
        try:
            r = httpx.get(f"{base}/docs", timeout=1.0)
            if r.status_code == 200:
                return proc
        except Exception:
            pass
        time.sleep(0.5)
    proc.kill()
    raise RuntimeError("Uvicorn failed to start")


def test_e2e_advisory_persistence_and_security():
    port = 8021
    base = f"http://127.0.0.1:{port}"
    proc = start_uvicorn(port)
    uid = uuid.uuid4().hex[:8]
    email1 = f"adv_f1_{uid}@example.com"
    email2 = f"adv_f2_{uid}@example.com"
    pw = "StrongPass123!"
    user1_id = user2_id = None

    try:
        # Register & login Farmer 1 and Farmer 2
        httpx.post(f"{base}/api/auth/signup", json={"full_name": "Farmer One", "email": email1, "password": pw})
        r1 = httpx.post(f"{base}/api/auth/login", json={"email": email1, "password": pw})
        assert r1.status_code == 200
        tok1 = r1.json().get("access_token") or r1.json().get("token")
        user1_id = r1.json()["user"]["id"]
        h1 = {"Authorization": f"Bearer {tok1}"}

        httpx.post(f"{base}/api/auth/signup", json={"full_name": "Farmer Two", "email": email2, "password": pw})
        r2 = httpx.post(f"{base}/api/auth/login", json={"email": email2, "password": pw})
        assert r2.status_code == 200
        tok2 = r2.json().get("access_token") or r2.json().get("token")
        user2_id = r2.json()["user"]["id"]
        h2 = {"Authorization": f"Bearer {tok2}"}

        # Create Farm 1A and Farm 1B for Farmer 1
        f1a = httpx.post(f"{base}/api/farms", json={"farm_name": "Farm 1A", "location": "Anand", "soil_type": "Laterite"}, headers=h1).json()["id"]
        f1b = httpx.post(f"{base}/api/farms", json={"farm_name": "Farm 1B", "location": "Kutch", "soil_type": "Arid"}, headers=h1).json()["id"]

        # Upload real Laterite image to Farm 1A
        with open("/Users/rena/Downloads/Laterite soil.jpeg", "rb") as fp:
            up = httpx.post(f"{base}/api/images/upload", data={"farm_id": str(f1a)}, files={"file": ("Laterite soil.jpeg", fp, "image/jpeg")}, headers=h1, timeout=30.0)
        assert up.status_code == 201
        img_id = up.json()["id"]

        # Create soil test on Farm 1B (different farm!)
        st_1b = httpx.post(f"{base}/api/soil-tests", json={"farm_id": f1b, "nitrogen": 150, "phosphorus": 35, "potassium": 150, "ph": 7.0}, headers=h1).json()["id"]

        # Attempt to mix Farm 1A image with Farm 1B soil test -> MUST fail with 400
        bad_mix = httpx.post(
            f"{base}/api/advisory/generate",
            json={"farm_id": f1a, "soil_image_id": img_id, "soil_test_id": st_1b},
            headers=h1,
        )
        assert bad_mix.status_code == 400, f"Expected 400 for cross-farm mix, got {bad_mix.status_code}"

        # Generate valid combined advisory on Farm 1A with inline soil test
        gen = httpx.post(
            f"{base}/api/advisory/generate",
            json={
                "farm_id": f1a,
                "soil_image_id": img_id,
                "inline_soil_test": {"nitrogen": 45, "phosphorus": 14, "potassium": 90, "ph": 5.4, "organic_matter": 0.8, "moisture": 14},
                "save_inline_soil_test": True,
                "season": "Kharif",
                "irrigation_available": "Limited",
            },
            headers=h1,
            timeout=30.0,
        )
        assert gen.status_code == 201, f"Advisory generate failed: {gen.text}"
        adv = gen.json()
        adv_id = adv["id"]
        assert adv["farm_id"] == f1a
        assert adv["soil_image_id"] == img_id
        assert adv["soil_test_id"] is not None
        assert adv["model_version"] == "1.0.0-colab"
        assert len(adv["report_data"]["recommended_crops"]["crops"]) >= 1
        assert len(adv["report_data"]["soil_improvement_plan"]) >= 1

        # Farmer 2 cannot read or delete Farmer 1's advisory
        assert httpx.get(f"{base}/api/advisory/{adv_id}", headers=h2).status_code == 404
        assert httpx.delete(f"{base}/api/advisory/{adv_id}", headers=h2).status_code == 404
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    # Restart backend and verify persistence
    proc2 = start_uvicorn(port)
    try:
        r1_re = httpx.post(f"{base}/api/auth/login", json={"email": email1, "password": pw})
        tok1_re = r1_re.json().get("access_token") or r1_re.json().get("token")
        h1_re = {"Authorization": f"Bearer {tok1_re}"}

        lst = httpx.get(f"{base}/api/advisory", headers=h1_re)
        assert lst.status_code == 200
        assert any(a["id"] == adv_id for a in lst.json()), "Persisted advisory missing after restart!"

        got = httpx.get(f"{base}/api/advisory/{adv_id}", headers=h1_re)
        assert got.status_code == 200
        assert got.json()["report_data"]["soil_overview"]["ai_predicted_soil_type"] == "Laterite Soil"

        # Cleanup test records
        httpx.delete(f"{base}/api/advisory/{adv_id}", headers=h1_re)
        httpx.delete(f"{base}/api/images/{img_id}", headers=h1_re)
        httpx.delete(f"{base}/api/farms/{f1a}", headers=h1_re)
        httpx.delete(f"{base}/api/farms/{f1b}", headers=h1_re)
        with engine.begin() as conn:
            if user1_id:
                conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user1_id})
            if user2_id:
                conn.execute(text("DELETE FROM users WHERE id = :id"), {"id": user2_id})
        print("[E2E] Combined advisory persistence, cross-farm protection, and isolation PASSED.")
    finally:
        proc2.terminate()
        proc2.wait(timeout=5)


if __name__ == "__main__":
    test_advisory_engine_sensitivity()
    test_e2e_advisory_persistence_and_security()
