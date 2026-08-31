"""兼容入口：统一加载所有 .env。"""

from compare.env_loader import load_all_env_files


def load_env_files() -> None:
    load_all_env_files()
