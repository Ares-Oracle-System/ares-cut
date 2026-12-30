"""Opt-in shot planning via OpenAI-compatible Chat Completions. Never renders."""

import http.client
import json
import os
import re
import subprocess
from typing import NamedTuple
from urllib.parse import urlsplit

from .media import FPS, probe
from .plan import CURVES, CUTS, LOOKS, compile_job, unique_object

OPENAI = "https://api.openai.com/v1"
PACES = ("balanced", "brisk", "calm")
MAX_REPLY = 256_000
_PROMPT = (
    'Plan a video edit. Reply only with JSON like {"shots":[{"clips":[0],"frames":45}]}. '
    "Input clips=[id,start_ms or null,available_ms,matte_flag]; timeline=[start_frame,frames,ids]. "
    "Use only listed IDs. Choose 1-60 shots, 12-900 integer frames each, at most 3600 total. "
    "Match target_frames exactly if supplied. Use one ID per shot except triptych uses three. "
    "Optional fields: look (" + ",".join(sorted(LOOKS)) + "), transition (" +
    ",".join(sorted(CUTS)) + "), curve (" + ",".join(sorted(CURVES)) +
    "). First transition must be cut. Do not add other fields."
)


class PlanningError(ValueError):
    """Safe to display. Never include service text, credentials or local paths."""

    def __init__(self, message, usage=None):
        super().__init__(message)
        self.usage = usage


class _Endpoint(NamedTuple):
    scheme: str
    host: str
    port: int | None
    path: str
    key_name: str | None


def _endpoint():
    base = os.environ.get("ARESCUT_BASE_URL", OPENAI).rstrip("/")
    if not re.fullmatch(r"[!-~]{1,512}", base) or any(c in base for c in "?#@\\"):
        raise PlanningError("Invalid ARESCUT_BASE_URL. Use a base URL without credentials or query.")
    try:
        url = urlsplit(base)
        host, port = url.hostname, url.port
    except ValueError:
        raise PlanningError("Invalid API address or port.") from None
    local = host in {"127.0.0.1", "localhost", "::1"}
    if (not host or port == 0 or url.netloc.endswith(":") or
            not (url.scheme == "https" or local and url.scheme == "http")):
        raise PlanningError("Use HTTPS, or HTTP on a loopback address only.")
    if url.path.endswith("/chat/completions"):
        raise PlanningError("Use the base URL only, without /chat/completions.")
    # Never forward an OpenAI account key to a gateway, custom port or local server.
    official = base == OPENAI
    key_name = None if local else ("OPENAI_API_KEY" if official else "ARESCUT_API_KEY")
    if host == "localhost" and url.scheme == "http":
        host = "127.0.0.1"
    return _Endpoint(url.scheme, host, port, url.path + "/chat/completions", key_name)


def _post(endpoint, body, timeout):
    scheme, host, port, path, key_name = endpoint
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if key_name:
        key = os.environ.get(key_name, "")
        if not re.fullmatch(r"[!-~]{1,4096}", key):
            raise PlanningError(f"Set {key_name} in your environment for this endpoint.")
        headers["Authorization"] = "Bearer " + key
    # A direct connection makes exactly one attempt and never follows redirects.
    connection = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    try:
        client = connection(host, port, timeout=timeout)
        try:
            client.request("POST", path, body=json.dumps(body, separators=(",", ":")).encode(),
                           headers=headers)
            reply = client.getresponse()
            if reply.status != 200:
                raise PlanningError(f"API returned HTTP {reply.status}. No retry or redirect.")
            raw = reply.read(MAX_REPLY + 1)
        finally:
            client.close()
    except (OSError, http.client.HTTPException, UnicodeError):
        raise PlanningError("API connection failed or timed out. No automatic retry.") from None
    if len(raw) > MAX_REPLY:
        raise PlanningError("API response exceeds 256 KB.")
    return raw


def _decode(text):
    return json.loads(text, object_pairs_hook=unique_object)


def _usage(reply):
    counts = reply.get("usage")
    if not isinstance(counts, dict):
        return None
    return {k: counts[k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")
            if type(counts.get(k)) is int and 0 <= counts[k] < 10**12} or None


def suggest(brief, *, model=None, pace="balanced", seconds=None, dry_run=False, timeout=60):
    """Preview the payload or make one request and return a validated decision and usage."""
    if pace not in PACES or type(timeout) is not int or not 1 <= timeout <= 300:
        raise PlanningError("Choose a supported pace and an integer timeout of 1..300 seconds.")
    if seconds is not None and (type(seconds) is not int or not 1 <= seconds <= 120):
        raise PlanningError("Requested duration must be 1..120 whole seconds.")
    model = model or os.environ.get("ARESCUT_MODEL")
    if not isinstance(model, str) or not re.fullmatch(r"[a-zA-Z0-9][\w./:-]{0,159}", model, re.ASCII):
        raise PlanningError("Specify a model ID via --model or ARESCUT_MODEL.")
    endpoint = _endpoint()
    try:
        job = compile_job(brief)
        if seconds and job.voice and seconds * FPS < job.frames:
            if probe(job.voice, "audio").duration > seconds + .001:
                raise PlanningError("Requested duration would truncate narration. No request sent.")
    except PlanningError:
        raise
    except (ValueError, TypeError, OSError, subprocess.SubprocessError):
        raise PlanningError("Invalid local brief or tools. Check with arescut plan.") from None
    summary = job.compact()
    if not summary["can_decide"]:
        raise PlanningError("Locked timing or review required. No request sent.")
    # Preserve the local timeline length by default when audio or captions depend on it.
    target = seconds * FPS if seconds else (job.frames if job.voice or job.captions else None)
    if target and job.captions and job.captions[-1]["end"] > target / FPS + .00001:
        raise PlanningError("Requested duration would truncate captions. No request sent.")
    data = dict(summary, pace=pace)
    if target:
        data["target_frames"] = target
    limit = "max_completion_tokens" if endpoint.key_name == "OPENAI_API_KEY" else "max_tokens"
    body = {"model": model, "stream": False, "response_format": {"type": "json_object"},
            limit: 2048, "messages": [{"role": "system", "content": _PROMPT},
                                      {"role": "user", "content": json.dumps(data, separators=(",", ":"))}]}
    if dry_run:
        return {"requests": 0, "host": endpoint.host, "key_env": endpoint.key_name, "request": body}

    raw = _post(endpoint, body, timeout)
    usage = None
    try:
        reply = _decode(raw.decode("utf-8"))
        if not isinstance(reply, dict):
            raise ValueError
        usage = _usage(reply)
        choice = reply["choices"][0]
        message = choice["message"]
        if (choice.get("finish_reason") != "stop" or not isinstance(message, dict)
                or message.get("refusal") or message.get("tool_calls") or message.get("function_call")):
            raise ValueError
        decision = _decode(message["content"])
        if not isinstance(decision, dict):
            raise ValueError
        job = compile_job(brief, decision=decision)
        if job.review or target and job.frames != target:
            raise ValueError
    except (ValueError, KeyError, IndexError, TypeError, RecursionError, OSError, subprocess.SubprocessError):
        raise PlanningError("Invalid or incomplete decision. Check shot rules and duration.", usage) from None
    return {"requests": 1, "decision": decision, "frames": job.frames,
            "seconds": round(job.frames / FPS, 4), "usage": usage}
