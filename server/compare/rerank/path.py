"""将 compare/rerank/vendor 加入 sys.path，供 import rerank / schemas。"""
import sys
from pathlib import Path
from typing import Optional

_VENDOR_DIRNAME = 'vendor'
_REC_ROOT: Optional[Path] = None


def get_default_vendor_root() -> Path:
    return (Path(__file__).resolve().parent / _VENDOR_DIRNAME).resolve()


def get_rec_root() -> Path:
    global _REC_ROOT
    if _REC_ROOT is not None:
        return _REC_ROOT
    from django.conf import settings

    custom = getattr(settings, 'REC_ROOT', '') or ''
    if custom:
        root = Path(custom).resolve()
    else:
        root = get_default_vendor_root()
    _REC_ROOT = root
    return root


def ensure_rec_on_path() -> Path:
    root = get_rec_root()
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    return root
