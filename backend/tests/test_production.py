"""Production deployment guards tested only against an isolated synthetic store."""
import secrets

import pytest
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.security import LoginThrottle, claim_runtime, strong_password
from backend.tests.test_api import workspace, login, admin, nifti, upload, run


def set_production(monkeypatch):
    monkeypatch.setenv("ARTERYLAB_MODE", "production")
    monkeypatch.delenv("ARTERYLAB_SEED_DEMO", raising=False)
    monkeypatch.delenv("ARTERYLAB_ENABLE_CUSTOM_PROVIDER", raising=False)


def credentials(monkeypatch):
    pairs = {}
    for role, name in [("admin", "test_operator"), ("doctor", "test_reader")]:
        password = secrets.token_urlsafe(28)
        prefix = f"ARTERYLAB_{role.upper()}"
        monkeypatch.setenv(prefix + "_USERNAME", name)
        monkeypatch.setenv(prefix + "_PASSWORD", password)
        pairs[role] = (name, password)
    return pairs


def test_production_refuses_missing_default_credentials(workspace, monkeypatch):
    set_production(monkeypatch)
    with pytest.raises(RuntimeError, match="生产首次初始化"):
        with TestClient(create_app()):
            pass
    monkeypatch.setenv("ARTERYLAB_DOCTOR_USERNAME", "doctor")
    monkeypatch.setenv("ARTERYLAB_DOCTOR_PASSWORD", "ArteryDemo1!")
    monkeypatch.setenv("ARTERYLAB_ADMIN_USERNAME", "admin")
    monkeypatch.setenv("ARTERYLAB_ADMIN_PASSWORD", "ArteryAdmin1!")
    with pytest.raises(RuntimeError, match="生产首次初始化"):
        with TestClient(create_app()):
            pass


def test_production_fails_on_migrated_local_demo_passwords(workspace, monkeypatch):
    monkeypatch.setenv("ARTERYLAB_MODE", "development")
    with TestClient(create_app(), base_url="http://testserver/api/") as app:
        assert login(app)
    # Existing accounts must not silently become public or be reset by env.
    set_production(monkeypatch)
    credentials(monkeypatch)
    with pytest.raises(RuntimeError, match="公开演示密码"):
        with TestClient(create_app()):
            pass


def test_production_clean_auth_private_defaults(workspace, monkeypatch):
    set_production(monkeypatch)
    pairs = credentials(monkeypatch)
    with TestClient(create_app(), base_url="http://testserver/api/") as c:
        assert c.get("healthz").json() == {"status": "ok"}
        assert c.get("docs").status_code == c.get("openapi.json").status_code == 404
        assert c.get("cases").status_code == 401
        h = login(c, *pairs["doctor"])
        a = login(c, *pairs["admin"])
        assert c.get("cases", headers=h).json() == []
        assert c.post("login", json={"username": "doctor", "password": "ArteryDemo1!"}).status_code == 401
        weak = c.post("admin/users", json={"username":"public", "password":"ArteryDemo1!", "role":"doctor"}, headers=a)
        assert weak.status_code == 422
        other_password=secrets.token_urlsafe(24)
        good = c.post("admin/users", json={"username":"another_reader", "password":other_password, "role":"doctor"}, headers=a)
        assert good.status_code == 200
        other=login(c,"another_reader",other_password)
        # Oversized declared requests cannot consume the full multipart spool.
        oversized=c.post("cases",headers={**h,"Content-Length":str((1<<30)+(2<<20)+1)},
                         data={"name":"synthetic"},files=[("files",("synthetic.nii",b"x"))])
        assert oversized.status_code==413
        case=upload(c,h,[("files",("synthetic.nii",nifti()))])
        assert run(c,h,case)["status"]=="done"
        for denied in (other,a):
            assert c.get("cases",headers=denied).json()==[]
            assert c.get(case,headers=denied).status_code==404
            assert c.get(case+"/files/slice_0.png",headers=denied).status_code==404
            assert c.post(case+"/reports",headers=denied,json={"content":"test"}).status_code==404
            assert c.post(case+"/model",headers=denied).status_code==404
        # Readiness stays safe without authentication; case list does not.
        assert c.get("healthz").headers.get("cache-control") == "private, no-store"
        # Custom provider opt-in alone is insufficient in production.
        def forbidden(*args):
            pytest.fail("external provider was invoked while server disabled")
        from backend import companion
        monkeypatch.setattr(companion, "custom_chat", forbidden)
        answer=c.post("companion/chat", headers=h, json={
            "question":"给一句鼓励的话", "provider":"custom", "consent":True,
            "custom":{"endpoint":"https://api.example.com/v1","model":"test","key":"fake-test-value"}})
        assert answer.status_code == 200 and "服务器未启用" in answer.json()["answer"]
        # Even after explicit operator opt-in, identifier-containing free text
        # is held locally, and no patient context is automatically attached.
        monkeypatch.setenv("ARTERYLAB_ENABLE_CUSTOM_PROVIDER","1")
        answer=c.post("companion/chat",headers=h,json={
            "question":"Patient DOB 1990-01-01; give a generic note", "provider":"custom","consent":True,
            "custom":{"endpoint":"https://api.example.com/v1","model":"test","key":"fake-test-value"}})
        assert answer.status_code==200 and answer.json()["source"]=="隐私提示"
        # Per-IP login cap applies ahead of username lookup and password hashing.
        statuses=[c.post("login", json={"username":"unknown","password":"wrong"}).status_code for _ in range(22)]
        assert 429 in statuses and set(statuses) <= {401,429}
        assert c.get("cases",headers=h).status_code == 200


def test_production_existing_unique_accounts_are_not_reset(workspace, monkeypatch):
    set_production(monkeypatch)
    pairs=credentials(monkeypatch)
    with TestClient(create_app(), base_url="http://testserver/api/") as c:
        assert login(c,*pairs["doctor"])
    credentials(monkeypatch)
    with TestClient(create_app(), base_url="http://testserver/api/") as c:
        assert login(c,*pairs["doctor"])


def test_production_lock_and_limiter(tmp_path):
    lease = claim_runtime(tmp_path)
    try:
        with pytest.raises(RuntimeError, match="占用"):
            claim_runtime(tmp_path)
    finally:
        lease.close()
    claim_runtime(tmp_path).close()

    ticks=[0.]
    rate=LoginThrottle(per_ip=2,global_limit=4,window=10,capacity=2,clock=lambda:ticks[0])
    for _ in range(2):
        rate.acquire("ip-a")
    with pytest.raises(Exception) as limited:
        rate.acquire("ip-a")
    assert limited.value.status_code==429
    rate.acquire("ip-b");rate.acquire("ip-c")
    assert len(rate.addresses)<=2
    with pytest.raises(Exception):
        rate.acquire("ip-d")
    ticks[0]=11
    rate.acquire("ip-a")
    assert not strong_password("ArteryAdmin1!","admin")
