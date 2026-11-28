"""Cloudflare Workers AI Chat Completions and local structured output."""

import json
import math
import os
import re
from time import perf_counter
from urllib.parse import urlsplit

from app.llm.config import DEFAULT_CLOUDFLARE_MODEL


class CloudflareError(RuntimeError):
    """An actionable provider error safe to print."""


class StructuredOutputError(ValueError):
    """The response can be retried with format feedback."""


def redact_cloudflare_secrets(value):
    for key in ("CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"):
        secret = os.environ.get(key, "").strip()
        if secret:
            value = value.replace(secret, "[redacted]")
    return value


class CloudflareChat:
    def __init__(self, model, client):
        self.model = model
        self._client = client
        self.calls = []
        self.call_limit = None

    @classmethod
    def from_environment(cls, model=DEFAULT_CLOUDFLARE_MODEL):
        account = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
        token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
        missing = [name for name, value in (("CLOUDFLARE_ACCOUNT_ID", account),
                                            ("CLOUDFLARE_API_TOKEN", token)) if not value]
        if missing:
            raise CloudflareError(f"Set {' and '.join(missing)} for Workers AI.")
        if not re.fullmatch(r"[0-9a-fA-F]{32}", account):
            raise CloudflareError("CLOUDFLARE_ACCOUNT_ID must contain 32 hexadecimal characters.")
        if not re.fullmatch(r"@[\w.-]+(?:/[\w.-]+)+", model, re.ASCII):
            raise CloudflareError("Set MODEL to cloudflare:<Workers AI model ID>.")
        try:
            timeout = float(os.environ.get("CLOUDFLARE_TIMEOUT_SECONDS", "120"))
            if not math.isfinite(timeout) or timeout <= 0:
                raise ValueError
        except ValueError:
            raise CloudflareError("CLOUDFLARE_TIMEOUT_SECONDS must be a positive, finite number.") from None
        base_url = os.environ.get("CLOUDFLARE_BASE_URL", "").strip() or (
            f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1"
        )
        try:
            parts = urlsplit(base_url)
            if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                    or parts.query or parts.fragment):
                raise ValueError
        except ValueError:
            raise CloudflareError("CLOUDFLARE_BASE_URL must be an HTTPS API base without credentials, query or fragment.") from None

        try:
            from langchain_openai import ChatOpenAI
        except ImportError:
            raise CloudflareError("Install langchain-openai and httpx to use Workers AI.") from None

        try:
            client = ChatOpenAI(
                model=model, api_key=token, base_url=base_url.rstrip("/"),
                timeout=timeout, temperature=0, max_retries=0, use_responses_api=False,
            )
        except Exception:
            raise CloudflareError("Could not initialize the Workers AI chat client. Check provider configuration.") from None
        return cls(model, client)

    def complete(self, prompt, *, system, max_tokens):
        if any(redact_cloudflare_secrets(text) != text for text in (prompt, system)):
            raise CloudflareError("Request contains protected provider configuration.")
        if self.call_limit is not None and len(self.calls) >= self.call_limit:
            raise CloudflareError("The workflow model-call budget is exhausted.")
        metrics = {"latency_ms": None, "token_usage": {}, "finish_reason": None}
        self.calls.append(metrics)
        started = perf_counter()
        try:
            options = {"max_tokens": max_tokens}
            if self.model.startswith("@cf/google/gemma-4-"):
                options["extra_body"] = {"chat_template_kwargs": {"enable_thinking": False}}
            message = self._client.invoke([("system", system), ("human", prompt)], **options)
        except Exception as error:
            raise CloudflareError(_provider_error(error)) from None
        finally:
            metrics["latency_ms"] = round((perf_counter() - started) * 1000, 1)

        usage = message.usage_metadata or {}
        metrics["token_usage"] = {key: usage[key] for key in ("input_tokens", "output_tokens", "total_tokens")
                                  if type(usage.get(key)) is int}
        reason = message.response_metadata.get("finish_reason")
        if reason in ("stop", "length", "tool_calls", "content_filter"):
            metrics["finish_reason"] = reason
        if reason == "length":
            raise StructuredOutputError("Response was truncated. Return a shorter complete answer.")
        if reason in ("content_filter", "tool_calls"):
            raise StructuredOutputError("No final answer was returned. Respond directly in the requested format.")

        content = message.content
        if isinstance(content, list):
            content = "".join(block if isinstance(block, str) else block.get("text", "")
                              for block in content if isinstance(block, str) or (
                                  isinstance(block, dict) and block.get("type") in ("text", "output_text")
                                  and isinstance(block.get("text"), str)))
        if not isinstance(content, str) or not content.strip():
            raise StructuredOutputError("Response had no final text. Return the final answer in content.")
        # ChatOpenAI supplies the final content separately from provider reasoning fields.
        # Some compatible backends also put an explicit reasoning block in the content.
        content = re.sub(
            r"\A(?:\s*(?:<think>.*?</think>|<\|channel>thought\b.*?<channel\|>))+\s*",
            "", content, flags=re.DOTALL,
        ).strip()
        if not content:
            raise StructuredOutputError("Response contained reasoning without a final answer.")
        if redact_cloudflare_secrets(content) != content:
            raise StructuredOutputError("Response contained protected configuration. Return only the requested output.")
        return content

    def with_structured_output(self, schema):
        return _CloudflareStructuredOutput(self, schema)


class _CloudflareStructuredOutput:
    def __init__(self, model, schema):
        self.model = model
        self.schema = schema
        self.system = (
            "Return one complete JSON object as the final answer. Use the supplied schema. "
            "Do not include reasoning, Markdown, or prose in that answer. Keep each field concise. JSON Schema: "
            + json.dumps(schema.model_json_schema(), ensure_ascii=False)
        )

    def invoke(self, prompt):
        content = self.model.complete(prompt, system=self.system, max_tokens=4096)
        fenced = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n?```", content, re.DOTALL | re.IGNORECASE)
        try:
            obj = json.loads(fenced[1] if fenced else content)
        except (ValueError, RecursionError):
            raise StructuredOutputError("Final content was not valid JSON. Return one complete JSON object.") from None
        return self.schema.model_validate(obj)


def _provider_error(error):
    status = getattr(error, "status_code", None)
    descriptions = {
        400: "Workers AI rejected the request (HTTP 400). Check the model ID and request configuration.",
        401: "Workers AI authentication failed (HTTP 401). Check the API token.",
        403: "Workers AI denied access (HTTP 403). Check account scope and Workers AI permissions.",
        404: "Workers AI endpoint or model was unavailable (HTTP 404). Check the account, base URL and model ID.",
        429: "Workers AI rate limit or capacity limit reached (HTTP 429). Retry later.",
    }
    if type(status) is int:
        return descriptions.get(status, f"Workers AI request failed (HTTP {status}).")
    name = type(error).__name__
    if "Timeout" in name:
        return "Workers AI request timed out. Check connectivity or CLOUDFLARE_TIMEOUT_SECONDS."
    if name in ("OpenAIConnectionError", "APIConnectionError", "ConnectError", "NetworkError"):
        return "Could not connect to Workers AI. Check the network and API base URL."
    return "Workers AI request failed. Check the API response format and provider configuration."
