"""Schem Checklist – spouštěč pro jednosouborové .exe (PyInstaller).

Dvojklik → nastartuje server a otevře prohlížeč. Volitelné přepínače:
  --port 8091     vynutí konkrétní port (jinak 8091, případně první volný)
  --lan           poslouchá i pro ostatní v síti (0.0.0.0)
  --no-browser    neotvírat prohlížeč
"""
import socket
import sys
import threading
import webbrowser

import uvicorn

from app.main import app


def _arg(name, default=None):
    if name in sys.argv:
        i = sys.argv.index(name)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return default


def pick_port(preferred: int = 8091) -> int:
    for port in (preferred, 0):
        try:
            with socket.socket() as s:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
        except OSError:
            continue
    return preferred


def main():
    port = int(_arg("--port", 0) or pick_port())
    host = "0.0.0.0" if "--lan" in sys.argv else "127.0.0.1"
    url = f"http://127.0.0.1:{port}"
    print("=" * 50)
    print("  Schem Checklist")
    print(f"  Bezi na {url}" + ("  (+ pristupne v siti)" if host == "0.0.0.0" else ""))
    print("  Toto okno nech otevrene - zavrenim server vypnes.")
    print("=" * 50)
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    main()
