"""RecognitionTask 图片 → 豆包识图 → 归一化 attributes。"""
from compare.intake.llm_rec.client import DoubaoVisionError, chat_vision_recognize
from compare.intake.mapper import normalize_recognition_attrs
from compare.utils.timing import log_step


def recognize_task_image(task) -> dict:
    if not task.image:
        raise DoubaoVisionError('任务缺少上传图片')
    image_path = task.image.path
    import time

    start = time.perf_counter()
    raw = chat_vision_recognize(image_path)
    log_step('doubao_vision', task_id=str(getattr(task, 'task_id', '') or ''), elapsed_ms=(time.perf_counter() - start) * 1000)
    return normalize_recognition_attrs(raw)
