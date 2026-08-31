import cv2
import numpy as np
from PIL import Image

from .config import (
    DENOISE_H,
    DENOISE_H_COLOR,
    DENOISE_SEARCH_WINDOW,
    DENOISE_TEMPLATE_WINDOW,
)


def denoise_opencv(img: Image.Image) -> Image.Image:
    """Apply fastNlMeans denoising; returns original image on failure."""
    try:
        arr = np.array(img.convert("RGB"))
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
        denoised = cv2.fastNlMeansDenoisingColored(
            bgr,
            None,
            DENOISE_H,
            DENOISE_H_COLOR,
            DENOISE_TEMPLATE_WINDOW,
            DENOISE_SEARCH_WINDOW,
        )
        rgb = cv2.cvtColor(denoised, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb)
    except Exception:
        return img
