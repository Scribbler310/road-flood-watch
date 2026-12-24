import io

from collect_caltrans import usable
from PIL import Image


def jpeg(color):
    buf = io.BytesIO()
    Image.new("RGB", (320, 260), color).save(buf, "JPEG")
    return buf.getvalue()


def test_only_real_pictures_are_kept():
    assert usable(jpeg("gray"))
    assert not usable(jpeg("white"))  # the "Temporarily Unavailable" card is mostly white
    assert not usable(b"<html>error</html>")
