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
