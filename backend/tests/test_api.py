"""Isolated end-to-end tests. No writes to shared runtime, credentials or weights."""
import json
import gzip
import io
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import nibabel as nib
import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydicom import FileDataset, FileMetaDataset
from pydicom.uid import CTImageStorage, ExplicitVRLittleEndian, generate_uid
from sqlalchemy import select

from backend import processing
from backend.db import Case, Login, Store, User
from backend.main import create_app


@pytest.fixture
def workspace(monkeypatch):
    for role in ["DOCTOR", "ADMIN"]:
        for key in ["USERNAME", "PASSWORD"]:
            monkeypatch.delenv(f"ARTERYLAB_{role}_{key}", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("ARTERYLAB_TOKEN_HOURS", raising=False)
    monkeypatch.setenv("ARTERYLAB_SEED_DEMO", "0")
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as name:
        monkeypatch.setenv("ARTERYLAB_RUNTIME", name)
        monkeypatch.setenv("ARTERYLAB_WEIGHTS", str(Path(name) / "weights"))
        yield Path(name)


@pytest.fixture
def client(workspace):
    with TestClient(create_app(), base_url="http://testserver/api/") as c:
        yield c


def ok(response):
    assert response.status_code == 200, response.text
    return response.json()


def login(c, username="doctor", password="ArteryDemo1!"):
    body = ok(c.post("login", json={"username": username, "password": password}))
    assert set(body["user"]) == {"id", "username", "role"}
    return {"Authorization": "Bearer " + body["token"]}


def admin(c):
    return login(c, "admin", "ArteryAdmin1!")


def error(response, status):
    assert response.status_code == status, response.text
    assert isinstance(response.json()["detail"], str)


def tube():
    x, y, z = np.indices((32, 32, 24))
    return np.where(((x - 14)**2 + (y - 16)**2 < 6) & (z > 1) & (z < 22), 380, -100).astype("<i2")


def nifti():
    return nib.Nifti1Image(tube(), np.diag([0.7, 0.7, 1.2, 1])).to_bytes()


def dicom():
    series = generate_uid()
    files = []
    for i, pixels in enumerate(tube().transpose(2, 1, 0)):
        meta = FileMetaDataset()
        meta.TransferSyntaxUID = ExplicitVRLittleEndian
        meta.MediaStorageSOPClassUID = CTImageStorage
        meta.MediaStorageSOPInstanceUID = generate_uid()
        ds = FileDataset(None, {}, file_meta=meta, preamble=bytes(128))
        ds.SeriesInstanceUID = series
        ds.Modality = "CT"
        ds.Rows, ds.Columns = pixels.shape
        ds.ImagePositionPatient = [0, 0, i * 1.2]
        ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
        ds.PixelSpacing = [.7, .7]
        ds.BitsAllocated = ds.BitsStored = 16
        ds.HighBit = 15
        ds.SamplesPerPixel = ds.PixelRepresentation = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        ds.PixelData = pixels.tobytes()
        buf = io.BytesIO()
        ds.save_as(buf, enforce_file_format=True)
        files.append(("files", ("slice.dcm", buf.getvalue())))
    return files[::-1]


def upload(c, headers, files=None):
    result = ok(c.post("cases", headers=headers, data={"name": "测试体模"},
                       files=files or [("files", ("input.nii", nifti()))]))
    assert not result["demo"] and result["status"] == "ready" and result["meta"] is None
    return "cases/" + result["id"]


def wait(c, h, path):
    limit = time.monotonic() + 30
    while time.monotonic() < limit:
        result = ok(c.get(path, headers=h))
        if result["status"] in ("done", "failed"):
            return result
        time.sleep(.03)
    pytest.fail("分析超时")


def run(c, h, path):
    result = ok(c.post(path + "/analyze", headers=h))
    assert result["status"] == "queued" and result["error"] is None
    return wait(c, h, path)


def test_bootstrap_once_and_demo(workspace, monkeypatch):
    monkeypatch.setenv("ARTERYLAB_SEED_DEMO", "1")
    monkeypatch.setenv("ARTERYLAB_DOCTOR_USERNAME", "testdoctor")
    monkeypatch.setenv("ARTERYLAB_DOCTOR_PASSWORD", "OnlyFirst1!")
    for i in range(2):
        with TestClient(create_app(), base_url="http://testserver/api/") as c:
            h = login(c, "testdoctor", "OnlyFirst1!")
            studies = ok(c.get("cases", headers=h))
            assert len(studies) == 1
            study = studies[0]
            if i == 0:
                initial = study["id"]
                monkeypatch.setenv("ARTERYLAB_DOCTOR_PASSWORD", "NeverReset1!")
            assert study["id"] == initial and study["demo"] and study["status"] == "done"
            meta = study["meta"]
            assert not meta["evaluated"] and meta["boxes"][0]["slice"] == meta["center"]
            path = "cases/" + initial
            assert ok(c.get("cases", headers=admin(c))) == []
            error(c.post(path + "/analyze", headers=h), 409)
            if i:
                extra = ok(c.post("demo", headers=h))
                assert extra["demo"] and extra["id"] != initial and extra["meta"]["boxes"]


def test_auth_user_audit(client, workspace):
    c = client
    error(c.get("cases"), 401)
    error(c.post("login", json={}), 422)
    error(c.post("login", json={"username": "doctor", "password": "wrong"}), 401)
    d, a = login(c), admin(c)
    error(c.post("demo", headers=a), 403)
    error(c.post("cases", headers=a), 403)
    assert ok(c.get("me", headers=d))["role"] == "doctor"
    for endpoint in ("users", "stats", "logs", "models"):
        error(c.get("admin/" + endpoint, headers=d), 403)
    body = {"username": "other", "role": "doctor", "password": "Another1!"}
    u = ok(c.post("admin/users", headers=a, json=body))
    assert u["active"] and "password" not in u
    error(c.post("admin/users", headers=a, json=body), 409)
    assert len(ok(c.get("admin/users", headers=a))) == 3
    other = login(c, "other", body["password"])
    path = "admin/users/" + str(u["id"])
    ok(c.patch(path, headers=a, json={"active": False}))
    error(c.get("me", headers=other), 401)
    error(c.post("login", json=body), 401)
    ok(c.patch(path, headers=a, json={"active": True}))
    error(c.get("me", headers=other), 401)
    me = ok(c.get("me", headers=a))
    error(c.patch(f"admin/users/{me['id']}", headers=a, json={"active": False}), 409)
    logs = ok(c.get("admin/logs", headers=a))
    assert "login.failed" in {e["action"] for e in logs} and body["password"] not in str(logs)
    with c.app.routes[0].app.state.store.session() as db:
        assert "ArteryDemo1!" not in db.scalar(select(User.password))
        assert all(t not in d["Authorization"] for t in db.scalars(select(Login.digest)))
    ok(c.post("logout", headers=d))
    error(c.get("me", headers=d), 401)


@pytest.mark.parametrize("kind", ["nii", "nii.gz", "dicom"])
def test_processing_unassessed_and_files(client, kind):
    c, d, a = client, login(client), admin(client)
    files = dicom() if kind == "dicom" else [
        ("files", ("test." + kind, gzip.compress(nifti()) if kind == "nii.gz" else nifti()))
    ]
    path = upload(c, d, files)
    study = run(c, d, path)
    assert study["status"] == "done" and study["progress"] == 100, study
    meta = study["meta"]
    assert meta["spacing"] == pytest.approx([.7, .7, 1.2])
    assert not meta["evaluated"] and not meta["boxes"] and meta["model"] is None
    assert meta["depth"] == 24 and "未评估" in study["stage"]
    for name in ("cpr.png", "slice_0.png", "mask_23.png"):
        response = c.get(path + "/files/" + name, headers=d)
        assert response.content.startswith(b"\x89PNG") and "no-store" in response.headers["cache-control"]
    mesh = ok(c.get(path + "/files/mesh.json", headers=d))
    assert all(mesh[k] and len(mesh[k]) % 3 == 0 for k in ("points", "faces", "line"))
    for name in ("slice_24.png", "input.nii", "other.png"):
        error(c.get(path + "/files/" + name, headers=d), 404)
    error(c.get(path + "/files/cpr.png"), 401)
    assert ok(c.get("cases", headers=a)) == []
    error(c.get(path, headers=a), 404)
    error(c.post(path + "/analyze", headers=a), 404)
    error(c.post(path + "/reports", headers=a, json={"content": "x"}), 404)
    error(c.get(path + "/files/mesh.json", headers=a), 404)


def test_reports_concurrent(client):
    c, d = client, login(client)
    path = upload(c, d)
    error(c.post(path + "/reports", headers=d, json={"content": " "}), 422)
    error(c.post(path + "/reports", headers=d, json={"content": "待处理"}), 409)
    assert run(c, d, path)["status"] == "done"
    def save(i):
        ok(c.post(path + "/reports", headers=d, json={"content": str(i)}))
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(save, range(8)))
    reports = ok(c.get(path, headers=d))["reports"]
    assert [r["version"] for r in reports] == list(range(8, 0, -1))
    assert len({r["content"] for r in reports}) == 8
    assert all(r["current"] for r in reports)
    assert not any(r["current"] for r in run(c, d, path)["reports"])


