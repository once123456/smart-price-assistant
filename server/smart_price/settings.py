"""
Django settings for smart_price project (API server).
"""
from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parent.parent

# 本地 .env（server/.env、compare/llm/.env），不提交 Git
try:
    from compare.llm.env_loader import load_env_files
    load_env_files()
except Exception:
    pass

SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure--#b%)dcgp$u1&f(*z9hq(+6moq78k8nq79ft*fh^eirf)ph4zv',
)

DEBUG = os.environ.get('DJANGO_DEBUG', 'true').lower() == 'true'
ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.staticfiles',
    'corsheaders',
    'compare',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'smart_price.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
            ],
        },
    },
]

WSGI_APPLICATION = 'smart_price.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOW_ALL_ORIGINS = True
CORS_ALLOW_CREDENTIALS = False

DATA_UPLOAD_MAX_MEMORY_SIZE = 8 * 1024 * 1024

USE_REAL_VISION = os.environ.get('USE_REAL_VISION', 'false').lower() == 'true'
USE_REAL_LLM = os.environ.get('USE_REAL_LLM', 'false').lower() == 'true'

PUBLIC_MEDIA_BASE_URL = os.environ.get(
    'PUBLIC_MEDIA_BASE_URL', 'http://127.0.0.1:8000',
).rstrip('/')

# DeepSeek LLM（见 compare/llm/.env.example）
DEEPSEEK_API_KEY = os.environ.get('DEEPSEEK_API_KEY', '').strip()
DEEPSEEK_BASE_URL = os.environ.get('DEEPSEEK_BASE_URL', 'https://api.deepseek.com').rstrip('/')
DEEPSEEK_MODEL = os.environ.get('DEEPSEEK_MODEL', 'deepseek-chat')
DEEPSEEK_TIMEOUT = int(os.environ.get('DEEPSEEK_TIMEOUT', '60'))
LLM_MAX_TOOL_ROUNDS = int(os.environ.get('LLM_MAX_TOOL_ROUNDS', '5'))

# 首页 Item-Alignment / 个性化（默认关闭，见 docs/ARCHITECTURE.md）
ENABLE_HOME_PERSONALIZED = os.environ.get(
    'ENABLE_HOME_PERSONALIZED', 'false',
).lower() == 'true'
HOME_PERSONALIZED_HTTP_URL = os.environ.get('HOME_PERSONALIZED_HTTP_URL', '')
ALIGNMENT_BACKEND = os.environ.get('ALIGNMENT_BACKEND', 'rule')
ALIGNMENT_HTTP_URL = os.environ.get('ALIGNMENT_HTTP_URL', '')

# 比价列表综合推荐 HTTP（不含 Alignment）
RECOMMEND_RANK_HTTP_URL = os.environ.get('RECOMMEND_RANK_HTTP_URL', '')

# rec 重排引擎（compare/rerank/vendor，默认开启；false 时回退 rule_v1 stub）
ENABLE_REC_RERANK = os.environ.get('ENABLE_REC_RERANK', 'true').lower() == 'true'
REC_RERANK_TOP_K = int(os.environ.get('REC_RERANK_TOP_K', '30'))
REC_RERANK_DEBUG = os.environ.get('REC_RERANK_DEBUG', 'false').lower() == 'true'

# 促销：recall 命中 SPU 无券时自动 seed；DEBUG 下自动将需领券标为已领取
PROMOTION_AUTO_SEED = os.environ.get('PROMOTION_AUTO_SEED', 'true').lower() == 'true'
PROMOTION_AUTO_CLAIM = os.environ.get('PROMOTION_AUTO_CLAIM', '').lower() == 'true' or (
    os.environ.get('PROMOTION_AUTO_CLAIM', '').lower() != 'false' and DEBUG
)
# 留空则使用 compare/rerank/vendor；勿指向 APP/rec（该目录仅为备份）
REC_ROOT = os.environ.get('REC_ROOT', '').strip()

# 比价列表全量排序缓存 TTL（秒），翻页复用同一排序结果
PRODUCTS_LIST_CACHE_TTL = int(os.environ.get('PRODUCTS_LIST_CACHE_TTL', '300'))

# 向量召回（compare/recall/recall + RecallService；需 requirements.txt 与 Gallery 产物）
ENABLE_VECTOR_RECALL = os.environ.get('ENABLE_VECTOR_RECALL', 'false').lower() == 'true'
RECALL_TOP_K = int(os.environ.get('RECALL_TOP_K', '200'))
RECALL_CATEGORY_RULES_ENABLED = os.environ.get(
    'RECALL_CATEGORY_RULES_ENABLED', 'true',
).lower() == 'true'
RECALL_CATEGORY_RULES_LIMIT = int(os.environ.get('RECALL_CATEGORY_RULES_LIMIT', '120'))
RECALL_ARTIFACTS_DIR = os.environ.get('RECALL_ARTIFACTS_DIR', '').strip()
RECALL_PACKAGE_ROOT = os.environ.get('RECALL_PACKAGE_ROOT', '').strip()
RECALL_ANN_BACKEND = os.environ.get('RECALL_ANN_BACKEND', 'faiss').strip().lower()
RECALL_HNSW_M = int(os.environ.get('RECALL_HNSW_M', '32'))
RECALL_HNSW_EF_SEARCH = int(os.environ.get('RECALL_HNSW_EF_SEARCH', '64'))
RECALL_DEVICE = os.environ.get('RECALL_DEVICE', '').strip()
RECALL_WARMUP_ON_START = os.environ.get('RECALL_WARMUP_ON_START', 'false').lower() == 'true'
RECALL_WARMUP_DUMMY_RETRIEVE = os.environ.get('RECALL_WARMUP_DUMMY_RETRIEVE', 'true').lower() == 'true'
PLATFORM_SUMMARY_LLM_TIMEOUT = float(os.environ.get('PLATFORM_SUMMARY_LLM_TIMEOUT', '8'))
SYNTHETIC_OFFER_COUNT = int(os.environ.get('SYNTHETIC_OFFER_COUNT', '3'))

# API 处理耗时 → 控制台 [TIMING]（见 docs/PERFORMANCE_TIMING.md）
API_TIMING = os.environ.get('API_TIMING', 'true').lower() == 'true'

LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'compare.timing': {
            'handlers': ['console'],
            'level': 'INFO' if API_TIMING else 'WARNING',
            'propagate': False,
        },
    },
}
