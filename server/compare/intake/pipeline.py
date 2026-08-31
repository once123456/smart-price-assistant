"""并行识图（豆包）与主体处理（rembg 抠图），处理图落盘前不落 task.image。"""
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image

from compare.intake.llm_rec.client import chat_vision_recognize_bytes
from compare.intake.mapper import normalize_recognition_attrs
from compare.intake.recognition.config import get_subject_mode
from compare.intake.recognition.types import SubjectMode
from compare.intake.staging import load_staged
from compare.models import RecognitionTask
from compare.utils.timing import log_step

logger = logging.getLogger(__name__)


def _vision_from_bytes(raw: bytes, filename: str, task_id: str) -> dict:
    start = time.perf_counter()
    raw_attrs = chat_vision_recognize_bytes(raw, filename)
    log_step(
        'doubao_vision',
        task_id=task_id,
        elapsed_ms=(time.perf_counter() - start) * 1000,
    )
    return normalize_recognition_attrs(raw_attrs)


def _subject_from_bytes(raw: bytes, task_id: str) -> tuple[Image.Image, SubjectMode]:
    from compare.intake.recognition import prepare_subject

    start = time.perf_counter()
    img = Image.open(BytesIO(raw))
    img.load()
    if img.mode not in ('RGB', 'L'):
        img = img.convert('RGB')
    mode = get_subject_mode()
    try:
        processed, used_mode, _ = prepare_subject(img, mode=mode)
    except (FileNotFoundError, ImportError, OSError) as exc:
        logger.warning(
            'subject_preprocess fallback to original image task_id=%s mode=%s: %s',
            task_id,
            mode,
            exc,
        )
        log_step(
            'subject_preprocess_fallback',
            task_id=task_id,
            elapsed_ms=(time.perf_counter() - start) * 1000,
        )
        return img, 'none'
    log_step(
        'subject_preprocess',
        task_id=task_id,
        elapsed_ms=(time.perf_counter() - start) * 1000,
    )
    return processed, used_mode


def _image_to_jpeg_bytes(img: Image.Image) -> bytes:
    if img.mode != 'RGB':
        img = img.convert('RGB')
    buf = BytesIO()
    img.save(buf, format='JPEG', quality=95)
    return buf.getvalue()


def save_processed_image(task: RecognitionTask, img: Image.Image, filename: str) -> None:
    """将处理图写入 task.image（统一 JPEG）。"""
    stem = filename.rsplit('.', 1)[0] if '.' in filename else filename
    save_name = f'{stem}.jpg'
    jpeg_bytes = _image_to_jpeg_bytes(img)
    task.image.save(save_name, ContentFile(jpeg_bytes), save=True)


def run_parallel_recognition(
    task_id: str,
) -> tuple[dict, Image.Image, SubjectMode, str]:
    """
    从 staging 读取原图，并行豆包识图 + 主体处理。
    返回 (normalized_attrs, processed_pil_image, subject_mode, staged_filename)。
    """
    raw_bytes, filename = load_staged(task_id)

    with ThreadPoolExecutor(max_workers=2) as executor:
        fut_vision = executor.submit(_vision_from_bytes, raw_bytes, filename, task_id)
        fut_subject = executor.submit(_subject_from_bytes, raw_bytes, task_id)
        attrs = fut_vision.result()
        processed_img, subject_mode = fut_subject.result()

    return attrs, processed_img, subject_mode, filename
