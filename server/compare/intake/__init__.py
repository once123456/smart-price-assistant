"""
识物入库流水线：上传 → 识别 → 属性更新。

智能卡片与商品召回见 compare.recall。
"""
from compare.intake.recognize import recognize, update_attributes
from compare.intake.upload import create_task_from_upload

__all__ = [
    'create_task_from_upload',
    'recognize',
    'update_attributes',
]
