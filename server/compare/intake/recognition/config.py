"""Paths and defaults for rembg subject extraction."""
import os
from pathlib import Path

from .types import SubjectMode

PACKAGE_ROOT = Path(__file__).resolve().parent
WEIGHTS_DIR = PACKAGE_ROOT / 'weights'
REMBG_MODEL_DIR = WEIGHTS_DIR / 'rembg'
REMBG_MODEL_FILE = REMBG_MODEL_DIR / 'u2net.onnx'

DENOISE_H = 10
DENOISE_H_COLOR = 10
DENOISE_TEMPLATE_WINDOW = 7
DENOISE_SEARCH_WINDOW = 21


def get_enable_denoise() -> bool:
    raw = os.environ.get('INTAKE_ENABLE_DENOISE', 'true').strip().lower()
    return raw not in ('0', 'false', 'no', 'off')


def get_subject_mode() -> SubjectMode:
    raw = os.environ.get('INTAKE_SUBJECT_MODE', 'rembg').strip().lower()
    if raw in ('rembg', 'none'):
        return raw  # type: ignore[return-value]
    if raw == 'yolo':
        return 'rembg'
    return 'rembg'
