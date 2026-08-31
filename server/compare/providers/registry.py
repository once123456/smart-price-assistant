"""根据 settings/env 选择 Provider 实现。见 docs/PROVIDER_PLUGGABLE.md。"""
import logging

from django.conf import settings

from compare.intake.llm_rec.config import is_doubao_configured
from compare.providers.alignment_scorer import (
    HttpAlignmentScorer,
    NoOpAlignmentScorer,
    RuleAlignmentScorer,
)
from compare.providers.capability_config import (
    llm_enabled,
    provider_http_timeout,
    provider_http_url,
    provider_mode,
)
from compare.providers.home_personalizer import (
    AlignmentHomePersonalizer,
    HttpHomePersonalizer,
    RuleHomePersonalizer,
)
from compare.providers.http_agents import (
    HttpNlParser,
    HttpPurchasePlanAgent,
    HttpVisionRecognizer,
)
from compare.providers.nl_parser import LlmNlParser, RuleNlParser
from compare.providers.price_forecast import NullPriceForecast, RulePriceForecast
from compare.providers.platform_selection_agent import (
    LlmPlatformSelectionProvider,
    RulePlatformSelectionProvider,
)
from compare.providers.purchase_plan_agent import (
    LlmPurchasePlanProvider,
    RulePurchasePlanProvider,
)
from compare.providers.recommend_ranker import HttpRecommendRanker, RuleRecommendRanker
from compare.providers.vision_recognizer import DoubaoVisionRecognizer
from compare.rerank.ranker import RecAlignmentScorer, RecRecommendRanker
from compare.rerank.service import rec_rerank_enabled

logger = logging.getLogger(__name__)


def _llm_enabled() -> bool:
    return llm_enabled()


def _warn_unimplemented_http(provider_label: str, url: str) -> None:
    logger.warning(
        '%s URL is set (%s) but HTTP provider is not implemented; using fallback',
        provider_label,
        url,
    )


def get_vision_recognizer():
    mode = provider_mode('vision', 'doubao' if getattr(settings, 'USE_REAL_VISION', False) else '')
    if mode == 'http':
        url = provider_http_url('vision')
        if url:
            return HttpVisionRecognizer(url, timeout=provider_http_timeout('vision', 120))
        logger.warning('VISION_PROVIDER=http 但 VISION_HTTP_URL 为空，回退豆包')

    if mode in ('', 'doubao') and getattr(settings, 'USE_REAL_VISION', False) and is_doubao_configured():
        return DoubaoVisionRecognizer()

    raise RuntimeError(
        '视觉识物未配置：设置 USE_REAL_VISION=true + 豆包 .env，'
        '或 VISION_PROVIDER=http + VISION_HTTP_URL',
    )


def get_nl_parser():
    mode = provider_mode('nl_parser')
    if mode == 'http':
        url = provider_http_url('nl_parser')
        if url:
            return HttpNlParser(url, timeout=provider_http_timeout('nl_parser'))
        logger.warning('NL_PARSER_PROVIDER=http 但 NL_PARSER_HTTP_URL 为空，回退规则')

    if mode == 'rules':
        return RuleNlParser()

    if mode in ('openai', 'llm') or (not mode and _llm_enabled()):
        if _llm_enabled():
            return LlmNlParser()
        if mode in ('openai', 'llm'):
            logger.warning('NL_PARSER_PROVIDER=%s 但 LLM 未配置，回退规则', mode)

    return RuleNlParser()


def get_alignment_scorer():
    """供首页 AlignmentHomePersonalizer 使用；由 ENABLE_HOME_PERSONALIZED 控制。"""
    if not getattr(settings, 'ENABLE_HOME_PERSONALIZED', False):
        return NoOpAlignmentScorer()

    backend = getattr(settings, 'ALIGNMENT_BACKEND', 'rule')
    if backend == 'http':
        try:
            return HttpAlignmentScorer()
        except NotImplementedError:
            url = getattr(settings, 'ALIGNMENT_HTTP_URL', '') or ''
            _warn_unimplemented_http('ALIGNMENT_HTTP', url or 'ALIGNMENT_BACKEND=http')

    if rec_rerank_enabled():
        return RecAlignmentScorer()
    return RuleAlignmentScorer()


def get_recommend_ranker():
    """比价列表综合推荐：HTTP 自研 > rec RerankService > 规则 stub。"""
    mode = provider_mode('recommend_rank')
    url = provider_http_url('recommend_rank') or getattr(settings, 'RECOMMEND_RANK_HTTP_URL', '') or ''
    if mode == 'http' or url:
        if url:
            try:
                return HttpRecommendRanker(url)
            except NotImplementedError:
                _warn_unimplemented_http('RECOMMEND_RANK_HTTP', url)
        else:
            logger.warning('RECOMMEND_RANK HTTP 模式但 URL 为空')

    if rec_rerank_enabled():
        return RecRecommendRanker()
    return RuleRecommendRanker()


def get_home_personalizer():
    """首页个性化：HOME_PERSONALIZED_HTTP_URL > ENABLE_HOME_PERSONALIZED(Alignment) > 规则 stub。"""
    url = provider_http_url('home_personalized') or getattr(settings, 'HOME_PERSONALIZED_HTTP_URL', '') or ''
    if url:
        try:
            return HttpHomePersonalizer(url)
        except NotImplementedError:
            _warn_unimplemented_http('HOME_PERSONALIZED_HTTP', url)

    if getattr(settings, 'ENABLE_HOME_PERSONALIZED', False):
        return AlignmentHomePersonalizer()
    return RuleHomePersonalizer()


def get_price_forecast_provider():
    """价格预测虚线：默认 rule 占位。"""
    if getattr(settings, 'ENABLE_PRICE_FORECAST', False):
        return RulePriceForecast()
    return NullPriceForecast()


def get_purchase_plan_provider():
    """购买决策：HTTP Agent > LLM > 规则。"""
    mode = provider_mode('purchase_plan')
    if mode == 'http':
        url = provider_http_url('purchase_plan') or getattr(settings, 'PURCHASE_PLAN_AGENT_URL', '') or ''
        if url:
            return HttpPurchasePlanAgent(url, timeout=provider_http_timeout('purchase_plan'))

    if mode in ('openai', 'llm') or (not mode and _llm_enabled()):
        if _llm_enabled():
            return LlmPurchasePlanProvider()
        if mode in ('openai', 'llm'):
            logger.warning('PURCHASE_PLAN_PROVIDER=%s 但 LLM 未配置，回退规则', mode)

    if mode == 'rule':
        return RulePurchasePlanProvider()

    url = getattr(settings, 'PURCHASE_PLAN_AGENT_URL', '') or ''
    if url:
        return HttpPurchasePlanAgent(url, timeout=provider_http_timeout('purchase_plan'))

    return RulePurchasePlanProvider()


def get_platform_selection_provider():
    """平台选择 AI 说明：LLM > 规则。"""
    mode = provider_mode('platform_selection')
    if mode == 'rules':
        return RulePlatformSelectionProvider()
    if mode in ('openai', 'llm') or (not mode and _llm_enabled()):
        if _llm_enabled():
            return LlmPlatformSelectionProvider()
    return RulePlatformSelectionProvider()


def nl_provider_name() -> str:
    return get_nl_parser().name
