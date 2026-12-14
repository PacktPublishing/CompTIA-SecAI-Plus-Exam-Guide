#!/usr/bin/env python3
"""lab_check.py: read-only readiness check for the SecAI+ guided exercises.

Installs nothing and writes nothing. Standard library only. Besides reading
system details, it only asks the local Ollama API which models are installed.
Usage:  python lab_check.py                          check the whole lab
        python lab_check.py --req requirements.txt   check one exercise's pins
"""
import argparse, json, os, platform, shutil, sys, urllib.request
from importlib import metadata

# Every value below comes from the guided exercises, verified November 2026.
OLLAMA_URL = "http://localhost:11434"            # Exercises 2 and 9
MIN_RAM_GB, BIG_RAM_GB, MIN_DISK_GB = 8, 16, 6   # Exercises 1 and 9
PY_ALL = (11, 13)                                # Python 3.11 to 3.13 suits every exercise
# Chapter: (layer, Python 3.x range or None, model needs). Layer 0 = browser or
# spreadsheet; 1 = Ollama; 2 = Ollama and Python; 3 = Ollama and VS Code.
# Each inner list holds the tags the exercise names; any one of them meets the need.
CHAPTERS = {
    1: (1, None, [["llama3.2", "llama3.2:1b", "llama3.1"]]),
    2: (2, (10, 14), [["llama3.2", "llama3.2:1b"], ["nomic-embed-text"]]),
    3: (0, None, []), 4: (0, None, []),
    5: (2, (10, 13), [["llama3.2", "mistral", "llama3.1:8b"]]),
    6: (2, (11, 14), [["llama3.2", "mistral"]]),
    7: (2, (10, 14), [["llama3.2", "mistral"]]),
    8: (2, (10, 14), [["llama3.2", "llama3.2:1b"]]),
    9: (3, None, [["qwen2.5-coder:3b", "qwen2.5-coder:7b", "llama3.1"]]),
    10: (1, None, [["llama3.2", "mistral"]]),
    11: (2, (10, None), [["llama3.2"]]),
    12: (0, None, []), 13: (0, None, []),
}
NOTES = {0: "  (browser or spreadsheet only)",
         2: "  (then install its requirements.txt in its virtual environment)",
         3: "  (VS Code must be 1.127 or later; connect its chat as in Guided Exercise 9)"}

def python_ok(lo, hi):
    v = sys.version_info
    return v.major == 3 and lo <= v.minor and (hi is None or v.minor <= hi)

def ram_gb():
    try:
        if platform.system() == "Windows":
            import ctypes
            class Mem(ctypes.Structure):
                _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + \
                           [(n, ctypes.c_ulonglong) for n in
                            ("total", "avail", "tpf", "apf", "tv", "av", "aev")]
            m = Mem(); m.length = ctypes.sizeof(Mem)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.total / 2**30 or None
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    except Exception:
        return None

def ollama_models():
    """Return the set of installed model tags, or None if Ollama is not answering."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # no proxy
        with opener.open(OLLAMA_URL + "/api/tags", timeout=3) as r:
            return {m["name"] for m in json.load(r)["models"]}
    except Exception:
        return None

def check_requirements(path):
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError as e:
        print(f"Cannot read {path}: {e.strerror}")
        return 1
    note = "" if sys.prefix != sys.base_prefix else "  (not a virtual environment)"
    print(f"Python {platform.python_version()} at {sys.executable}{note}")
    bad = 0
    for line in lines:
        line = line.split("#")[0].split(";")[0].strip()
        if "==" not in line:
            continue
        name, want = [p.strip() for p in line.split("==", 1)]
        try:
            got = metadata.version(name.split("[")[0].strip())
        except Exception:
            got = None
        bad += got != want
        mark = "OK " if got == want else "FIX"
        print(f"  {mark}  {name}: pinned {want}, installed {got or 'none'}")
    print("All pins match." if not bad else f"{bad} package(s) differ. Activate this "
          f"exercise's virtual environment, then run: pip install -r {path}")
    return bad

def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--req", metavar="FILE",
                    help="compare installed packages with a requirements.txt")
    args = ap.parse_args()
    if args.req:
        sys.exit(1 if check_requirements(args.req) else 0)

    ram, models, on_path = ram_gb(), ollama_models(), shutil.which("ollama") is not None
    vscode = shutil.which("code") or os.path.exists("/Applications/Visual Studio Code.app")
    disk = shutil.disk_usage(os.path.expanduser("~")).free / 2**30
    py_note = "OK for every exercise" if python_ok(*PY_ALL) else "3.11 to 3.13 suits all exercises"
    print(f"Python {platform.python_version()} (running this check): {py_note}")
    low_ram = ram is not None and ram < MIN_RAM_GB - 1   # machines report a little less than rated
    print("RAM: " + ("unknown" if ram is None else f"{ram:.1f} GB")
          + ("  (low: use the smaller model tags)" if low_ram else ""))
    print(f"Free disk: {disk:.0f} GB"
          + ("  (low: Exercise 1 asks for at least 6 GB)" if disk < MIN_DISK_GB else ""))
    if models is not None:
        print(f"Ollama: running, {len(models)} model(s) installed")
    elif on_path:
        print("Ollama: installed but not answering; open the app or run: ollama serve")
    else:
        print("Ollama: not found; install it as in Guided Exercise 1")
    print("VS Code: " + ("found" if vscode else "not found (needed for Chapter 9 only)") + "\n")

    big = ram is not None and ram >= BIG_RAM_GB - 1
    not_ready = 0
    for ch, (layer, py, groups) in CHAPTERS.items():
        needs = []
        if layer and models is None:
            needs.append("start Ollama" if on_path else "install Ollama")
        for group in groups if models is not None else []:
            if not any(t in models or t + ":latest" in models for t in group):
                tag = group[1] if big and group[0] == "qwen2.5-coder:3b" else group[0]  # Ex. 9
                needs.append("ollama pull " + tag)
        if py and not python_ok(*py):
            needs.append(f"Python 3.{py[0]} " + (f"to 3.{py[1]}" if py[1] else "or later"))
        if layer == 3 and not vscode:
            needs.append("install VS Code 1.127 or later")
        not_ready += bool(needs)
        status = "READY" + NOTES.get(layer, "") if not needs else "NEEDS  " + "; ".join(needs)
        print(f"Chapter {ch:>2}: {status}")
    sys.exit(1 if not_ready else 0)

if __name__ == "__main__":
    main()
