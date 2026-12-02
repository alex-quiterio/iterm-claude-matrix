"""Green fractal backgrounds: one fixed image for the profile, and a random one per tab."""
import random

import numpy as np
from PIL import Image, ImageFilter


def _escape_time(z: np.ndarray, c, iters: int) -> tuple[np.ndarray, np.ndarray]:
    """Smooth escape counts for z -> z^2 + c. `c` is a scalar (Julia) or an array (Mandelbrot)."""
    smooth = np.zeros(z.shape)
    alive = np.ones(z.shape, dtype=bool)
    per_point = isinstance(c, np.ndarray)
    for i in range(iters):
        z[alive] = z[alive] ** 2 + (c[alive] if per_point else c)
        escaped = alive & (np.abs(z) > 4)
        smooth[escaped] = i + 1 - np.log2(np.log(np.abs(z[escaped])))
        alive &= ~escaped
    return smooth, alive


# The images stay dark on purpose: at most about a third of full brightness, so no text color
# in the palette sits close to the background behind it.
MAX_BRIGHTNESS = 0.35


def _phosphor(v: np.ndarray, blur: float) -> Image.Image:
    v = v * MAX_BRIGHTNESS
    rgb = np.dstack([(v**3) * 70, v * 255, (v**2) * 110]).astype(np.uint8)
    img = Image.fromarray(rgb)
    return Image.blend(img, img.filter(ImageFilter.GaussianBlur(blur)), 0.4)


def render_background(path: str, width: int = 3024, height: int = 1964) -> str:
    """The profile's own background: the seahorse valley of the Mandelbrot set."""
    cx, cy, span = -0.7453, 0.1127, 0.0065
    x = np.linspace(cx - span, cx + span, width)
    y = np.linspace(cy - span * height / width, cy + span * height / width, height)
    c = x[None, :] + 1j * y[:, None]
    smooth, alive = _escape_time(np.zeros_like(c), c, 600)
    v = np.where(alive, 0, smooth)
    v = (v - v[~alive].min()) / (v.max() - v[~alive].min())
    v = np.clip(v, 0, 1) ** 0.6
    _phosphor(v * (0.55 + 0.45 * np.cos(v * 40)), blur=4).save(path)
    return path


def _random_julia_c() -> complex:
    # Just outside the main cardioid of the Mandelbrot set, where Julia sets have spirals
    t = random.uniform(0, 2 * np.pi)
    edge = np.exp(1j * t) / 2 - np.exp(2j * t) / 4
    return complex(edge * random.uniform(1.0, 1.04))


def render_tab(path: str, width: int = 1512, height: int = 982) -> str:
    """A random Julia set, about a second to draw."""
    for _ in range(8):
        zoom = random.uniform(0.9, 1.5)
        rotation = random.uniform(0, 2 * np.pi)
        x = np.linspace(-1.6, 1.6, width) / zoom
        y = np.linspace(-1.6 * height / width, 1.6 * height / width, height) / zoom
        z = (x[None, :] + 1j * y[:, None]) * np.exp(1j * rotation)
        smooth, alive = _escape_time(z, _random_julia_c(), 300)
        v = np.clip(np.where(alive, 0, smooth) / 60, 0, 1) ** 0.5
        v = v * (0.55 + 0.45 * np.cos(v * random.uniform(18, 45) - random.uniform(0, 2 * np.pi)))
        if 0.08 < (v > 0.2).mean() < 0.6:  # skip near-empty or washed-out sets
            break
    _phosphor(v, blur=3).save(path)
    return path
