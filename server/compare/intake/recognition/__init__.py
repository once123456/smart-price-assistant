"""rembg 商品抠图 + 可选 OpenCV 去噪（识物属性由 intake/llm_rec 豆包完成）."""

from typing import TYPE_CHECKING

from .config import REMBG_MODEL_FILE, get_enable_denoise, get_subject_mode
from .types import ProcessResult, SubjectMode

if TYPE_CHECKING:
    from .pipeline import prepare_subject, process_image
    from .rembg_step import extract_subject
    from .weights import preload_rembg

__all__ = [
    'ProcessResult',
    'REMBG_MODEL_FILE',
    'SubjectMode',
    'extract_subject',
    'get_enable_denoise',
    'get_subject_mode',
    'preload_rembg',
    'prepare_subject',
    'process_image',
]


def __getattr__(name: str):
    if name in ('prepare_subject', 'process_image'):
        from .pipeline import prepare_subject, process_image

        return prepare_subject if name == 'prepare_subject' else process_image
    if name == 'extract_subject':
        from .rembg_step import extract_subject

        return extract_subject
    if name == 'preload_rembg':
        from .weights import preload_rembg

        return preload_rembg
    raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
