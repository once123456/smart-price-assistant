import os

from .config import REMBG_MODEL_DIR, REMBG_MODEL_FILE

os.environ.setdefault('U2NET_HOME', str(REMBG_MODEL_DIR.resolve()))
os.environ.setdefault('MODEL_CHECKSUM_DISABLED', '1')

_rembg_session = None


def _require_rembg_model() -> None:
    if not REMBG_MODEL_FILE.is_file():
        raise FileNotFoundError(
            f'rembg model not found: {REMBG_MODEL_FILE}. '
            'Place u2net.onnx under recognition/weights/rembg/',
        )


def get_rembg_session():
    global _rembg_session
    _require_rembg_model()
    if _rembg_session is None:
        from rembg import new_session

        _rembg_session = new_session('u2net')
    return _rembg_session


def preload_rembg() -> None:
    get_rembg_session()
