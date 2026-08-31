"""API 处理耗时监控：仅统计服务端处理时间，不含用户输入/网络往返。"""
import json
import logging
import time
from functools import wraps

logger = logging.getLogger('compare.timing')

# metric_key → 用户场景说明（控制台 [TIMING] 第二列）
METRIC_LABELS = {
    'recognition_flow': '确认识别→结果页(BFF)',
    'recognize': '确认识别→结果页(旧)',
    'upload_media': '确认识别→图片上传&落盘',
    'doubao_vision': '图片→豆包识图→原始JSON',
    'subject_preprocess': '图片→主体检测/抠图',
    'result_process': '模型结果→归一化&持久化JSON',
    'attributes_apply': '属性更新(旧PATCH)',
    'mobile_attributes_apply': 'AI/编辑→应用修改(BFF)',
    'products_list': '立即比价→商品列表',
    'price_trend': '商品详情→价格走势',
    'purchase_plan': '商品详情→购买方案',
    'platform_summary': '平台选择→总结页',
    'platform_llm_enrich': '平台选择→LLM说明',
    'recall_init': '召回→服务初始化',
    'recall_engine': '召回→向量检索(总)',
    'recall_encode': '召回→Query编码',
    'recall_ann': '召回→FAISS检索',
    'recall_db': '召回→DB对齐',
}


def _task_id_from_request(request, kwargs=None):
    if kwargs and kwargs.get('task_id'):
        return str(kwargs['task_id'])
    if hasattr(request, 'GET') and request.GET.get('taskId'):
        return request.GET.get('taskId')
    try:
        # 注意：multipart/form-data（如 /upload）在读取 request.FILES 后，再访问 request.body
        # 会触发 RawPostDataException，导致接口 500。此处必须安全兜底。
        if request.body:
            body = json.loads(request.body.decode('utf-8'))
            return body.get('taskId') or body.get('task_id') or ''
    except Exception:  # noqa: BLE001 - 兼容 Django RawPostDataException 等
        pass
    return ''


def log_timing(metric_key: str, request, elapsed_ms: float, status_code: int, kwargs=None):
    label = METRIC_LABELS.get(metric_key, metric_key)
    task_id = _task_id_from_request(request, kwargs) or '-'
    path = getattr(request, 'path', '-') if request is not None else '-'
    method = getattr(request, 'method', '-') if request is not None else '-'
    logger.info(
        '[TIMING] %s | %s %s | %.1fms | status=%s | taskId=%s',
        label,
        method,
        path,
        elapsed_ms,
        status_code,
        task_id,
    )


def log_step(metric_key: str, *, task_id: str = '', elapsed_ms: float, status_code: int = 200):
    """用于非 HTTP 视图上下文的分段计时输出。"""
    log_timing(metric_key, None, elapsed_ms, status_code, {'task_id': task_id} if task_id else None)


def _timing_enabled() -> bool:
    import os
    return os.environ.get('API_TIMING', 'true').lower() == 'true'


def timed_view(metric_key: str):
    """装饰 Django 视图：在 finally 中输出耗时。"""

    def decorator(view_func):
        if not _timing_enabled():
            return view_func

        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            start = time.perf_counter()
            status_code = 500
            try:
                response = view_func(request, *args, **kwargs)
                status_code = getattr(response, 'status_code', 200)
                return response
            finally:
                elapsed_ms = (time.perf_counter() - start) * 1000
                log_timing(metric_key, request, elapsed_ms, status_code, kwargs)

        return wrapper

    return decorator
