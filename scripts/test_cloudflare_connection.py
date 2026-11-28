"""Run one real Workers AI inference without repository or policy context."""

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.llm.cloudflare import CloudflareChat, CloudflareError, StructuredOutputError
from app.llm.config import configured_model, load_local_environment


def main():
    client = None
    result = {"success": False}
    try:
        load_local_environment()
        provider, _, model = configured_model().partition(":")
        if provider != "cloudflare":
            raise CloudflareError("Select a cloudflare: model with MODEL to run this check.")
        client = CloudflareChat.from_environment(model)
        result["model"] = client.model
        client.complete("Reply with OK.", system="Reply with only the requested word.", max_tokens=256)
        result["success"] = True
    except (RuntimeError, StructuredOutputError) as exc:
        result["error"] = str(exc)
    if client and client.calls:
        result.update(client.calls[-1])
    print(json.dumps(result, indent=2))
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
