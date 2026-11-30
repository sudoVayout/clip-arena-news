"""Sprachmodell-Aufrufe: Claude Code headless (`claude -p`, bestehendes Abo), Fallback lokal über Ollama.
Kein Werkzeugzugriff, leeres Arbeitsverzeichnis – das Modell sieht nur den Auftrag."""
import json
import os
import re
import shutil
import subprocess
import tempfile

from . import http
from .util import NewsError

DISALLOWED = "Bash,Edit,Write,Read,WebFetch,WebSearch,Glob,Grep,Task,NotebookEdit,Agent"


def extract_json(txt):
    txt = (txt or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", txt, re.S)
    if m:
        txt = m.group(1)
    start = txt.find("{")
    if start < 0:
        raise ValueError("keine JSON-Antwort")
    depth, in_str, esc = 0, False, False
    for i, ch in enumerate(txt[start:], start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return json.loads(txt[start:i + 1])
    raise ValueError("unvollständiges JSON")


def engine_claude(prompt, cfg):
    exe = shutil.which("claude")
    if not exe:
        raise NewsError("Claude Code (claude) ist nicht installiert oder nicht angemeldet.")
    cmd = [exe, "-p", "--output-format", "json", "--disallowedTools", DISALLOWED]
    if cfg["skript"].get("claude_modell"):
        cmd += ["--model", cfg["skript"]["claude_modell"]]
    with tempfile.TemporaryDirectory() as tmp:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=tmp, timeout=600)
    if p.returncode != 0:
        raise NewsError(f"claude -p fehlgeschlagen: {(p.stderr or p.stdout).strip()[-300:]}")
    try:
        outer = json.loads(p.stdout)
    except json.JSONDecodeError:
        return p.stdout
    if isinstance(outer, dict):
        if outer.get("is_error"):
            raise NewsError(f"claude -p meldet Fehler: {str(outer.get('result'))[:300]}")
        return outer.get("result", "")
    return p.stdout


def engine_ollama(prompt, cfg):
    url = cfg["skript"]["ollama_url"].rstrip("/") + "/api/generate"
    try:
        _, txt, _ = http.request(url, method="POST", timeout=900, retries=0, data={
            "model": cfg["skript"]["ollama_modell"], "prompt": prompt, "stream": False, "format": "json",
            "options": {"temperature": 0.6, "num_ctx": 16384}})
    except http.HttpError as e:
        raise NewsError(f"Ollama nicht erreichbar ({e.status}).", hint="ollama serve starten und Modell laden") from None
    return json.loads(txt).get("response", "")


ENGINES = {"claude": engine_claude, "ollama": engine_ollama}


def ask_json(prompt, cfg, engines, log, override_env=None):
    """Engines der Reihe nach probieren. -> (engine, dict). override_env: Datei statt Modell (Tests/manuell)."""
    if override_env and os.environ.get(override_env):
        with open(os.environ[override_env], encoding="utf-8") as f:
            return "datei", extract_json(f.read())
    errors = []
    for name in engines:
        try:
            return name, extract_json(ENGINES[name](prompt, cfg))
        except (NewsError, subprocess.TimeoutExpired, OSError, ValueError) as e:
            errors.append(f"{name}: {e}")
            log.warning("Sprachmodell %s nicht nutzbar: %s", name, e)
    raise NewsError("Kein Sprachmodell verfügbar – " + " | ".join(errors),
                    hint="Claude Code anmelden (claude login) oder Ollama installieren (README).")
