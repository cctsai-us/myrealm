"""Meshy API, read only (owner 11-29: the meshy folder pulls the latest Meshy inventory when opened). Lists the tasks of
every kind (GET, no credits) and downloads their files. Paths and fields from docs.meshy.ai (checked 11-29):
base https://api.meshy.ai, header Authorization: Bearer <MESHY_API_KEY>, every list a bare JSON array, newest first
with sort_by=-created_at, page_size max 100. The key comes from the environment (envs/.env.dev via env_run.py);
errors carry the exception type only, never the key or a URL."""
from __future__ import annotations

import os

import httpx

BASE = "https://api.meshy.ai"
LISTS = {                                                            # task kind -> list path (docs.meshy.ai)
    "image": "/openapi/v1/text-to-image",                            # returns text-to-image AND image-to-image tasks
    "text-to-3d": "/openapi/v2/text-to-3d",                          # v2; preview and refine stages
    "image-to-3d": "/openapi/v1/image-to-3d",
    "multi-image-to-3d": "/openapi/v1/multi-image-to-3d",
    "remesh": "/openapi/v1/remesh",
    "retexture": "/openapi/v1/retexture",
    "rig": "/openapi/v1/rigging",                                    # files under result.*
    "animate": "/openapi/v1/animations",                             # files under result.*
}
PAGE = 100                                                           # max page_size of the docs


class MeshyError(Exception):
    """A Meshy call failed; the message is the exception type or the HTTP status only."""


def _key() -> str:
    k = os.environ.get("MESHY_API_KEY", "")
    if not k:
        raise MeshyError("MESHY_API_KEY missing")
    return k


def tasks(kind: str, page: int) -> list[dict]:
    """One page (1-based) of one kind's tasks, newest first."""
    try:
        r = httpx.get(BASE + LISTS[kind], params={"page_num": page, "page_size": PAGE, "sort_by": "-created_at"},
                      headers={"Authorization": f"Bearer {_key()}"}, timeout=30)
    except httpx.HTTPError as e:
        raise MeshyError(type(e).__name__) from e
    if r.status_code != 200:
        raise MeshyError(f"HTTP {r.status_code}")
    d = r.json()
    return d if isinstance(d, list) else []


def download(url: str) -> bytes:
    """One result file (Meshy's signed asset URL, no key needed)."""
    try:
        r = httpx.get(url, timeout=120, follow_redirects=True)
    except httpx.HTTPError as e:
        raise MeshyError(type(e).__name__) from e
    if r.status_code != 200:
        raise MeshyError(f"HTTP {r.status_code}")
    return r.content


def create_image_to_image(model: str, prompt: str, refs: list[str], aspect: str, remove_background: bool) -> str:
    """POST /openapi/v1/image-to-image (costs credits: owner-approved calls only). refs: 1-5 URLs or data URIs.
    Returns the task id (response field "result")."""
    body = {"ai_model": model, "prompt": prompt, "reference_image_urls": refs, "aspect_ratio": aspect,
            "remove_background": remove_background}
    try:
        r = httpx.post(BASE + "/openapi/v1/image-to-image", json=body, headers={"Authorization": f"Bearer {_key()}"}, timeout=60)
    except httpx.HTTPError as e:
        raise MeshyError(type(e).__name__) from e
    if r.status_code not in (200, 201, 202):
        raise MeshyError(f"HTTP {r.status_code}")
    return r.json()["result"]


def image_task(task_id: str) -> dict:
    """GET /openapi/v1/image-to-image/:id: status, progress, image_urls when SUCCEEDED."""
    try:
        r = httpx.get(f"{BASE}/openapi/v1/image-to-image/{task_id}", headers={"Authorization": f"Bearer {_key()}"}, timeout=30)
    except httpx.HTTPError as e:
        raise MeshyError(type(e).__name__) from e
    if r.status_code != 200:
        raise MeshyError(f"HTTP {r.status_code}")
    return r.json()


def create_text_to_3d(body: dict) -> str:
    """POST /openapi/v2/text-to-3d (owner 12-05: custom buildings; costs credits: owner-approved calls only).
    body = the docs' fields (prompt, ai_model, should_texture, texture_model, target_formats …). Returns the task id
    (v2 answers the task object, field "id"; the legacy form answers {"result": id})."""
    try:
        r = httpx.post(BASE + "/openapi/v2/text-to-3d", json=body, headers={"Authorization": f"Bearer {_key()}"}, timeout=60)
    except httpx.HTTPError as e:
        raise MeshyError(type(e).__name__) from e
    if r.status_code not in (200, 201, 202):
        raise MeshyError(f"HTTP {r.status_code}")
    d = r.json()
    return d.get("id") or d["result"]


def task(task_id: str) -> dict:
    """GET /openapi/v2/tasks/{id} (any v2 task): status PENDING / IN_PROGRESS / SUCCEEDED / FAILED, progress,
    output.model_urls / output.thumbnail_url when SUCCEEDED, task_error when FAILED."""
    try:
        r = httpx.get(f"{BASE}/openapi/v2/tasks/{task_id}", headers={"Authorization": f"Bearer {_key()}"}, timeout=30)
    except httpx.HTTPError as e:
        raise MeshyError(type(e).__name__) from e
    if r.status_code != 200:
        raise MeshyError(f"HTTP {r.status_code}")
    return r.json()
