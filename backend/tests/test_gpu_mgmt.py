"""gpu_mgmt client (format of 2026-11-26, 0050tech): results carry file urls, not base64; a connection error or 5xx
while polling asks about the same job again (never a second POST); only 404 job.not_found sends it again; 503
job.files_unavailable at POST is retried once; done without files is a failure. Then the render worker end to end:
input pictures go with the job, the PNG is downloaded, a same-name .json record is written next to it, and the
picture is registered through the admin API. gpu_mgmt is faked: no GPU, nothing costs money."""
import json
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from main import api
from provider import gpu_mgmt

client = TestClient(api)
BASE = "http://gpu.test"


def resp(code, body=None, content=None):
    req = httpx.Request("GET", BASE)
    if content is not None:
        return httpx.Response(code, content=content, request=req)
    return httpx.Response(code, json=body if body is not None else {}, request=req)


@pytest.fixture
def gm(monkeypatch):
    """A scripted gpu_mgmt: posts / gets answer from the lists, in order; every call is recorded."""
    monkeypatch.setenv("GPU_MGMT_URL", BASE)
    monkeypatch.setenv("GPU_MGMT_KEY", "k")
    monkeypatch.setattr(gpu_mgmt.time, "sleep", lambda s: None)     # no real waiting
    s = {"posts": [], "gets": [], "post_answers": [], "get_answers": []}

    def post(url, json=None, headers=None, timeout=None):
        s["posts"].append(json)
        return s["post_answers"].pop(0)

    def get(url, params=None, headers=None, timeout=None):
        s["gets"].append(url)
        a = s["get_answers"].pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(gpu_mgmt.httpx, "post", post)
    monkeypatch.setattr(gpu_mgmt.httpx, "get", get)
    return s


DONE = {"status": "done", "output": {"files": [{"filename": "a.png", "url": "/jobs/J1/files/a.png"}], "exec_ms": 5}}


def test_unreachable_mid_job_asks_again_never_resends(gm):
    gm["post_answers"] = [resp(201, {"id": "J1", "status": "queued"})]
    gm["get_answers"] = [httpx.ConnectError("down"), resp(502), resp(200, {"status": "running"}), resp(200, DONE)]
    out = gpu_mgmt.run("comfyui_image", {"workflow": {}}, 60, gpu_id="ai-02/0")
    assert len(gm["posts"]) == 1 and gm["posts"][0]["gpu_id"] == "ai-02/0"   # sent once, pinned
    assert gm["gets"] == [f"{BASE}/jobs/J1"] * 4                     # always the same job
    assert out["job_id"] == "J1" and out["files"][0]["url"] == "/jobs/J1/files/a.png"


def test_lost_id_is_the_only_resend(gm):
    gm["post_answers"] = [resp(201, {"id": "J0"}), resp(201, {"id": "J1"})]
    gm["get_answers"] = [resp(404, {"detail": {"code": "job.not_found"}}), resp(200, DONE)]
    assert gpu_mgmt.run("comfyui_image", {}, 60)["job_id"] == "J1"
    assert len(gm["posts"]) == 2 and gm["gets"] == [f"{BASE}/jobs/J0", f"{BASE}/jobs/J1"]


def test_files_unavailable_post_retried_once(gm):
    gm["post_answers"] = [resp(503, {"detail": {"code": "job.files_unavailable"}}), resp(201, {"id": "J1"})]
    gm["get_answers"] = [resp(200, DONE)]
    assert gpu_mgmt.run("comfyui_image", {}, 60)["job_id"] == "J1" and len(gm["posts"]) == 2


def test_other_4xx_and_empty_files_fail(gm):
    gm["post_answers"] = [resp(400, {"detail": {"code": "job.bad_images"}})]
    with pytest.raises(gpu_mgmt.GpuUnavailable) as e:
        gpu_mgmt.run("comfyui_image", {}, 60)
    assert e.value.reason == "failed" and "job.bad_images" in str(e.value)
    gm["post_answers"] = [resp(201, {"id": "J1"})]
    gm["get_answers"] = [resp(200, {"status": "done", "output": {"files": []}})]
    with pytest.raises(gpu_mgmt.GpuUnavailable) as e:
        gpu_mgmt.run("comfyui_image", {}, 60)
    assert e.value.reason == "bad_answer"


def test_fetch(gm):
    gm["get_answers"] = [resp(200, content=b"PNGDATA"), resp(404, {"detail": {"code": "job.file_gone"}})]
    assert gpu_mgmt.fetch("/jobs/J1/files/a.png") == b"PNGDATA"
    with pytest.raises(gpu_mgmt.GpuUnavailable) as e:
        gpu_mgmt.fetch("/jobs/J1/files/a.png")
    assert e.value.reason == "failed"
    with pytest.raises(gpu_mgmt.GpuUnavailable):
        gpu_mgmt.fetch("https://elsewhere/x.png")                    # only gpu_mgmt's own links


