import os
import sys
from pathlib import Path

_server_root = Path(__file__).resolve().parent.parent
if str(_server_root) not in sys.path:
    sys.path.insert(0, str(_server_root))

try:
    from compare.env_loader import load_all_env_files
    load_all_env_files()
except Exception:
    pass

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'smart_price.settings')

application = get_wsgi_application()
