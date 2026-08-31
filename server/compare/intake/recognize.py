from compare.models import RecognitionTask
from compare.intake.mapper import (
    attrs_to_client_recognize,
    build_search_key,
    merge_client_into_attrs,
    normalize_recognition_attrs,
)


def _image_url_for_task(task: RecognitionTask, image_url: str = '') -> str:
    if image_url:
        return image_url
    if task.image:
        return task.image.url
    return ''


def _enrich_query_item(
    task: RecognitionTask,
    attrs: dict,
    image_url_override: str = '',
) -> dict:
    from compare.orchestration.query_item import build_query_item

    # 统一由 build_query_item 生成（包含 categoryL1/L2/L3），并保持 image 为相对 /media/... 路径。
    # image_url_override 保留入参仅为兼容旧调用，但不再写入 query_item_json。
    _ = (attrs, image_url_override)
    return build_query_item(task)


def _persist_recognition(task: RecognitionTask, attrs: dict, image_url: str = '') -> dict:
    import time

    from compare.utils.timing import log_step

    start = time.perf_counter()
    normalized = normalize_recognition_attrs(attrs)
    task.attributes = normalized
    task.search_key = build_search_key(normalized)
    task.query_item_json = _enrich_query_item(task, normalized, image_url)
    task.status = RecognitionTask.STATUS_READY
    task.save(update_fields=[
        'attributes', 'search_key', 'query_item_json', 'status', 'updated_at',
    ])
    log_step('result_process', task_id=str(task.task_id), elapsed_ms=(time.perf_counter() - start) * 1000)
    return attrs_to_client_recognize(
        task.task_id,
        _image_url_for_task(task, image_url),
        normalized,
        task.search_key,
    )


def recognize(task_id: str, image_url: str = '') -> dict:
    """根据 taskId 并行识图+主体处理，落盘处理图并持久化属性。"""
    from compare.intake.pipeline import run_parallel_recognition, save_processed_image
    from compare.intake.staging import clear_staged

    task = RecognitionTask.objects.get(task_id=task_id)
    task.status = RecognitionTask.STATUS_RECOGNIZING
    task.save(update_fields=['status', 'updated_at'])

    try:
        attrs, processed_img, _, staged_filename = run_parallel_recognition(task_id)
        save_processed_image(task, processed_img, staged_filename)
        clear_staged(task_id)
        return _persist_recognition(task, attrs, image_url)
    except Exception:
        task.status = RecognitionTask.STATUS_FAILED
        task.save(update_fields=['status', 'updated_at'])
        clear_staged(task_id)
        raise


def update_attributes(task_id: str, image_url: str, body: dict) -> dict:
    """合并客户端属性更新并刷新 search_key。"""
    task = RecognitionTask.objects.get(task_id=task_id)
    attrs = merge_client_into_attrs(task.attributes, body)
    return _persist_recognition(task, attrs, image_url)
