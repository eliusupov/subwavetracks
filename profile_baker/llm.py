"""Local LLM access for the baker (LM Studio, OpenAI-compatible, stdlib HTTP only).

Default model is the powerful `qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive@iq4_xs`
(kept under the `QWOPUS` name since it fills the same "main/heavy" role); it
monopolizes the GPU, so callers LOAD it, do their synthesis, then UNLOAD before any
audio generation (the same load/unload discipline as the parent lyrics_llm.py).
`--llm qwopus_fallback` falls back to the older `qwopus3.6-35b-a3b-v1-mtp`; `--llm gemma`
falls back further to the lighter, non-reasoning model used by the main pipeline.
"""
import json
import shutil
import subprocess
import urllib.error
import urllib.request

BASE_URL = "http://localhost:1234/v1"
QWOPUS = "qwen3.6-35b-a3b-uncensored-hauhaucs-aggressive@iq4_xs"
QWOPUS_FALLBACK = "qwopus3.6-35b-a3b-v1-mtp"  # the original qwopus model, demoted to a fallback
GEMMA = "google/gemma-4-e4b"
LMS_FALLBACK = r"C:\Users\elius\.lmstudio\bin\lms.exe"


def _lms() -> str:
    return shutil.which("lms") or LMS_FALLBACK


def _already_loaded(model: str) -> bool:
    try:
        req = urllib.request.Request(f"{BASE_URL}/models")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.load(resp)
        return any(m.get("id") == model for m in data.get("data", []))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return False


def load(model: str = QWOPUS) -> None:
    if _already_loaded(model):
        print(f"[llm] {model} already loaded, skipping reload")
        return
    lms = _lms()
    try:
        subprocess.run([lms, "server", "start"], capture_output=True, timeout=60,
                       text=True, encoding="utf-8", errors="replace")
        subprocess.run([lms, "load", model, "--gpu", "max", "-y"], capture_output=True,
                       timeout=300, text=True, encoding="utf-8", errors="replace")
        print(f"[llm] loaded {model}")
    except Exception as e:
        print(f"[llm] load skipped: {e}")


def unload(model: str = QWOPUS) -> None:
    try:
        subprocess.run([_lms(), "unload", model], capture_output=True, timeout=30,
                       text=True, encoding="utf-8", errors="replace")
        print(f"[llm] unloaded {model}")
    except Exception as e:
        print(f"[llm] unload skipped: {e}")


def chat(system: str, user: str, model: str = QWOPUS, temperature: float = 0.7,
         max_tokens: int = 600, seed: int | None = None, timeout: float = 180.0) -> str | None:
    """One chat completion. Returns the assistant text, or None on failure."""
    body = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
    }
    if seed is not None:
        body["seed"] = int(seed)
    req = urllib.request.Request(
        f"{BASE_URL}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
        return data["choices"][0]["message"]["content"].strip()
    except (urllib.error.URLError, KeyError, TimeoutError, json.JSONDecodeError) as e:
        print(f"[llm] chat failed: {e}")
        return None
