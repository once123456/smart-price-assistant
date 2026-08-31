import uuid

from compare.models import RecognitionTask
from compare.intake.staging import stash_upload


def create_task_from_upload(image_file) -> str:
    """创建识别任务并暂存原图字节，不落 task.image，返回 taskId。"""
    task_id = str(uuid.uuid4())
    RecognitionTask.objects.create(task_id=task_id)
    stash_upload(task_id, image_file)
    return task_id
