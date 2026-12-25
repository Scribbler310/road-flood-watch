"""Try the water finder on one picture. Runs on a free Hugging Face Space (ZeroGPU), or on a processor."""

from pathlib import Path

import spaces  # must come before torch: it lends the graphics card only while find() runs

# isort: split
import gradio as gr
import numpy as np
from PIL import Image
from segment import Trained, resize

HERE = Path(__file__).parent
BLUE = np.array([30, 100, 220], "float32")
SHOW = 1024  # long side of the picture that is shown
KEEP = 15 * 60  # seconds an uploaded picture stays in the temporary folder
SAMPLES = [
    ("street_1000.jpg", "Street, 10:00"),
    ("street_1008.jpg", "Same street, 10:08"),
    ("street_1018.jpg", "Same street, 10:18"),
    ("skagit.jpg", "River"),
]
CSS = """
.gradio-container { max-width: 1080px !important; margin: 0 auto !important; }
#answer { font-size: 1.15rem; min-height: 3.2rem; }
"""

model = Trained(HERE / "water.pt")
spare = Trained(HERE / "water.pt", "cpu")  # for when the shared graphics card is busy or a visitor has used it up


@spaces.GPU(duration=5)
def on_card(im: Image.Image) -> np.ndarray:
    return model(im)


def water(im: Image.Image) -> np.ndarray:
    try:
        return on_card(im)
    except Exception as e:  # no card free, or the few runs a visitor without an account gets are used up
        print("graphics card not available, using the processor:", type(e).__name__, e)
        return spare(im)


def find(im: Image.Image | None):
    if im is None:
        raise gr.Error("Add a picture first.", print_exception=False)
    if max(im.size) > 6 * min(im.size):
        raise gr.Error("This picture is too long and narrow. Try one closer to a normal photo.", print_exception=False)
    im = im.convert("RGB")
    k = SHOW / max(im.size)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.Resampling.LANCZOS)
    wet = resize(water(im), im.height, im.width) >= 0.5
    a = np.asarray(im, "float32")
    a = np.where(wet[..., None], 0.45 * a + 0.55 * BLUE, a).round().astype("uint8")
    share = wet.mean()
    if not wet.any():
        text = "No water marked."
    elif share < 0.01:
        text = "**Less than 1%** of the picture is marked as water."
    else:
        text = f"**{share:.0%}** of the picture is marked as water."
    return (im, Image.fromarray(a)), text


with gr.Blocks(title="Road flood watch: water finder", delete_cache=(60, KEEP), analytics_enabled=False) as demo:
    gr.Markdown(
        "# Road flood watch: try the water finder\n"
        "Add a picture of a road, or pick a sample. The model marks water in blue. Drag the line to compare."
    )
    with gr.Row():
        with gr.Column():
            picture = gr.Image(type="pil", label="Picture", sources=["upload", "clipboard"], buttons=[], height=380)
            go = gr.Button("Find water", variant="primary")
        with gr.Column():
            result = gr.ImageSlider(
                label="Water in blue", type="pil", buttons=["fullscreen"], height=380, interactive=False
            )
            answer = gr.Markdown(elem_id="answer")
    gr.Examples(
        [[str(HERE / "samples" / f)] for f, _ in SAMPLES],
        inputs=picture,
        outputs=[result, answer],
        fn=find,
        run_on_click=True,
        cache_examples=False,
        example_labels=[name for _, name in SAMPLES],
        label="Samples",
    )
    gr.Markdown(
        "**Prototype. Not for flood warnings, and not for deciding whether a road is safe to drive.** "
        "It cannot tell how deep water is. A wet lens, a dark picture or pale dry ground can fool it.\n\n"
        "In the full project, a camera's score uses only the water inside its road outline, minus what the same camera "
        "shows when the road is clear. This page skips both steps. "
        "[Code, results and limits](https://github.com/Scribbler310/road-flood-watch)\n\n"
        f"Uploaded pictures are used only for the answer and are deleted after about {KEEP // 60} minutes. "
        "Please leave out faces and number plates.\n\n"
        "Street samples: [TinyCamML dataset](https://doi.org/10.5281/zenodo.16740295), Goldstein, Farquhar and Anarde "
        "(2025), CC BY 4.0. River sample: U.S. Geological Survey. "
        "The model starts from [DINOv2](https://huggingface.co/facebook/dinov2-with-registers-base) (Apache 2.0) "
        "and was trained on the "
        "[Urban Flood Image Dataset](http://www.hydroshare.org/resource/24866122a6ee456c8f7c80aa87a9abcb), Wang "
        "(2024), and the [Image Dataset for Roadway Flooding](https://doi.org/10.17632/t395bwcvbw.1), Sazara, Cetin "
        "and Iftekharuddin (2019), both CC BY 4.0."
    )
    go.click(find, picture, [result, answer], api_name="find")
    picture.clear(lambda: (None, ""), None, [result, answer], api_visibility="private")

if __name__ == "__main__":
    demo.queue(max_size=20).launch(max_file_size="10mb", css=CSS, theme=gr.themes.Default(primary_hue="blue"))
