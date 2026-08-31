"""OpenCLIP 骨干权重：与 checkpoint 同目录存放，避免首次请求在线下载。"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path

logger = logging.getLogger(__name__)

OPEN_CLIP_WEIGHTS_FILENAME = 'open_clip_model.safetensors'


def open_clip_weights_path(artifacts_dir: Path) -> Path:
    return Path(artifacts_dir) / OPEN_CLIP_WEIGHTS_FILENAME


def resolve_open_clip_pretrained(
    artifacts_dir: Path,
    pretrained_tag: str,
    *,
    model_name: str = 'ViT-B-16-SigLIP-384',
) -> str:
    """
    若 artifacts 目录已有 open_clip_model.safetensors，则作为 pretrained 本地路径；
    否则回退为标签（如 webli），由 open_clip 走网络下载。
    """
    local = open_clip_weights_path(artifacts_dir)
    if local.is_file():
        logger.info('recall: using local OpenCLIP weights %s', local)
        return str(local)
    return pretrained_tag


def download_open_clip_weights(
    artifacts_dir: Path,
    *,
    model_name: str = 'ViT-B-16-SigLIP-384',
    pretrained_tag: str = 'webli',
    force: bool = False,
) -> Path:
    """
    下载 SigLIP/webli 预训练到 artifacts_dir/open_clip_model.safetensors。
    返回最终文件路径。
    """
    import open_clip
    from open_clip.factory import download_pretrained

    artifacts_dir = Path(artifacts_dir)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    target = open_clip_weights_path(artifacts_dir)

    if target.is_file() and not force:
        return target

    cfg = open_clip.get_pretrained_cfg(model_name, pretrained_tag)
    if not cfg:
        raise ValueError(f'Unknown pretrained tag {pretrained_tag!r} for {model_name!r}')

    source = Path(download_pretrained(cfg, cache_dir=str(artifacts_dir)))
    if source.resolve() != target.resolve():
        shutil.copy2(source, target)
    return target
