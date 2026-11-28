import os
from pathlib import Path


DEFAULT_CLOUDFLARE_MODEL = "@cf/google/gemma-4-26b-a4b-it"
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_local_environment():
    path = PROJECT_ROOT / ".env"
    if path.is_file():
        try:
            from dotenv import load_dotenv
        except ImportError:
            raise RuntimeError("Install python-dotenv to use the local .env file.") from None
        load_dotenv(path, override=False, interpolate=False)


def configured_model():
    selection = os.environ.get("MODEL", "").strip()
    return selection or f"cloudflare:{DEFAULT_CLOUDFLARE_MODEL}"


def create_chat_model():
    load_local_environment()
    selection = configured_model()
    if selection.startswith("cloudflare:"):
        from app.llm.cloudflare import CloudflareChat

        return CloudflareChat.from_environment(selection.split(":", 1)[1])

    from langchain.chat_models import init_chat_model

    return init_chat_model(selection, temperature=0, timeout=120, max_retries=2)