def test_errors_and_restart(client, workspace):
    c, d = client, login(client)
    for files in [[("files", ("bad.txt", b"input"))], [("files", ("a.nii", b""))],
                  [("files", ("a.nii", b"data")), ("files", ("b.nii", b"data"))]]:
        error(c.post("cases", headers=d, data={"name": "x"}, files=files), 422)
    path = upload(c, d, [("files", ("bad.nii", b"invalid"))])
    failed = run(c, d, path)
    assert failed["status"] == "failed" and failed["meta"] is None and failed["error"]
    store = Store()
    with store.session.begin() as db:
        db.get(Case, failed["id"]).status = "running"
    processing.Jobs(store).bootstrap()
    assert "中断" in ok(c.get(path, headers=d))["error"]
    store.engine.dispose()


def test_model_and_retry(client, workspace, monkeypatch):
    c, d, a = client, login(client), admin(client)
    folder = workspace / "weights"
    weights = folder / "local.pt"
    weights.write_bytes(b"fixture")
    (folder / "ignore.onnx").write_bytes(b"x")
    error(c.post("admin/models", headers=a, json={"name": "../local.pt"}), 400)
    assert ok(c.post("admin/models", headers=a, json={"name": "local.pt"})) == [
        {"name": "local.pt", "active": True}]
    path = upload(c, d)
    started, resume = threading.Event(), threading.Event()
    box = dict(slice=0, label="钙化", confidence=.7, x=.1, y=.1, w=.2, h=.3)
    def inference(output, target):
        assert target == weights and (output / "slice_0.png").exists()
        started.set()
        assert resume.wait(15)
        return [box]
    monkeypatch.setattr(processing, "predict", inference)
    weights.unlink()
    result = run(c, d, path)
    assert result["status"] == "failed" and not result["meta"] and "模型" in result["error"]
    assert ok(c.get("admin/stats", headers=a)) == {"cases": 1, "running": 0, "failed": 1}
    weights.write_bytes(b"fixture")
    ok(c.post(path + "/analyze", headers=d))
    try:
        assert started.wait(10)
        assert ok(c.get(path, headers=d))["progress"] == 95
        error(c.post(path + "/analyze", headers=d), 409)
        assert ok(c.get("admin/stats", headers=a))["running"] == 1
        ok(c.post("admin/models", headers=a, json={"name": None}))
    finally:
        resume.set()
    meta = wait(c, d, path)["meta"]
    assert meta["model"] == "local.pt" and meta["evaluated"] and meta["boxes"] == [box]
    assert not run(c, d, path)["meta"]["evaluated"]