def test_worker_end_to_end(players, admin_h, tmp_path, monkeypatch):
    from worker import render
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))
    monkeypatch.setenv("MEDIA_STORAGE", "local")
    h, _ = players()
    mid = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"][0]["maid_id"]
    src = tmp_path / "src.png"
    src.write_bytes(b"\x89PNG-src")
    sent = {}

    def run(kind, payload, wait_s, gpu_id=None):
        sent.update(payload)
        return {"files": [{"filename": "x.png", "mime": "image/png", "bytes": 9, "machine": "ai-02",
                           "url": "/jobs/G1/files/x.png"}], "exec_ms": 7, "job_id": "G1"}
    monkeypatch.setattr(render.gpu_mgmt, "run", run)
    monkeypatch.setattr(render.gpu_mgmt, "fetch", lambda url: b"\x89PNG-out-" + url.encode())
    monkeypatch.setattr(render.httpx, "post", lambda url, headers=None, json=None, timeout=None:
                        client.post(url.split("4800", 1)[1], headers=admin_h, json=json))   # to this test's API
    monkeypatch.setenv("ADMIN_KEY", admin_h["X-Admin-Key"])
    job = {"id": str(uuid.uuid4()), "kind": "outfit", "maid_id": mid, "src": str(src), "ref": None, "prompt": "p"}
    render.run_one(job)

    name = f"outfit_{job['id']}_src.png"
    assert sent["images"] == {name: "iVBORy1zcmM="}                  # the picture went with the job (base64)
    p = tmp_path / "maids" / mid / f"outfit_{job['id']}.png"
    assert p.read_bytes() == b"\x89PNG-out-/jobs/G1/files/x.png"     # downloaded by its url
    rec = json.loads(p.with_suffix(".json").read_text())
    assert rec["maid_id"] == mid and rec["render_job_id"] == job["id"] and rec["gpu_job_id"] == "G1"
    assert rec["gpu"]["machine"] == "ai-02" and rec["seed"] and rec["template"] == "outfit_edit"
    a = [x for x in client.get("/api/v1/admin/assets", params={"maid_id": mid}, headers=admin_h).json()
         if x["path"] == str(p)][0]
    assert a["status"] == "pending" and a["gpu_job_id"] == "G1" and a["seed"] == rec["seed"]   # read back from the DB


def test_worker_outfit_gets_25d_pass(players, admin_h, tmp_path, monkeypatch):
    """Owner rule: every Qwen-Image-Edit result gets the 2.5D pass (Anima + LoRA img2img, denoise 0.55, RMBG, ai-02/2)."""
    from worker import render
    monkeypatch.setenv("ASSET_ROOT", str(tmp_path))
    monkeypatch.setenv("MEDIA_STORAGE", "local")
    monkeypatch.setenv("ADMIN_KEY", admin_h["X-Admin-Key"])
    h, _ = players()
    mid = client.get("/api/v1/maid/candidates", headers=h).json()["candidates"][0]["maid_id"]
    src = tmp_path / "src.png"
    src.write_bytes(b"\x89PNG-src")
    calls = []

    def run(kind, payload, wait_s, gpu_id=None):
        calls.append((kind, gpu_id, payload))
        n = len(calls)
        return {"files": [{"filename": f"f{n}.png", "machine": "ai-02", "url": f"/jobs/G{n}/files/f{n}.png"}], "job_id": f"G{n}"}
    monkeypatch.setattr(render.gpu_mgmt, "run", run)
    monkeypatch.setattr(render.gpu_mgmt, "fetch", lambda url: b"PNG:" + url.encode())
    monkeypatch.setattr(render.httpx, "post", lambda url, headers=None, json=None, timeout=None:
                        client.post(url.split("4800", 1)[1], headers=admin_h, json=json))
    job = {"id": str(uuid.uuid4()), "kind": "outfit", "maid_id": mid, "src": str(src), "ref": None, "prompt": "edit it",
           "pass_prompt": "mymaid25d, 1girl, red hair, navy dress", "pass_negative": "lowres"}
    render.run_one(job)

    assert [(k, gpu) for k, gpu, _ in calls] == [("comfyui_edit", "ai-02/0"), ("comfyui_anima", "ai-02/2")]
    g = calls[1][2]["workflow"]
    assert "7" not in g and g["8"]["inputs"]["latent_image"] == ["21", 0] and g["8"]["inputs"]["denoise"] == 0.55
    assert g["4"]["inputs"]["lora_name"] == "mymaid25d_anima_c_e3.safetensors"           # the 2.5D LoRA
    assert g["5"]["inputs"]["text"] == job["pass_prompt"] and g["6"]["inputs"]["text"].startswith("lowres, flat color")
    assert g["30"]["class_type"] == "RMBG" and g["10"]["inputs"]["images"] == ["30", 0]
    en = g["20"]["inputs"]["image"]
    assert calls[1][2]["images"] == {en: "UE5HOi9qb2JzL0cxL2ZpbGVzL2YxLnBuZw=="}            # the edit result went in
    p = tmp_path / "maids" / mid / f"outfit_{job['id']}.png"
    assert p.read_bytes() == b"PNG:/jobs/G2/files/f2.png"                                  # the 2.5D picture is kept
    rec = json.loads(p.with_suffix(".json").read_text())
    assert [x["step"] for x in rec["steps"]] == ["edit", "style_25d"] and rec["gpu_job_id"] == "G2"
    a = [x for x in client.get("/api/v1/admin/assets", params={"maid_id": mid}, headers=admin_h).json()
         if x["path"] == str(p)][0]
    assert a["model"].endswith("+style_25d") and a["gpu_job_id"] == "G2"
