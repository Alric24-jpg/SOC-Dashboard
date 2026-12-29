"""Shared helpers for AI SOC Dashboard Windows collectors."""
from __future__ import annotations
import json, platform, subprocess, shutil
from datetime import datetime, timezone
from pathlib import Path

def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat()

def is_windows():
    return platform.system().lower() == "windows"

def ps_json(script: str, timeout: int = 45):
    """Run PowerShell safely and parse JSON. Returns structured error instead of raising."""
    if not is_windows():
        return {"error": "This collector requires Windows."}
    exe = shutil.which("powershell") or shutil.which("pwsh")
    if not exe:
        return {"error": "PowerShell was not found."}
    command = [exe, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script]
    try:
        p = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        if p.returncode != 0:
            return {"error": p.stderr.strip() or f"PowerShell exited with code {p.returncode}",
                    "returncode": p.returncode}
        raw = p.stdout.strip()
        if not raw:
            return []
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"error": "PowerShell returned non-JSON output.", "output": raw[:4000]}
    except subprocess.TimeoutExpired:
        return {"error": f"PowerShell timed out after {timeout} seconds."}
    except Exception as e:
        return {"error": str(e)}

def collect(module_name, data):
    return {"module": module_name, "collected_at": now_iso(),
            "hostname": platform.node(), "data": data}

def save_or_print(payload, output=None):
    rendered = json.dumps(payload, indent=2, ensure_ascii=False, default=str)
    if output:
        path = Path(output)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rendered, encoding="utf-8")
        print(f"Saved: {path.resolve()}")
    else:
        print(rendered)
