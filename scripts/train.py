"""Train the water finder. Public masks teach what water is, Caltrans pictures teach what a road without water is."""

import argparse
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageEnhance, ImageFilter

from flood import data
from flood.metrics import iou_f1
from flood.segment import DEV, MEAN, STD, WaterNet, load, tensor

SIDE = 448
CAPTION = 24  # Caltrans prints a text bar along the bottom


def roughen(im: Image.Image, rng: random.Random) -> Image.Image:
    """Make clean photos look like cheap road cameras: small, soft, dark or washed out."""
    if rng.random() < 0.5:
        k = rng.uniform(0.25, 0.8)
        small = im.resize((int(im.width * k), int(im.height * k)), Image.Resampling.BILINEAR)
        im = small.resize(im.size, Image.Resampling.BILINEAR)
    if rng.random() < 0.3:
        im = im.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 1.8)))
    im = ImageEnhance.Brightness(im).enhance(rng.uniform(0.25, 1.4) if rng.random() < 0.6 else 1)
    im = ImageEnhance.Contrast(im).enhance(rng.uniform(0.6, 1.4))
    return ImageEnhance.Color(im).enhance(rng.uniform(0.2, 1.4))


def blob(side: int, cx, cy, rx, ry, soft) -> np.ndarray:
    """A soft ellipse, 1 inside and 0 outside. soft is the width of its edge as a share of its size."""
    y, x = np.ogrid[:side, :side]
    d = np.sqrt(((x / side - cx) / rx) ** 2 + ((y / side - cy) / ry) ** 2)
    return np.clip((1 + soft / 2 - d) / soft, 0, 1)[..., None].astype("float32")


