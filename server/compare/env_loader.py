"""统一加载 server/.env 与各子模块 .env（后者可覆盖）。"""

from pathlib import Path


def load_all_env_files() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return

    compare_dir = Path(__file__).resolve().parent
    server_dir = compare_dir.parent

    server_env = server_dir / '.env'
    llm_env = compare_dir / 'llm' / '.env'
    llm_rec_env = compare_dir / 'intake' / 'llm_rec' / '.env'

    if server_env.is_file():
        load_dotenv(server_env, override=False)
    if llm_env.is_file():
        load_dotenv(llm_env, override=True)
    if llm_rec_env.is_file():
        load_dotenv(llm_rec_env, override=True)

