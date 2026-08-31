"""
向量召回引擎：路径/产物、Task 字段映射、RecallService、SPU/SKU 双表对齐。

对外 API：recall_queryset_for_task、recall_backend_name、get_recall_artifacts_dir 等。
文档见 docs/RECALL_VECTOR.md、docs/RECALL_LAYER.md、docs/RECALL_MODEL.md。
"""
from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Literal, Optional

from django.conf import settings

from compare.models import ProductSKU, ProductSPU, RecognitionTask

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

RECALL_LIMIT = 200

RuntimeStatus = Literal['ready', 'artifacts_missing', 'import_error']
VlmStatus = Literal['ok', 'partial', 'timeout', 'fail']
AnnBackend = Literal['faiss', 'numpy']

_PKG_ROOT: Optional[Path] = None
_SERVICE = None
_RUNTIME_STATUS: Optional[RuntimeStatus] = None
_LAST_RECALL_META: dict = {}


@dataclass
class RecallHit:
    """向量召回命中的 SPU 及其 SKU 报价列表。"""

    spu: ProductSPU
    skus: list[ProductSKU] = field(default_factory=list)
    recall_score: float = 0.0
    recall_source: str = 'vector'


# --- artifacts / import path ---


def get_recall_package_root() -> Path:
    global _PKG_ROOT
    if _PKG_ROOT is not None:
        return _PKG_ROOT
    custom = getattr(settings, 'RECALL_PACKAGE_ROOT', '') or ''
    if custom:
        root = Path(custom).resolve()
    else:
        root = (Path(__file__).resolve().parent / 'recall').resolve()
    _PKG_ROOT = root
    return root


def get_recall_artifacts_dir() -> Path:
    custom = getattr(settings, 'RECALL_ARTIFACTS_DIR', '') or ''
    if custom:
        return Path(custom).resolve()
    return get_recall_package_root() / 'artifacts' / 'data3_template'


def ensure_recall_on_path() -> Path:
    root = get_recall_package_root()
    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    return root


def recall_artifacts_ready() -> bool:
    """与 RecallService 实际加载项一致（权重在 data3_template/，向量索引在 index/）。"""
    art = get_recall_artifacts_dir()
    index = art / 'index'
    has_ids = (index / 'sku_ids.json').is_file() and (index / 'categories.json').is_file()
    ann = getattr(settings, 'RECALL_ANN_BACKEND', 'faiss').strip().lower()
    has_faiss = (index / 'hnsw.faiss').is_file()
    has_gallery = (index / 'gallery.npy').is_file()
    index_ok = has_ids and (has_faiss if ann in ('faiss', 'hnsw') and has_faiss else has_gallery)
    base_ok = (
        (art / 'checkpoint_best_val.pt').is_file()
        and (art / 'manifest.json').is_file()
        and index_ok
    )
    if not base_ok:
        return False
    if ann in ('faiss', 'hnsw') and not has_faiss:
        logger.warning(
            'recall engine: RECALL_ANN_BACKEND=faiss but hnsw.faiss missing; '
            'will fallback to numpy at runtime'
        )
    return True


# --- intake 字段映射（只读 Task，不 import compare.intake） ---


def vlm_status_from_attrs(attrs: dict) -> VlmStatus:
    raw = attrs.get('vlmStatus') or attrs.get('vlm_status') or ''
    if raw:
        s = str(raw).strip().lower()
        if s == 'failed':
            return 'fail'
        if s in ('ok', 'partial', 'timeout', 'fail'):
            return s  # type: ignore[return-value]
    status = (attrs.get('status') or '').strip().lower()
    if status in ('timeout', 'fail', 'failed'):
        return 'fail' if status == 'failed' else status  # type: ignore[return-value]
    return 'ok'


def build_retrieve_kwargs(
    task: RecognitionTask,
    supplement: dict | None = None,
) -> dict:
    from compare.orchestration.effective_query import build_effective_query

    effective = build_effective_query(
        task.query_item_json,
        task.attributes,
        supplement,
    )
    qi = effective['query_item']
    attrs = effective['attributes']
    category = (
        qi.get('category')
        or attrs.get('categoryL2')
        or attrs.get('category')
        or ''
    )
    brand = qi.get('brand') or attrs.get('brand') or ''
    title = (
        (task.search_key or '').strip()
        or qi.get('title')
        or attrs.get('model')
        or ''
    )
    desc_parts = [
        attrs.get('spec'),
        attrs.get('material'),
        attrs.get('color'),
        attrs.get('storage'),
        attrs.get('scene'),
    ]
    description = ' '.join(
        str(p).strip() for p in desc_parts if p and str(p).strip()
    )
    if not description:
        description = (attrs.get('description') or '')[:500]
    is_second = attrs.get('isSecondhand')
    if is_second is None:
        is_second = attrs.get('is_secondhand')
    return {
        'title': str(title),
        'brand': str(brand),
        'category': str(category),
        'description': str(description),
        'is_secondhand': is_second if isinstance(is_second, bool) else None,
        'vlm_status': vlm_status_from_attrs(attrs),
    }


