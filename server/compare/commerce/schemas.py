"""跨平台比价统一数据结构。"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class UserStateSummary:
    device_id: str
    is_member: Dict[str, bool] = field(default_factory=dict)
    is_new_user: Dict[str, bool] = field(default_factory=dict)
    claimed_keys: List[str] = field(default_factory=list)
    used_keys: List[str] = field(default_factory=list)
    cart_subtotal: float = 0.0

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class TimeContext:
    now_iso: str
    timezone: str = 'Asia/Shanghai'

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PromotionOption:
    promotion_key: str
    promotion_id: int
    promotion_model: str
    title: str
    discount_amount: float
    threshold_amount: Optional[float]
    is_stackable: bool
    is_claim_required: bool
    effective_status: str
    claimed: bool
    opted_out: bool
    usable: bool
    blocked_reason: str = ''
    required_action: str = ''

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class UnifiedPlatformOffer:
    platform_key: str
    platform_label: str
    product_id: str
    list_price: float
    coupon_price: Optional[float]
    final_reachable_price: Optional[float]
    reachable: bool
    best_promotion_titles: List[str] = field(default_factory=list)
    blocked_reasons: List[str] = field(default_factory=list)
    required_actions: List[str] = field(default_factory=list)
    shop_name: str = ''
    promotions: List[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PlatformComparisonItem:
    platform: str
    final_price: float
    theoretical_price: float
    reachable: bool
    reason: str = ''

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class BestOfferSummary:
    recommended_platform: str
    best_theoretical_price: float
    best_reachable_price: float
    comparison: List[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            'recommended_platform': self.recommended_platform,
            'best_theoretical_price': self.best_theoretical_price,
            'best_reachable_price': self.best_reachable_price,
            'comparison': self.comparison,
        }


@dataclass
class PurchaseStep:
    order: int
    title: str
    detail: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PurchaseDecision:
    decision: str
    recommended_platform: str
    summary: str
    why: List[str] = field(default_factory=list)
    steps: List[dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class PlatformAiDecision:
    recommended_platform: str
    summary: str
    why: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def promo_state_key(platform_key: str, promotion_model: str, promotion_id: int) -> str:
    return f'{platform_key}:{promotion_model}:{promotion_id}'
