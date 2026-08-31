"""任务状态与 query_item 同步。"""
from compare.models import RecognitionTask
from compare.orchestration.query_item import build_query_item
from compare.providers.base import inference_meta


def sync_query_item(task: RecognitionTask) -> dict:
    qi = build_query_item(task)
    task.query_item_json = qi
    return qi


def bump_version(task: RecognitionTask) -> int:
    task.version = (task.version or 0) + 1
    return task.version


def set_status(task: RecognitionTask, status: str) -> None:
    task.status = status


def build_meta_for_task(task: RecognitionTask) -> dict:
    from compare.home.personalized import home_personalizer_name
    from compare.providers.registry import (
        get_alignment_scorer,
        get_vision_recognizer,
        nl_provider_name,
    )

    vision = get_vision_recognizer().name
    alignment = get_alignment_scorer().name
    meta = inference_meta(
        vision=vision,
        alignment=alignment,
        nl=nl_provider_name(),
    )
    meta['homePersonalizer'] = home_personalizer_name()
    return meta
