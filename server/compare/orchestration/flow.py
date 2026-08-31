"""recognition-flow / mobile result 编排入口。"""
from compare.models import RecognitionTask
from compare.orchestration.bundle import (
    build_recommendation_bundle,
    get_cached_bundle,
    save_snapshot,
)
from compare.orchestration.task_sync import (
    bump_version,
    set_status,
    sync_query_item,
)


class VersionConflictError(Exception):
    pass


def _load_task(task_id: str) -> RecognitionTask:
    return RecognitionTask.objects.get(task_id=task_id)


def run_recognition_flow(task_id: str, image_url: str = '') -> dict:
    from compare.intake.recognize import recognize as intake_recognize

    task = _load_task(task_id)
    set_status(task, 'recognizing')
    task.save(update_fields=['status', 'updated_at'])
    recognition = intake_recognize(task_id, image_url)
    task.refresh_from_db()
    sync_query_item(task)
    set_status(task, 'ready')
    task.save(update_fields=['query_item_json', 'status', 'updated_at'])
    bundle = build_recommendation_bundle(task, recognition)
    save_snapshot(task, bundle)
    return bundle


def get_mobile_result(task_id: str) -> dict:
    task = _load_task(task_id)
    cached = get_cached_bundle(task)
    if cached:
        cached['status'] = task.status or cached.get('status', 'ready')
        cached['version'] = task.version or cached.get('version', 1)
        return cached
    if not (task.attributes or {}):
        return run_recognition_flow(task_id)
    from compare.intake.mapper import attrs_to_client_recognize
    from compare.intake.recognize import _image_url_for_task  # noqa: SLF001

    recognition = attrs_to_client_recognize(
        task_id,
        _image_url_for_task(task),
        task.attributes,
        task.search_key,
    )
    bundle = build_recommendation_bundle(task, recognition)
    save_snapshot(task, bundle)
    return bundle


def update_attributes_and_refresh(
    task_id: str,
    body: dict,
    client_version=None,
) -> dict:
    task = _load_task(task_id)
    if client_version is not None and task.version and client_version != task.version:
        raise VersionConflictError(
            f'版本冲突：服务端 version={task.version}，客户端 version={client_version}',
        )
    image_url = body.get('imageUrl', '')
    from compare.intake.recognize import update_attributes as intake_update

    recognition = intake_update(task_id, image_url, body)
    task.refresh_from_db()
    sync_query_item(task)
    bump_version(task)
    set_status(task, 'ready')
    task.save(update_fields=['query_item_json', 'version', 'status', 'updated_at'])
    bundle = build_recommendation_bundle(task, recognition)
    save_snapshot(task, bundle)
    return bundle
