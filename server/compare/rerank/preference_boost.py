"""软偏好后处理加权（仅 vendor RuleScorer 未覆盖的 NL preferences）。"""
from __future__ import annotations

import re
from typing import Any, Dict, List

# 已由 supplement_to_rec_preferences → vendor RuleScorer 处理的键，避免重复加权
_VENDOR_MAPPED_PREFS = frozenset({'gift', 'value_for_money', 'self_operated'})


def _title(item: dict) -> str:
    return (item.get('title') or item.get('name') or '').strip()


def _pref_weight(preferences: Dict[str, float], key: str) -> float:
    try:
        return max(0.0, min(1.0, float(preferences.get(key) or 0)))
    except (TypeError, ValueError):
        return 0.0


def _boost_score(item: dict, preferences: Dict[str, float]) -> float:
    title = _title(item)
    score = 0.0

    lightweight_w = _pref_weight(preferences, 'lightweight')
    if lightweight_w > 0 and re.search(r'轻薄|便携|轻量|超薄', title):
        score += 0.12 * lightweight_w

    camera_w = _pref_weight(preferences, 'camera_focus')
    if camera_w > 0 and re.search(r'拍照|影像|相机|摄像|徕卡|蔡司', title):
        score += 0.12 * camera_w

    return score


def apply_preference_boost(
    items: List[dict],
    preferences: Dict[str, Any] | None,
) -> List[dict]:
    if not items or not preferences:
        return items
    prefs = {
        k: float(v)
        for k, v in preferences.items()
        if k not in _VENDOR_MAPPED_PREFS and v is not None
    }
    if not prefs:
        return items
    scored = [(it, _boost_score(it, prefs)) for it in items]
    if not any(s > 0 for _, s in scored):
        return items
    scored.sort(key=lambda x: x[1], reverse=True)
    return [it for it, _ in scored]
