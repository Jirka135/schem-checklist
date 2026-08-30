"""Schem Checklist – FastAPI server."""
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from .parsers import parse_schematic

MAX_BYTES = 64 * 1024 * 1024
STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="Schem Checklist", docs_url=None, redoc_url=None)
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.post("/api/parse")
async def api_parse(file: UploadFile = File(...)):
    data = await file.read()
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Soubor je moc velký (max 64 MB).")
    if not data:
        raise HTTPException(422, "Prázdný soubor.")
    try:
        return parse_schematic(file.filename or "schematic", data)
    except Exception as e:  # uživateli chceme říct, co se nepovedlo
        raise HTTPException(422, f"Nepodařilo se přečíst schematik: {e}")


@app.get("/api/demo")
def api_demo():
    demo = STATIC_DIR / "demo.litematic"
    if not demo.exists():
        raise HTTPException(404, "Demo soubor chybí.")
    return parse_schematic("demo.litematic", demo.read_bytes())


@app.get("/healthz")
def healthz():
    return {"ok": True}


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
