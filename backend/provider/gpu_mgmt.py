"""gpu_mgmt (the GPU scheduler shared by all projects): send a job of a kind, wait for its result.
GPU_MGMT_URL (on ai-02: http://127.0.0.1:8620) and GPU_MGMT_KEY (this project's client key) in envs/.env.dev.
Raises GpuUnavailable when the job fails, expires, or takes longer than wait_s: the caller tries next round.
Copied from yoii backend/provider/llm/gpu_mgmt.py (run only) plus chat() for the maid."""
from __future__ import annotations

import os
import time

import httpx


class config:  # 0050's helper.config.need, as yoii reads its settings (from the environment)
    @staticmethod
    def need(name: str) -> str:
        v = os.getenv(name)
        if not v:
            raise RuntimeError(f"{name} is not set (envs/.env.dev)")
        return v


# Why a call failed (GpuUnavailable.reason):
#   unreachable   gpu_mgmt could not be reached (not set up, connection error, 5xx)
#   timeout       a GPU took the job but no result came within wait_s
#   no_gpu        no GPU was free: the job was still queued at wait_s, or gpu_mgmt expired it in its queue
#   failed        gpu_mgmt ran the job and it failed (e.g. a NaN embedding), or gpu_mgmt refused it (4xx)
#   bad_answer    the answer was not what was asked for (not JSON)
class GpuUnavailable(Exception):
    def __init__(self, message: str, reason: str = "failed"):
        super().__init__(message)
        self.reason = reason                                       # one of the codes above


def run(kind: str, payload: dict, wait_s: float) -> dict:
    try:
        base, key = config.need("GPU_MGMT_URL").rstrip("/"), config.need("GPU_MGMT_KEY")
    except RuntimeError as e:                                      # not set up here: as good as unreachable
        raise GpuUnavailable(str(e), "unreachable") from e
    h = {"X-Api-Key": key}
    try:
        r = httpx.post(f"{base}/jobs", json={"kind": kind, "input": payload}, headers=h, timeout=30)
        r.raise_for_status()
        jid = r.json()["id"]
        status = r.json().get("status") or "queued"                # the last status seen: queued until a GPU takes it
        deadline = time.monotonic() + wait_s
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise GpuUnavailable(f"{kind}: no result in {wait_s:.0f} s (job {jid}, {status})",
                                     "no_gpu" if status == "queued" else "timeout")
            g = httpx.get(f"{base}/jobs/{jid}", params={"wait": min(left, 55)}, headers=h, timeout=70)
            g.raise_for_status()
            j = g.json()
            status = j["status"]
            if status == "done":
                return j["output"]
            if status == "expired":                                # gpu_mgmt: waited in its queue too long, no GPU free
                raise GpuUnavailable(f"{kind}: expired: {j.get('error')}", "no_gpu")
            if status == "failed":
                raise GpuUnavailable(f"{kind}: failed: {j.get('error')}", "failed")
    except httpx.HTTPStatusError as e:                             # 5xx: gpu_mgmt is down; 4xx: it refused the job
        code = e.response.status_code
        raise GpuUnavailable(f"gpu_mgmt: HTTP {code}", "unreachable" if code >= 500 else "failed") from e
    except httpx.HTTPError as e:                                   # connection refused, DNS, read timeout ...
        raise GpuUnavailable(f"gpu_mgmt: {type(e).__name__}", "unreachable") from e




def chat(kind: str, messages: list[dict], wait_s: float) -> str:
    """One chat answer (Ollama chat format through gpu_mgmt): the assistant's text."""
    out = run(kind, {"messages": messages}, wait_s)
    text = ((out.get("message") or {}).get("content") or "").strip()
    if not text:                                                     # an empty answer is useless to the player
        raise GpuUnavailable(f"{kind}: empty answer", "bad_answer")
    return text