def test_blender_reconstruction_uploaded_cta(client, monkeypatch):
    """Fresh NIfTI data -> analysis -> private, cached GLB (not a decorative asset)."""
    from backend.blender_models import blender_path
    c, d, a = client, login(client), admin(client)
    path = upload(c, d)
    error(c.post(path + '/model', headers=d), 409)
    error(c.post(path + '/model', headers=a), 404)
    assert run(c,d,path)['status'] == 'done'
    error(c.post(path + '/model'), 401)
    if not blender_path():
        pytest.skip('local Blender is not configured')
    response = c.post(path + '/model', headers=d)
    assert response.status_code == 200 and response.content[:4] == b'glTF'
    assert response.headers['content-type'] == 'model/gltf-binary'
    assert response.headers['cache-control'] == 'private, no-store'
    poster = c.get(path + '/files/reconstruction.png', headers=d)
    assert poster.status_code == 200 and poster.content.startswith(b'\x89PNG\r\n\x1a\n')
    assert poster.headers['cache-control'] == 'private, no-store'
    error(c.get(path + '/files/reconstruction.png', headers=a), 404)
    error(c.get(path + '/files/reconstruction.png'), 401)
    again = c.post(path + '/model', headers=d)
    assert again.content == response.content
    error(c.post(path + '/model', headers=a), 404)


