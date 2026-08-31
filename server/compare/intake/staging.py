"""Upload 原图暂存：recognize 前不落 task.image，多进程可用文件 staging。"""
import os
import re
from pathlib import Path

from django.conf import settings

_TASK_ID_RE = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', re.I)


class StagingNotFound(Exception):
    pass


def _validate_task_id(task_id: str) -> None:
    if not _TASK_ID_RE.match(task_id):
        raise ValueError(f'无效 task_id: {task_id}')


def staging_dir() -> Path:
    root = Path(settings.MEDIA_ROOT) / 'tasks_staging'
    root.mkdir(parents=True, exist_ok=True)
    return root


def _guess_filename(file_obj) -> str:
    name = getattr(file_obj, 'name', None) or 'image.jpg'
    base = os.path.basename(str(name))
    if not base or base in ('.', '..'):
        return 'image.jpg'
    return base


def _staging_path(task_id: str, filename: str) -> Path:
    _validate_task_id(task_id)
    ext = Path(filename).suffix.lower() or '.jpg'
    if ext not in {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.bin'}:
        ext = '.jpg'
    return staging_dir() / f'{task_id}{ext}'


def stash_upload(task_id: str, file_obj) -> str:
    """读取上传文件并写入 staging，返回用于落盘的文件名。"""
    filename = _guess_filename(file_obj)
    data = file_obj.read()
    if not data:
        raise ValueError('上传图片为空')
    dest = _staging_path(task_id, filename)
    tmp = dest.with_suffix(dest.suffix + '.tmp')
    tmp.write_bytes(data)
    tmp.replace(dest)
    return filename


def _find_staged_path(task_id: str) -> Path | None:
    _validate_task_id(task_id)
    base = staging_dir()
    for path in base.glob(f'{task_id}.*'):
        if path.suffix == '.tmp':
            continue
        if path.is_file():
            return path
    return None


def load_staged(task_id: str) -> tuple[bytes, str]:
    """读取暂存原图，返回 (bytes, filename)。"""
    path = _find_staged_path(task_id)
    if path is None or not path.is_file():
        raise StagingNotFound(f'未找到暂存图片，请先 upload: {task_id}')
    ext = path.suffix.lower()
    if ext in ('', '.bin'):
        filename = 'image.jpg'
    elif ext == '.jpeg':
        filename = 'image.jpeg'
    else:
        filename = f'image{ext}'
    return path.read_bytes(), filename


def clear_staged(task_id: str) -> None:
    """删除该 task 的 staging 文件（幂等）。"""
    try:
        _validate_task_id(task_id)
    except ValueError:
        return
    path = _find_staged_path(task_id)
    if path is not None and path.is_file():
        path.unlink(missing_ok=True)
    tmp = staging_dir() / f'{task_id}.tmp'
    if tmp.is_file():
        tmp.unlink(missing_ok=True)
