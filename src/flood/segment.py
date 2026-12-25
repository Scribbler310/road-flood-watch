"""Models that give each pixel a chance of being water. All share one call: model(picture) -> float array, 0 to 1."""

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torch import nn

DEV = "cuda" if torch.cuda.is_available() else "cpu"
MEAN, STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


def load(path, side=1024) -> Image.Image:
    """Open a picture (a path, or bytes in memory) with its long side at most this many pixels."""
    with Image.open(path) as im:
        im.draft("RGB", (side, side))
        im = im.convert("RGB")
    im.thumbnail((side, side), Image.Resampling.LANCZOS)
    return im


class ClipSeg:
    PROMPTS = ("flood water on the road", "a puddle of water")

    def __init__(self):
        from transformers import CLIPSegForImageSegmentation, CLIPSegProcessor

        name = "CIDAS/clipseg-rd64-refined"
        self.proc, self.net = CLIPSegProcessor.from_pretrained(name), CLIPSegForImageSegmentation.from_pretrained(name)
        self.net.to(DEV).eval()

    @torch.inference_mode()
    def __call__(self, im):
        x = self.proc(text=list(self.PROMPTS), images=[im] * len(self.PROMPTS), padding=True, return_tensors="pt")
        return self.net(**x.to(DEV)).logits.sigmoid().amax(dim=0).float().cpu().numpy()


class GroundedSam:
    """Grounding DINO finds boxes for the words, SAM 2.1 cuts out the shape in each box."""

    PROMPT = "flood water. puddle."

    def __init__(self):
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor, Sam2Model, Sam2Processor

        a, b = "IDEA-Research/grounding-dino-base", "facebook/sam2.1-hiera-large"
        self.dproc, self.det = AutoProcessor.from_pretrained(a), AutoModelForZeroShotObjectDetection.from_pretrained(a)
        self.sproc, self.sam = Sam2Processor.from_pretrained(b), Sam2Model.from_pretrained(b)
        self.det.to(DEV).eval(), self.sam.to(DEV).eval()

    @torch.inference_mode()
    def __call__(self, im):
        x = self.dproc(images=im, text=self.PROMPT, return_tensors="pt").to(DEV)
        r = self.dproc.post_process_grounded_object_detection(
            self.det(**x), x.input_ids, threshold=0.15, text_threshold=0.15, target_sizes=[(im.height, im.width)]
        )[0]
        out = np.zeros((im.height, im.width), "float32")
        if len(r["boxes"]):
            s = self.sproc(images=im, input_boxes=[r["boxes"].cpu().tolist()], return_tensors="pt").to(DEV)
            m = self.sam(**s, multimask_output=False).pred_masks.float().cpu()
            m = self.sproc.post_process_masks(m, s["original_sizes"].cpu())[0][:, 0].numpy().astype(bool)
            for mask, score in zip(m, r["scores"].tolist(), strict=True):
                out[mask] = np.maximum(out[mask], score)
        return out


class Scene:
    """EoMT trained on ADE20K scenes. Adds up the chance of every class asked for, water by default."""

    WATER = {"water", "sea", "river", "lake", "pool", "swimming pool", "waterfall"}
    ROAD = {"road", "route"}

    def __init__(self, classes=WATER):
        from transformers import AutoImageProcessor, EomtForUniversalSegmentation

        name = "tue-mps/ade20k_semantic_eomt_large_512"
        self.proc = AutoImageProcessor.from_pretrained(name)
        self.net = EomtForUniversalSegmentation.from_pretrained(name).to(DEV).eval()
        names = self.net.config.id2label
        self.ids = [int(k) for k, v in names.items() if classes & {w.strip() for w in v.lower().split(",")}]
        assert self.ids, "no such class"

    @torch.inference_mode()
    def __call__(self, im):
        x = self.proc(images=im.resize((512, 512)), return_tensors="pt", do_pad=False)["pixel_values"].to(DEV)
        o = self.net(pixel_values=x)
        cls = o.class_queries_logits.float().softmax(-1)[..., :-1]
        p = torch.einsum("bqc,bqhw->bchw", cls, o.masks_queries_logits.float().sigmoid())[0]
        return (p[self.ids].sum(0) / p.sum(0).clamp(min=1e-6)).cpu().numpy()


class WaterNet(nn.Module):
    """DINOv2 (Apache 2.0) with a small head that turns its patch features into a water map."""

    NAME = "facebook/dinov2-with-registers-base"
    LAYERS = (3, 6, 9, 12)

    def __init__(self, pretrained=True):
        super().__init__()
        from transformers import AutoConfig, AutoModel

        self.body = (
            AutoModel.from_pretrained(self.NAME)
            if pretrained
            else AutoModel.from_config(AutoConfig.from_pretrained(self.NAME))
        )
        d = self.body.config.hidden_size
        self.skip = 1 + self.body.config.num_register_tokens
        self.squeeze = nn.ModuleList([nn.Sequential(nn.LayerNorm(d), nn.Linear(d, 128)) for _ in self.LAYERS])
        self.mix = nn.Sequential(
            nn.Conv2d(512, 256, 3, padding=1), nn.GroupNorm(16, 256), nn.GELU(),
            nn.Upsample(scale_factor=2, mode="bilinear"),
            nn.Conv2d(256, 128, 3, padding=1), nn.GroupNorm(16, 128), nn.GELU(),
            nn.Upsample(scale_factor=2, mode="bilinear"),
            nn.Conv2d(128, 64, 3, padding=1), nn.GELU(), nn.Conv2d(64, 1, 1),
        )  # fmt: skip

    def forward(self, x):
        h, w = x.shape[-2] // 14, x.shape[-1] // 14
        hs = self.body(pixel_values=x, output_hidden_states=True).hidden_states
        f = [
            s(hs[k][:, self.skip :]).transpose(1, 2).unflatten(2, (h, w))
            for s, k in zip(self.squeeze, self.LAYERS, strict=True)
        ]
        return self.mix(torch.cat(f, 1))[:, 0]  # logits, 4 per patch side


def tensor(im: Image.Image, side=644) -> torch.Tensor:
    """Scale the long side to `side` and round both sides to whole 14-pixel patches."""
    k = side / max(im.size)
    w, h = (max(14, round(v * k / 14) * 14) for v in im.size)
    a = np.asarray(im.resize((w, h), Image.Resampling.BICUBIC), "float32") / 255
    return torch.from_numpy(((a - MEAN) / STD).astype("float32")).permute(2, 0, 1)


class Trained:
    def __init__(self, weights: str, dev: str = ""):
        self.dev = dev or DEV
        self.net = WaterNet(pretrained=False)
        self.net.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
        self.net.to(self.dev).eval()

    @torch.inference_mode()
    def __call__(self, im):
        with torch.autocast(self.dev, torch.bfloat16, enabled=self.dev == "cuda"):
            y = self.net(tensor(im)[None].to(self.dev))  # 16 bits is slower on a CPU
        return y[0].float().sigmoid().cpu().numpy()


def resize(p: np.ndarray, height: int, width: int) -> np.ndarray:
    t = F.interpolate(torch.from_numpy(p)[None, None].float(), (height, width), mode="bilinear", align_corners=False)
    return t[0, 0].numpy()
