"""Foto omzetten naar stencil art, zoals in vstencil.

Stappen:
1. OpenAI images.edit met een stencil-prompt uit prompts/ — model
   `gpt-image-2.6-flare` (snel, aanpasbaar met OPENAI_IMAGE_MODEL;
   `gpt-image-1-mini` uit vstencil is door OpenAI stopgezet op
   1 december 2026). Stijlen: `algemeen` voor elke foto, `portret`
   voor een gezicht zonder achtergrond, geschikt voor een grote
   zandtekening.
2. Normaliseren naar puur zwart/wit (drempel 128).
3. Vereenvoudigen: fijne details weghalen (zie _simplify).
4. Bijsnijden tot de kleinste uitsnede met zwarte pixels.

Er is een OpenAI API-sleutel nodig (OPENAI_API_KEY in .env).
Die sleutel staat nergens in deze repository.
"""

import base64
import io
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from PIL import Image, ImageFilter

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
PROMPTS_DIR = BASE_DIR / "prompts"

STYLE_PROMPTS = {
    "algemeen": "super_simple.txt",
    "portret": "stencil.txt",
}


def _load_prompt(style: str) -> str:
    prompt_file = PROMPTS_DIR / STYLE_PROMPTS[style]
    return prompt_file.read_text(encoding="utf-8").strip()


def _to_rgb_on_white(img: Image.Image) -> Image.Image:
    """Zet een afbeelding om naar RGB op een witte achtergrond.

    Belangrijk: een PNG met transparantie wordt bij een kale
    .convert("RGB") zwart waar hij transparant is — en dan zou het
    hele stencil zwart worden. Eerst op wit leggen dus.
    """
    if img.mode in ("RGBA", "LA"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[-1])
        return background
    if img.mode == "P":
        return img.convert("RGBA").convert("RGB") if "transparency" in img.info else img.convert("RGB")
    return img.convert("RGB")


def _normalize_to_black_white(image_path: Path) -> None:
    """Zet een afbeelding om naar puur zwart/wit en sla hem op dezelfde plek op."""
    img = _to_rgb_on_white(Image.open(image_path))
    gray = img.convert("L")
    bw = gray.point(lambda p: 0 if p < 128 else 255)
    bw.convert("RGB").save(image_path)


def _simplify(image_path: Path) -> None:
    """Haal fijne details weg zodat het stencil grof en rustig wordt.

    De AI levert soms nog veel kleine lijntjes en vlekjes, ook als de
    prompt om eenvoud vraagt. Daarom, na het normaliseren:
    eerst zacht vervagen (dunne lijntjes vervagen tot grijs en vallen
    bij de drempel weg), dan het beeld sterk verkleinen en weer
    vergroten (kleine zwarte vlekjes verdwijnen, vormen vloeien
    samen), en opnieuw drempelen naar puur zwart/wit.

    Sterkte via .env: STENCIL_SIMPLIFY_FACTOR (standaard 8; hoger is
    grover, 1 is uit) en STENCIL_BLUR_RADIUS (standaard automatisch,
    ongeveer de breedte gedeeld door 256).
    """
    factor = int(os.environ.get("STENCIL_SIMPLIFY_FACTOR", "8").strip() or "8")
    if factor <= 1:
        return
    img = Image.open(image_path).convert("L")
    w, h = img.size
    blur_env = os.environ.get("STENCIL_BLUR_RADIUS", "").strip()
    blur = int(blur_env) if blur_env else max(2, w // 256)
    if blur > 0:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    small = img.resize((max(1, w // factor), max(1, h // factor)), Image.LANCZOS)
    big = small.resize((w, h), Image.BICUBIC)
    bw = big.point(lambda p: 0 if p < 128 else 255)
    bw.convert("RGB").save(image_path)


def _crop_to_black_pixels(image_path: Path) -> None:
    """Snijd bij tot de kleinste uitsnede waarin alle zwarte pixels voorkomen."""
    img = Image.open(image_path).convert("L")
    bw = img.point(lambda p: 0 if p < 128 else 255)
    inverted = bw.point(lambda p: 255 - p)
    bbox = inverted.getbbox()
    if bbox is None:
        raise ValueError("Geen zwarte pixels gevonden in het stencil")
    bw.crop(bbox).convert("RGB").save(image_path)


def _set_transparency(image_path: Path, black_opacity: float = 0.8) -> None:
    """Maak wit volledig doorzichtig en zwart deels doorzichtig.

    Wit (255) wordt transparant (alpha 0), zwart (0) krijgt
    80% dekking (alpha 204 van 255). Zo kan het stencil over een
    andere laag of foto gelegd worden, bijvoorbeeld als referentie
    in Gravity Sketch.
    """
    img = Image.open(image_path).convert("L")
    alpha = img.point(lambda p: 0 if p == 255 else round(255 * black_opacity))
    rgba = Image.new("RGBA", img.size, (0, 0, 0, 0))
    rgba.putalpha(alpha)
    rgba.save(image_path)


def convert_to_stencil(input_path: Path, output_path: Path, style: str = "algemeen") -> Path:
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "Geen OPENAI_API_KEY ingesteld. Zet hem in .env (zie .env.example)."
        )
    if style not in STYLE_PROMPTS:
        raise ValueError("style moet 'algemeen' of 'portret' zijn")

    client = OpenAI(api_key=api_key)
    model = os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-2.6-flare").strip()
    quality = os.environ.get("OPENAI_IMAGE_QUALITY", "low").strip()

    with open(input_path, "rb") as image_file:
        result = client.images.edit(
            model=model,
            quality=quality,
            image=image_file,
            prompt=_load_prompt(style),
            size="1024x1024",
        )

    image_bytes = base64.b64decode(result.data[0].b64_json)
    img = _to_rgb_on_white(Image.open(io.BytesIO(image_bytes)))
    img.save(output_path)

    _normalize_to_black_white(output_path)
    _simplify(output_path)
    _crop_to_black_pixels(output_path)
    _set_transparency(output_path)

    return output_path


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 3:
        print(f"Gebruik: python {sys.argv[0]} invoer.jpg uitvoer.png [algemeen|portret]")
        sys.exit(1)

    convert_to_stencil(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        style=sys.argv[3] if len(sys.argv) > 3 else "algemeen",
    )
    print(f"Stencil opgeslagen als: {sys.argv[2]}")