# --- runtime ---


def recall_runtime_status() -> RuntimeStatus:
    global _RUNTIME_STATUS
    if _RUNTIME_STATUS is not None:
        return _RUNTIME_STATUS
    if not recall_artifacts_ready():
        logger.warning('recall engine: artifacts missing (checkpoint or gallery.npy)')
        _RUNTIME_STATUS = 'artifacts_missing'
        return _RUNTIME_STATUS
    try:
        ensure_recall_on_path()
        import torch  # noqa: F401
        import transformers  # noqa: F401  # SigLIP HFTokenizer (open_clip)
        from recall.infer import RecallService  # noqa: F401
    except Exception as exc:
        logger.warning('recall engine: import failed: %s', exc)
        _RUNTIME_STATUS = 'import_error'
        return _RUNTIME_STATUS
    _RUNTIME_STATUS = 'ready'
    return _RUNTIME_STATUS


def recall_backend_name() -> str:
    return 'vector' if recall_runtime_status() == 'ready' else 'unavailable'


def get_last_recall_meta() -> dict:
    return dict(_LAST_RECALL_META)


def recall_queryset_for_task(
    task_id: str,
    *,
    supplement: dict | None = None,
    trigger_recall: bool = False,
):
    hits, label, _meta = recall_hits_for_task(
        task_id,
        supplement=supplement,
        trigger_recall=trigger_recall,
    )
    return hits, label


def _ann_backend_from_settings() -> AnnBackend:
    raw = getattr(settings, 'RECALL_ANN_BACKEND', 'faiss').strip().lower()
    if raw == 'numpy':
        return 'numpy'
    return 'faiss'


def _recall_device() -> str | None:
    raw = getattr(settings, 'RECALL_DEVICE', '').strip()
    return raw or None


def _get_service():
    global _SERVICE
    if _SERVICE is not None:
        return _SERVICE
    ensure_recall_on_path()
    from recall.infer import RecallService

    art = get_recall_artifacts_dir()
    ann = _ann_backend_from_settings()
    ef_search = int(getattr(settings, 'RECALL_HNSW_EF_SEARCH', 64))
    _SERVICE = RecallService(
        checkpoint=art / 'checkpoint_best_val.pt',
        index_dir=art / 'index',
        manifest_path=art / 'manifest.json',
        ann_backend=ann,
        hnsw_ef_search=ef_search,
        device=_recall_device(),
    )
    return _SERVICE


def warm_recall_service(*, run_dummy_retrieve: bool = False) -> bool:
    """预加载 RecallService，避免首次 API 请求冷启动。"""
    if recall_runtime_status() != 'ready':
        logger.info('recall warmup skipped: runtime status=%s', recall_runtime_status())
        return False
    try:
        svc = _get_service()
        if run_dummy_retrieve:
            from PIL import Image

            dummy = Image.new('RGB', (64, 64), color=(128, 128, 128))
            svc.retrieve(dummy, top_k=1, vlm_status='fail')
        logger.info('recall warmup ok (dummy_retrieve=%s)', run_dummy_retrieve)
        return True
    except Exception as exc:
        logger.warning('recall warmup failed: %s', exc)
        return False


def task_image_path(task: RecognitionTask) -> Optional[Path]:
    if not task.image:
        return None
    path = Path(task.image.path)
    return path if path.is_file() else None


def _load_spu_hits(
    spu_order: list[str],
    score_map: dict[str, float],
    *,
    max_spu_hits: int | None = None,
) -> list[RecallHit]:
    """按 Gallery 顺序加载 SPU + 关联 SKU。"""
    spu_cap = max_spu_hits if max_spu_hits is not None else RECALL_LIMIT
    spus = ProductSPU.objects.filter(spu_id__in=spu_order)
    spu_by_ext = {s.spu_id: s for s in spus}
    spu_pks = [s.pk for s in spus]
    skus_qs = (
        ProductSKU.objects.filter(spu_id__in=spu_pks)
        .select_related('spu')
        .order_by('price', 'id')
    )
    skus_by_spu_pk: dict[int, list[ProductSKU]] = {}
    for sku in skus_qs:
        skus_by_spu_pk.setdefault(sku.spu_id, []).append(sku)

    hits: list[RecallHit] = []
    for spu_ext in spu_order:
        spu = spu_by_ext.get(spu_ext)
        if not spu:
            continue
        sku_list = skus_by_spu_pk.get(spu.pk, [])
        if not sku_list:
            continue
        hits.append(
            RecallHit(
                spu=spu,
                skus=sku_list,
                recall_score=score_map.get(spu_ext, 0.0),
                recall_source='vector',
            )
        )
        if len(hits) >= spu_cap:
            break
    return hits