def dirty_lens(a: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Fog, raindrops, a lamp mirrored in the camera window, or sun on the glass. None of these is water on the road,
    so the water outline stays as it was. a holds values from 0 to 1.
    """
    side, u = len(a), rng.uniform
    kind = rng.choice(["fog", "drops", "lamp", "sun"])
    if kind == "fog":  # strong in some parts, thin in others, never fully opaque
        coarse = Image.fromarray(rng.uniform(0, 1, (4, 4)).astype("float32")).resize((side, side), 3)
        veil = np.clip(np.asarray(coarse)[..., None] * u(0.6, 1.3), 0, 0.85)
        a = a * (1 - veil) + u(0.45, 0.95) * veil
    if kind in ("drops", "fog") and (kind == "drops" or u() < 0.3):
        soft = Image.fromarray((a.clip(0, 1) * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(side / 25))
        soft = np.asarray(soft, "float32")[::-1] / 255  # a drop shows the scene upside down and out of focus
        for _ in range(rng.integers(3, 25)):
            x, y, r = u(), u(), u(0.015, 0.07)
            m = blob(side, x, y, r, r * u(0.8, 1.2), u(0.3, 0.8)) * u(0.6, 1)
            a = a * (1 - m) + soft * u(0.5, 1.1) * m
            rim = m * (1 - blob(side, x, y - r * 0.35, r, r, 0.4))  # light gathers at the lower edge
            a = a + rim * u(0.2, 0.8)
    if kind == "lamp":
        x, y, r = u(0.1, 0.9), u(0.2, 0.95), u(0.03, 0.09)
        color = np.array([1, u(0.8, 1), u(0.6, 1)], "float32")
        a = a + color * (blob(side, x, y, r, r * 0.55, 0.3) + u(0.1, 0.35) * blob(side, x, y, r * 4, r * 3, 1.9))
    if kind == "sun":
        x, y, r = rng.choice([u(-0.05, 0.1), u(0.9, 1.05)]), u(0.1, 0.9), u(0.1, 0.25)
        a = a + blob(side, x, y, r, r, 1) + u(0.2, 0.5) * blob(side, x, y, r * 2.5, r * 2.5, 1.9)
    return a.clip(0, 1)


def sample(im: Image.Image, mask: Image.Image | None, rng: random.Random, lens: float = 0):
    """A random square from the picture, with its mask. No mask means no water anywhere."""
    if mask is None:
        im = im.crop((0, 0, im.width, im.height - CAPTION))
        mask = Image.new("L", im.size, 0)
    side = int(min(im.size) * rng.uniform(0.5, 1))
    x, y = rng.randint(0, im.width - side), rng.randint(0, im.height - side)
    box = (x, y, x + side, y + side)
    im, mask = im.crop(box).resize((SIDE, SIDE), Image.Resampling.BICUBIC), mask.crop(box).resize((SIDE, SIDE), 0)
    if rng.random() < 0.5:
        im, mask = im.transpose(0), mask.transpose(0)
    np_rng = np.random.default_rng(rng.getrandbits(32))
    noise = np_rng.normal(0, rng.uniform(0, 0.03), (SIDE, SIDE, 3))
    a = np.asarray(roughen(im, rng), "float32") / 255
    if lens and np_rng.random() < lens:
        a = dirty_lens(a, np_rng)
    a = a + noise
    return torch.from_numpy(((a - MEAN) / STD).astype("float32")).permute(2, 0, 1), torch.from_numpy(
        np.array(mask) > 127
    )


def loss_of(logits, y):
    y = y.float()
    logits = F.interpolate(logits[:, None], y.shape[-2:], mode="bilinear", align_corners=False)[:, 0].float()
    p = logits.sigmoid()
    dice = 1 - (2 * (p * y).sum((1, 2)) + 1) / (p.sum((1, 2)) + y.sum((1, 2)) + 1)
    wet = y.sum((1, 2)) > 0  # dice says nothing useful where there is no water
    return F.binary_cross_entropy_with_logits(logits, y) + (dice * wet).sum() / wet.sum().clamp(min=1)


@torch.inference_mode()
def check(net, rows, cache) -> float:
    counts = []
    for r in rows:
        im, m = cache[r["image"]]
        with torch.autocast(DEV, torch.bfloat16):
            y = net(tensor(im)[None].to(DEV))
        true = torch.from_numpy(np.array(m) > 127).to(DEV)
        pred = F.interpolate(y[None].float(), true.shape, mode="bilinear", align_corners=False)[0, 0] > 0
        counts.append([int((pred & true).sum()), int((pred & ~true).sum()), int((~pred & true).sum())])
    return iou_f1(counts)[0]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--steps", type=int, default=1200)
    ap.add_argument("--batch", type=int, default=12)
    ap.add_argument("--roads", type=float, default=0.33, help="share of each batch that is Caltrans road, 0 for none")
    ap.add_argument("--lens", type=float, default=0, help="share of pictures given a dirty or glaring lens")
    args = ap.parse_args()
    torch.manual_seed(0)
    rng = random.Random(0)
    train, val, roads = data.masks("train"), data.masks("val"), data.no_water() if args.roads else []
    with ThreadPoolExecutor(8) as ex:
        ims = list(ex.map(lambda r: (load(r["image"]), Image.open(r["mask"]).convert("L")), train + val))
        dry = list(ex.map(load, roads))
    cache = {r["image"]: x for r, x in zip(train + val, ims, strict=True)}
    print(len(train), "train", len(val), "val", len(roads), "roads without water", flush=True)
    # No train()/eval() switching: nothing here depends on it, and in transformers it makes a web request each time.
    net = WaterNet().to(DEV)
    for p in net.body.parameters():
        p.requires_grad = False
    body = [p for layer in net.body.encoder.layer[-6:] for p in layer.parameters()]
    for p in body:
        p.requires_grad = True
    head = [*net.squeeze.parameters(), *net.mix.parameters()]
    opt = torch.optim.AdamW([{"params": body, "lr": 2e-5}, {"params": head, "lr": 5e-4}], weight_decay=0.02)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, [2e-5, 5e-4], total_steps=args.steps, pct_start=0.1)
    n_dry = round(args.batch * args.roads)

    def batch(seed):
        r = random.Random(seed)
        pick = [sample(*cache[r.choice(train)["image"]], r, args.lens) for _ in range(args.batch - n_dry)]
        pick += [sample(r.choice(dry), None, r, args.lens) for _ in range(n_dry)]
        return torch.stack([a for a, _ in pick]), torch.stack([b for _, b in pick])

    out, start, log = Path("runs") / args.name, time.time(), []
    out.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(6) as ex:
        ahead = [ex.submit(batch, k) for k in range(12)]
        for step in range(args.steps):
            x, y = ahead.pop(0).result()
            ahead.append(ex.submit(batch, step + 12))
            with torch.autocast(DEV, torch.bfloat16):
                z = net(x.to(DEV))
            loss = loss_of(z, y.to(DEV))
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(body + head, 1.0)
            opt.step()
            plan.step()
            log.append(loss.item())
            if (step + 1) % 300 == 0 or step == 9:
                iou = check(net, val, cache)
                print(
                    f"step {step + 1} loss {np.mean(log[-100:]):.3f} val IoU {iou:.3f} {time.time() - start:.0f} s",
                    flush=True,
                )
    torch.save(net.state_dict(), out / "weights.pt")
    (out / "train.json").write_text(json.dumps(vars(args) | {"train": len(train), "roads": len(roads), "val_iou": iou}))
