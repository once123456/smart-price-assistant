from pathlib import Path
from typing import Dict, Tuple, Union

from PIL import Image

from .config import get_enable_denoise
from .rembg_step import extract_subject
from .types import ProcessResult, StageName, SubjectMode


def _load_rgb(source: Union[str, Path, Image.Image]) -> Image.Image:
    if isinstance(source, Image.Image):
        return source.convert('RGB')
    return Image.open(source).convert('RGB')


def _rembg_then_denoise(img: Image.Image, *, enable_denoise: bool) -> Tuple[Image.Image, list[StageName]]:
    stages: list[StageName] = ['rembg']
    out = extract_subject(img)
    if enable_denoise:
        from .denoise import denoise_opencv

        out = denoise_opencv(out)
        stages.append('denoise')
    return out, stages


def process_image(
    source: Union[str, Path, Image.Image],
    *,
    enable_denoise: bool | None = None,
) -> ProcessResult:
    """rembg 抠图，可选 OpenCV 去噪。"""
    if enable_denoise is None:
        enable_denoise = get_enable_denoise()
    img = _load_rgb(source)
    out, stages = _rembg_then_denoise(img, enable_denoise=enable_denoise)
    return ProcessResult(image=out, stages_applied=stages)


def prepare_subject(
    img: Image.Image,
    mode: SubjectMode,
    *,
    enable_denoise: bool | None = None,
) -> Tuple[Image.Image, SubjectMode, Dict[str, Path]]:
    """
    主体处理：rembg 抠出商品图（可选去噪）；none 返回原图。
    物品识别由上游豆包 Vision 完成，本包只做图像抠图。
    """
    if mode == 'none':
        return img, 'none', {}
    if enable_denoise is None:
        enable_denoise = get_enable_denoise()
    out, _ = _rembg_then_denoise(img.convert('RGB'), enable_denoise=enable_denoise)
    return out, 'rembg', {}
