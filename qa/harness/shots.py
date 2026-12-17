from PIL import Image
import numpy as np
from schedule import SPRITE_Y, SPRITE_XS


def save_png(fb, path):
    Image.fromarray(np.asarray(fb, dtype=np.uint8)[:, :, :3]).save(path)


def sprite_hits(fb):
    """1 per flicker sprite whose centre pixel is not background black."""
    fb = np.asarray(fb)
    return [int(fb[SPRITE_Y, x, :3].sum() > 60) for x in SPRITE_XS]
