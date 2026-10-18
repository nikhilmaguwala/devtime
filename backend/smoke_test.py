import base64
import time
import uuid

from fastapi.testclient import TestClient

from app.main import app

email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
with TestClient(app) as c:
    tok = c.post("/auth/register", json={"email": email, "password": "pw12345678"}).json()["token"]
    H = {"Authorization": f"Bearer {tok}"}
    key = c.post("/keys", headers=H).json()["key"]
    basic = {"Authorization": "Basic " + base64.b64encode(key.encode()).decode()}
    t = time.time() - 600
    hbs = [{"entity": "a.py", "time": t + i * 60, "project": "demo", "language": "Python"} for i in range(5)]
    r = c.post("/api/v1/users/current/heartbeats.bulk", json=hbs, headers=basic)
    print("bulk", r.status_code)
    r = c.post("/api/v1/users/current/heartbeats.bulk", json=hbs, headers=basic)
    print("dedup", r.status_code)
    print(c.get("/stats/summary", headers=H).json())
