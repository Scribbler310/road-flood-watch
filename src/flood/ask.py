"""Second check: a vision-language model in Ollama looks at one picture, or at the clear picture and the new one."""

import base64
import io
import json

import httpx
from PIL import Image, ImageDraw

from flood.segment import load
from flood.views import VIEWS

ANSWERS = ("clear", "water", "not sure")
RULE = """You check a fixed road camera for standing water. The yellow outline marks the driving lanes.
Answer "water" if standing water lies in the lanes so that a car must drive through it.
Answer "clear" if the lanes are dry, or only wet and shiny from rain, or if puddles are small or at the edge so a car \
can pass without driving through them.
Answer "not sure" if it is too dark, blurred or blocked to tell.
Shine and headlight glare are not standing water. Standing water hides the lane paint or shows a sharp mirror image \
with a clear edge."""
PAIR = "\nThe first picture shows the same place with no water. The second picture is the one to judge."


def drawn(path: str, view: str, side=896) -> str:
    """The picture with its road outline, as base64 JPEG."""
    im = load(path, side)
    if max(im.size) < side:
        k = side / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.Resampling.BICUBIC)
    for part in VIEWS[view]["road"]:
        ImageDraw.Draw(im).polygon([(x * im.width, y * im.height) for x, y in part], outline="yellow", width=2)
    b = io.BytesIO()
    im.save(b, "JPEG", quality=92)
    return base64.b64encode(b.getvalue()).decode()


def ask(model: str, path: str, view: str, clear: str | None = None) -> str:
    """One of ANSWERS. An answer that cannot be read counts as "not sure", never as clear."""
    shape = {"type": "object", "properties": {"answer": {"enum": list(ANSWERS)}}, "required": ["answer"]}
    images = [drawn(p, view) for p in (clear, path) if p]
    body = {
        "model": model,
        "messages": [{"role": "user", "content": RULE + (PAIR if clear else ""), "images": images}],
        "stream": False,
        "think": False,
        "format": shape,
        "options": {"temperature": 0, "seed": 0, "num_ctx": 8192, "num_predict": 40},
    }
    r = httpx.post("http://localhost:11434/api/chat", json=body, timeout=180)
    r.raise_for_status()
    return parse(r.json()["message"]["content"])


def parse(text: str) -> str:
    try:
        a = json.loads(text)["answer"]
    except (ValueError, KeyError, TypeError):
        return "not sure"
    return a if a in ANSWERS else "not sure"
