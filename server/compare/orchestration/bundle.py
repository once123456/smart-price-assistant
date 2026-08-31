"""聚合 MobileResultBundle。见 docs/ARCHITECTURE.md#mobile-bff-api."""
from compare.models import RecognitionTask
from compare.recall import fetch_smart_cards
from compare.orchestration.task_sync import build_meta_for_task


def build_recommendation_bundle(task: RecognitionTask, recognition: dict) -> dict:
    task_id = task.task_id
    attrs = task.attributes or {}
    cards = fetch_smart_cards(task_id, attrs)

    return {
        'taskId': task_id,
        'status': task.status or 'ready',
        'version': task.version or 1,
        'recognition': recognition,
        'cards': cards,
        '_meta': build_meta_for_task(task),
    }


def save_snapshot(task: RecognitionTask, bundle: dict) -> None:
    task.result_snapshot_json = bundle
    task.save(update_fields=['result_snapshot_json', 'updated_at'])


def get_cached_bundle(task: RecognitionTask):
    snap = task.result_snapshot_json or {}
    if snap.get('taskId') == task.task_id and snap.get('recognition'):
        return snap
    return None
