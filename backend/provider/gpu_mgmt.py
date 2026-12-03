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


def _code(r: httpx.Response) -> str:
    """gpu_mgmt's error code ({"detail": {"code"}}), or "" when the body is not that."""
    try:
        return ((r.json() or {}).get("detail") or {}).get("code") or ""
    except ValueError:                                               # not JSON
        return ""


def _post(base: str, h: dict, kind: str, payload: dict, gpu_id: str | None = None) -> dict:
    """Send the job; one more try on 503 job.files_unavailable (input pictures not copied to the other machine yet)."""
    for attempt in range(2):
        body = {"kind": kind, "input": payload, **({"gpu_id": gpu_id} if gpu_id else {})}   # gpu_id pins one card ("ai-02/0")
        r = httpx.post(f"{base}/jobs", json=body, headers=h,          # send the job (pictures inside, can be ~10 MB)
                       timeout=httpx.Timeout(30, read=180))           # connect 30 s; wait up to 180 s for gpu_mgmt to answer (11-29: 60 s ran out)
        if r.status_code == 503 and _code(r) == "job.files_unavailable" and attempt == 0:
            time.sleep(5)                                            # 0050tech: retry the POST
            continue
        r.raise_for_status()                                         # other 4xx/5xx: handled by the caller
        return r.json()                                              # {"id", "status", ...}
    raise AssertionError("unreachable")                              # the loop always returns or raises


def run(kind: str, payload: dict, wait_s: float, gpu_id: str | None = None) -> dict:
    """Send one job and wait for it (output + "job_id"). While polling, a connection error or 5xx means: ask again
    about the same job, never send it twice. Only 404 job.not_found (gpu_mgmt switched databases and lost the id)
    sends it again (0050tech 2026-11-26)."""
    try:
        base, key = config.need("GPU_MGMT_URL").rstrip("/"), config.need("GPU_MGMT_KEY")
    except RuntimeError as e:                                      # not set up here: as good as unreachable
        raise GpuUnavailable(str(e), "unreachable") from e
    h = {"X-Api-Key": key}
    try:
        j = _post(base, h, kind, payload, gpu_id)                    # the job
        jid = j["id"]
        status = j.get("status") or "queued"                         # the last status seen: queued until a GPU takes it
        deadline = time.monotonic() + wait_s
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise GpuUnavailable(f"{kind}: no result in {wait_s:.0f} s (job {jid}, {status})",
                                     "no_gpu" if status == "queued" else "timeout")
            try:
                g = httpx.get(f"{base}/jobs/{jid}", params={"wait": min(left, 55)}, headers=h, timeout=70)
                g.raise_for_status()                                 # 4xx/5xx raise here
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404 and _code(e.response) == "job.not_found":   # id lost by gpu_mgmt
                    j = _post(base, h, kind, payload, gpu_id)        # the only case to send it again
                    jid, status = j["id"], j.get("status") or "queued"
                    continue
                if e.response.status_code < 500:
                    raise                                            # other 4xx: a real refusal, handled below
                time.sleep(min(5, max(deadline - time.monotonic(), 0)))   # 5xx: short pause, still inside wait_s
                continue                                             # GET the same job again
            except httpx.TransportError:                             # connection refused, read timeout ...
                time.sleep(min(5, max(deadline - time.monotonic(), 0)))
                continue                                             # GET the same job again; never resend it
            j = g.json()
            status = j["status"]
            if status == "done":
                out = j.get("output") or {}
                if "files" in out and not out["files"]:              # 0050tech: done without files is a failure
                    raise GpuUnavailable(f"{kind}: done but no file (job {jid})", "bad_answer")
                return {**out, "job_id": jid}                        # the gpu_mgmt job id goes with the result
            if status == "expired":                                # gpu_mgmt: waited in its queue too long, no GPU free
                raise GpuUnavailable(f"{kind}: expired: {j.get('error')}", "no_gpu")
            if status == "failed":
                raise GpuUnavailable(f"{kind}: failed: {j.get('error')}", "failed")
    except httpx.HTTPStatusError as e:                             # POST 5xx: gpu_mgmt is down; 4xx: it refused the job
        code = e.response.status_code
        raise GpuUnavailable(f"gpu_mgmt: HTTP {code} {_code(e.response)}".strip(),
                             "unreachable" if code >= 500 else "failed") from e
    except httpx.HTTPError as e:                                   # POST: connection refused, DNS, timeout ...
        raise GpuUnavailable(f"gpu_mgmt: {type(e).__name__}", "unreachable") from e


def fetch(url: str) -> bytes:
    """One result file of a job: GET <GPU_MGMT_URL><url> (url as in output.files[].url) with the same key; raw bytes.
    gpu_mgmt returns files this way since 2026-11-26 (no more base64 in the result)."""
    try:
        base, key = config.need("GPU_MGMT_URL").rstrip("/"), config.need("GPU_MGMT_KEY")   # same settings as run()
    except RuntimeError as e:                                      # not set up here
        raise GpuUnavailable(str(e), "unreachable") from e
    if not url.startswith("/jobs/"):                               # only gpu_mgmt's own file links
        raise GpuUnavailable("gpu_mgmt: bad file url", "bad_answer")
    try:
        r = httpx.get(f"{base}{url}", headers={"X-Api-Key": key}, timeout=120)   # the file itself
        r.raise_for_status()                                       # 404 job.file_gone, 5xx down
        return r.content                                           # e.g. the PNG
    except httpx.HTTPStatusError as e:
        code = e.response.status_code
        raise GpuUnavailable(f"gpu_mgmt file: HTTP {code}", "unreachable" if code >= 500 else "failed") from e
    except httpx.HTTPError as e:                                   # connection refused, timeout ...
        raise GpuUnavailable(f"gpu_mgmt file: {type(e).__name__}", "unreachable") from e


def chat(kind: str, messages: list[dict], wait_s: float) -> str:
    """One chat answer (Ollama chat format through gpu_mgmt): the assistant's text."""
    out = run(kind, {"messages": messages}, wait_s)
    text = ((out.get("message") or {}).get("content") or "").strip()
    if not text:                                                     # an empty answer is useless to the player
        raise GpuUnavailable(f"{kind}: empty answer", "bad_answer")
    return text


def status(limit: int = 100) -> dict:
    """The whole GPU picture (owner 12-01, GPU status page): GET <GPU_MGMT_URL>/status — hosts, every card with the
    job(s) it runs, the queue in dispatch order (first `limit`), counts. Read only; every client's jobs (codes only)."""
    try:
        base, key = config.need("GPU_MGMT_URL").rstrip("/"), config.need("GPU_MGMT_KEY")   # same settings as run()
        r = httpx.get(f"{base}/status", params={"limit": limit}, headers={"X-Api-Key": key}, timeout=15)
        r.raise_for_status()
        return r.json()
    except RuntimeError as e:                                      # not set up here
        raise GpuUnavailable(str(e), "unreachable") from e
    except httpx.HTTPStatusError as e:
        raise GpuUnavailable(f"gpu_mgmt status: HTTP {e.response.status_code}", "unreachable") from e
    except httpx.HTTPError as e:                                   # connection refused, timeout ...
        raise GpuUnavailable(f"gpu_mgmt status: {type(e).__name__}", "unreachable") from e