def test_two_uploaded_volumes_have_their_own_glb_topology(client):
    """Blender must export the exact triangles for each analysis, not a common exhibit."""
    from backend.blender_models import blender_path
    if not blender_path():
        pytest.skip("local Blender is not configured")
    h = login(client)
    counts = []
    for r in [2.4, 4.1]:
        x, y, z = np.indices((52, 52, 38))
        lumen = (x-25-5*np.sin(z/8))**2+(y-25-3*np.cos(z/8))**2 < r*r
        hu = np.where(lumen & (z>1) & (z<36), 380, -100).astype("<i2")
        volume = nib.Nifti1Image(hu, np.diag([.65, .65, .9, 1])).to_bytes()
        path = upload(client, h, files=[("files", ("curved.nii", volume))])
        assert run(client,h,path)["status"] == "done"
        mesh = ok(client.get(path+"/files/mesh.json",headers=h))
        glb = client.post(path+"/model",headers=h).content
        assert glb[:4] == b'glTF'
        doc = json.loads(glb[20:20+int.from_bytes(glb[12:16],"little")])
        primitive = doc["meshes"][0]["primitives"][0]
        indices = doc["accessors"][primitive["indices"]]["count"]
        assert indices == len(mesh["faces"]) > 0
        counts.append(indices//3)
    print("Synthetic CTA triangle counts",counts)
    assert counts[0] != counts[1]


def test_blender_unavailable_retains_original_mesh(client, monkeypatch):
    c,d = client,login(client)
    path = upload(c,d)
    assert run(c,d,path)['status'] == 'done'
    monkeypatch.setenv('ARTERYLAB_BLENDER', 'unavailable-executable')
    error(c.post(path + '/model',headers=d),503)
    assert c.get(path + '/files/mesh.json',headers=d).status_code == 200


def test_companion_local_chat_and_boundary(client, monkeypatch):
    from backend import companion
    calls = []
    def fake(q, skill):
        calls.append((q, skill))
        return "加油，今天也好好学习。"
    monkeypatch.setattr(companion, "local_chat", fake)
    error(client.post("companion/chat", json={"question":"你好"}), 401)
    headers = login(client)
    reply = ok(client.post("companion/chat", headers=headers, json={"question":"给我一句鼓励","provider":"local","skill":"research"}))
    assert reply["answer"] == "加油，今天也好好学习。"
    assert "本机问答" in reply["source"] and "待核实" in reply["source"]
    assert calls == [("给我一句鼓励","research")]
    denied = ok(client.post("companion/chat", headers=headers, json={"question":"帮我诊断患者","provider":"local"}))
    assert "不能" in denied["answer"] and len(calls) == 1
    error(client.post("companion/chat",headers=headers,json={"question":"x"*501}),422)
    def unavailable(q, skill):
        raise TimeoutError()
    monkeypatch.setattr(companion, "local_chat", unavailable)
    fallback = ok(client.post("companion/chat", headers=headers, json={"question":"打个招呼","provider":"local"}))
    assert "内置指南" in fallback["source"]
