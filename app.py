"""CTSA — Convert To Stencil Art.

Kleine FastAPI-server: stuur een foto naar POST /stencil en je krijgt
een zwart-wit stencil terug als PNG-bestand.

De omzetting gebeurt — net als in vstencil — met OpenAI
(`gpt-image-1-mini`, images.edit) en daarna lokaal nabewerken:
normaliseren naar puur zwart/wit en bijsnijden tot de zwarte pixels.
Zie stencil.py en prompts/.
"""

import os
import shutil
import uuid
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse

from stencil import convert_to_stencil

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "outputs"
UPLOAD_DIR.mkdir(exist_ok=True)

API_KEY = os.environ.get("CTSA_API_KEY", "").strip()
MAX_BYTES = int(os.environ.get("CTSA_MAX_BYTES", str(20 * 1024 * 1024)))
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

app = FastAPI(title="CTSA — Convert To Stencil Art")


def _check_api_key(x_api_key: str | None) -> None:
    """Als er een CTSA_API_KEY is ingesteld, is die verplicht."""
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Ongeldige of ontbrekende X-API-Key")


def _safe_filename(original: str) -> str:
    name = Path(original).name
    keep = "".join(c for c in name if c.isalnum() or c in ("-", "_", "."))
    return keep or "foto.png"


@app.get("/")
async def root():
    return {
        "service": "ctsa",
        "status": "ok",
        "stencil": "POST /stencil met een foto (form-field 'file'); je krijgt een PNG terug",
        "styles": "style=algemeen (elke foto) of style=portret (gezicht, zonder achtergrond)",
        "health": "GET /health",
    }


@app.get("/health")
async def health():
    return {"status": "ok", "openai_key_configured": bool(os.environ.get("OPENAI_API_KEY"))}


@app.post("/stencil")
async def stencil(
    file: UploadFile = File(...),
    style: str = Form("algemeen"),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
):
    _check_api_key(x_api_key)

    if style not in ("algemeen", "portret"):
        raise HTTPException(
            status_code=400, detail="style moet 'algemeen' of 'portret' zijn"
        )

    if not file.filename:
        raise HTTPException(status_code=400, detail="Geen bestand meegestuurd")

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Alleen JPG, PNG en WebP worden ondersteund, geen {ext or 'onbekend formaat'}",
        )

    safe_name = _safe_filename(file.filename)
    job_id = uuid.uuid4().hex[:8]
    input_path = UPLOAD_DIR / f"{job_id}_{safe_name}"
    output_path = UPLOAD_DIR / f"{job_id}_{Path(safe_name).stem}_stencil.png"

    size = 0
    with open(input_path, "wb") as buffer:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_BYTES:
                input_path.unlink(missing_ok=True)
                raise HTTPException(
                    status_code=413,
                    detail=f"Bestand te groot (max {MAX_BYTES // (1024 * 1024)} MB)",
                )
            buffer.write(chunk)

    try:
        convert_to_stencil(input_path, output_path, style=style)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Stencil maken mislukt: {exc}",
        ) from exc

    return FileResponse(
        output_path,
        media_type="image/png",
        filename=output_path.name,
    )
