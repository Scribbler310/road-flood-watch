"""Can the camera see the road at all? Three simple checks, so a blind camera says "not sure" and not "clear"."""

import cv2
import numpy as np
from PIL import Image

WIDTH = 480
BLACK = 0.4  # share of the road that may be nearly black
SHARP = 0.5  # share of the camera's usual sharpness that must be left
MOVED = 0.04  # shift, as a share of the picture's width


def small(im: Image.Image) -> np.ndarray:
    return np.asarray(im.convert("L").resize((WIDTH, round(WIDTH * im.height / im.width)), Image.Resampling.BILINEAR))


def sharpness(gray: np.ndarray) -> float:
    return float(np.abs(cv2.Laplacian(gray.astype("float32"), cv2.CV_32F)).mean())


def shift(a: np.ndarray, b: np.ndarray) -> float | None:
    """How far the view moved between two pictures, as a share of the width. None when too little matches to tell."""
    orb = cv2.ORB_create(1000)
    (ka, da), (kb, db) = orb.detectAndCompute(a, None), orb.detectAndCompute(b, None)
    if da is None or db is None:
        return None
    m = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True).match(da, db)
    if len(m) < 20:
        return None
    pa = np.float32([ka[x.queryIdx].pt for x in m])
    pb = np.float32([kb[x.trainIdx].pt for x in m])
    fit, ok = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=4)
    if fit is None or ok.sum() < 20:
        return None
    h, w = a.shape
    corners = np.float32([[0, 0], [w, 0], [0, h], [w, h], [w / 2, h / 2]])
    moved = corners @ fit[:, :2].T + fit[:, 2] - corners
    return float(np.median(np.hypot(*moved.T)) / w)


def problem(gray: np.ndarray, road: np.ndarray, usual_sharpness: float | None) -> str | None:
    """Why this picture cannot be trusted, or None."""
    on = cv2.resize(road.astype("uint8"), gray.shape[::-1], interpolation=cv2.INTER_NEAREST).astype(bool)
    if on.any() and (gray[on] < 20).mean() > BLACK:
        return "too dark to see the road"
    if usual_sharpness and sharpness(gray) < SHARP * usual_sharpness:
        return "blurred or blocked lens"
    return None