def recall_hits_for_task(
    task_id: str,
    top_k: Optional[int] = None,
    *,
    supplement: dict | None = None,
    trigger_recall: bool = False,
) -> tuple[list[RecallHit], str, dict]:
    global _LAST_RECALL_META

    status = recall_runtime_status()
    if status != 'ready':
        label = 'vector(unavailable)'
        meta = {'recallStatus': status, 'recallBackend': 'unavailable'}
        _LAST_RECALL_META = meta
        return [], label, meta

    task = RecognitionTask.objects.filter(task_id=task_id).first()
    if not task:
        label = 'vector(no_task)'
        meta = {'recallStatus': 'no_task'}
        _LAST_RECALL_META = meta
        return [], label, meta

    image_path = task_image_path(task)
    if not image_path:
        logger.warning('recall engine: task %s has no image file', task_id)
        label = 'vector(no_image)'
        meta = {'recallStatus': 'no_image'}
        _LAST_RECALL_META = meta
        return [], label, meta

    from PIL import Image

    from compare.utils.timing import log_step

    fields = build_retrieve_kwargs(task, supplement)
    k = top_k if top_k is not None else int(getattr(settings, 'RECALL_TOP_K', 200))
    k = max(1, min(k, RECALL_LIMIT))

    t_total = time.perf_counter()
    t_init = time.perf_counter()
    svc = _get_service()
    log_step(
        'recall_init',
        task_id=task_id,
        elapsed_ms=(time.perf_counter() - t_init) * 1000,
    )

    with Image.open(image_path) as img:
        out = svc.retrieve(
            img,
            title=fields['title'],
            brand=fields['brand'],
            category=fields['category'],
            description=fields['description'],
            is_secondhand=fields['is_secondhand'],
            top_k=k,
            vlm_status=fields['vlm_status'],
        )

    candidates = out.get('candidates') or []
    engine_meta = dict(out.get('meta') or {})
    latency = engine_meta.get('latency_ms') or {}
    log_step(
        'recall_encode',
        task_id=task_id,
        elapsed_ms=float(latency.get('encode_ms') or 0),
    )
    log_step(
        'recall_ann',
        task_id=task_id,
        elapsed_ms=float(latency.get('ann_ms') or 0),
    )

    if not candidates:
        log_step(
            'recall_engine',
            task_id=task_id,
            elapsed_ms=(time.perf_counter() - t_total) * 1000,
        )
        label = 'vector(empty)'
        meta = {
            'recallStatus': 'empty',
            'query_mode': engine_meta.get('query_mode'),
            **engine_meta,
        }
        _LAST_RECALL_META = meta
        return [], label, meta

    spu_order = [c.get('spu_id') or c['sku_id'] for c in candidates]
    score_map = {
        (c.get('spu_id') or c['sku_id']): float(c['score']) for c in candidates
    }
    t_db = time.perf_counter()
    hits = _load_spu_hits(spu_order, score_map, max_spu_hits=k)
    log_step(
        'recall_db',
        task_id=task_id,
        elapsed_ms=(time.perf_counter() - t_db) * 1000,
    )
    log_step(
        'recall_engine',
        task_id=task_id,
        elapsed_ms=(time.perf_counter() - t_total) * 1000,
    )

    from compare.orchestration.effective_query import build_effective_query
    from compare.recall.multi_path import recall_with_multi_path

    effective = build_effective_query(
        task.query_item_json, task.attributes, supplement,
    )
    recognition_text = ' '.join(
        str(p).strip()
        for p in (
            fields.get('title'),
            fields.get('brand'),
            fields.get('category'),
            fields.get('description'),
            (task.search_key or '').strip(),
        )
        if p and str(p).strip()
    )
    anchor = effective.get('anchor_category') or ''
    if not anchor:
        attrs = effective.get('attributes') or {}
        anchor = (
            str(attrs.get('categoryL2') or attrs.get('category') or '').strip()
        )
    hits, mp_label = recall_with_multi_path(
        hits,
        supplement=supplement,
        anchor_category=anchor,
        trigger_recall=trigger_recall,
        recognition_text=recognition_text,
    )

    query_mode = engine_meta.get('query_mode', 'unknown')
    ann = engine_meta.get('ann_backend', 'numpy')
    label = mp_label if mp_label != 'vector' else f'vector({query_mode})'
    meta = {
        'recallStatus': 'ok',
        'query_mode': query_mode,
        'gallery_hits': len(candidates),
        'db_hits': len(hits),
        'ann_backend': ann,
        'recall_paths': mp_label,
        **engine_meta,
    }
    _LAST_RECALL_META = meta
    return hits, label, meta


def recall_goods_for_task(
    task_id: str,
    top_k: Optional[int] = None,
) -> tuple[list, str, dict]:
    """兼容旧名：返回 RecallHit 列表。"""
    return recall_hits_for_task(task_id, top_k=top_k)
