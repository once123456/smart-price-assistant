import logging
import os

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class CompareConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'compare'
    verbose_name = '比价识别'

    def ready(self) -> None:
        if os.environ.get('RECALL_WARMUP_ON_START', 'false').lower() != 'true':
            return
        try:
            from compare.recall.engine import warm_recall_service

            run_dummy = os.environ.get('RECALL_WARMUP_DUMMY_RETRIEVE', 'true').lower() == 'true'
            warm_recall_service(run_dummy_retrieve=run_dummy)
        except Exception as exc:
            logger.warning('recall warmup on start failed: %s', exc)
