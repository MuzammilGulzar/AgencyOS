import platform
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import imageio_ffmpeg

lines = []


def add(s=""):
    lines.append(s)
    print(s)


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=25).stdout.strip() or "(no output)"
    except Exception as e:
        return f"(unavailable: {e})"


add("== SYSTEM ==")
add(f"Python {sys.version.split()[0]} | {platform.platform()}")
add(run(["powershell", "-NoProfile", "-Command",
         "(Get-CimInstance Win32_Processor).Name; "
         "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1).ToString()+' GB RAM'; "
         "(Get-CimInstance Win32_VideoController).Name"]))
add("nvidia-smi: " + run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"]))

add("\n== PACKAGES ==")
for pkg in ["langchain-google-genai", "langgraph", "pillow", "numpy", "faster-whisper", "piper-tts",
            "kokoro-onnx", "imageio-ffmpeg", "requests", "pydantic", "torch", "transformers"]:
    try:
        add(f"{pkg} {metadata.version(pkg)}")
    except metadata.PackageNotFoundError:
        add(f"{pkg} (not installed)")

add("\n== FFMPEG FILTERS ==")
ff = imageio_ffmpeg.get_ffmpeg_exe()
out = subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True).stdout
for f in ["xfade", "sidechaincompress", "loudnorm", "ass", "zoompan", "gblur", "overlay"]:
    add(f"{f}: {'yes' if f' {f} ' in out else 'NO'}")

add("\n== CODE ==")
for folder in ["app", "tools", "tests", "styles"]:
    for p in sorted(Path(folder).rglob("*")):
        if p.is_file() and p.suffix in {".py", ".json"} and "__pycache__" not in p.parts:
            add(f"{p.as_posix()}  ({len(p.read_text(encoding='utf-8', errors='ignore').splitlines())} lines)")

add("\n== RUNS ==")
runs = Path("production/runs")
for r in sorted(runs.iterdir()) if runs.exists() else []:
    add(f"{r.name}: {', '.join(sorted(x.name for x in r.iterdir()))}")

Path("production").mkdir(exist_ok=True)
Path("production/audit_report.txt").write_text("\n".join(lines), encoding="utf-8")