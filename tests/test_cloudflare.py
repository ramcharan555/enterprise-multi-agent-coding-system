import json
import os

import httpx
import pytest
from langchain_openai import ChatOpenAI

from app.agents.planner import run_planner
from app.llm.cloudflare import CloudflareChat, CloudflareError
from app.llm.config import DEFAULT_CLOUDFLARE_MODEL, create_chat_model, load_local_environment
from scripts import demo_planner, test_cloudflare_connection
from test_planner import build_change_orchestrator, context, FakeKnowledge, make_plan


ACCOUNT = "a" * 32
TOKEN = "test-key-never-print"
ALTERNATIVE = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
RULES = [{"id": "C1", "rule": "Rate limit", "source": "policy.md"}]


@pytest.fixture(autouse=True)
def clean_config(monkeypatch, tmp_path):
    monkeypatch.setattr("app.llm.config.PROJECT_ROOT", tmp_path)
    for name in ("MODEL", "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN",
                 "CLOUDFLARE_BASE_URL", "CLOUDFLARE_TIMEOUT_SECONDS"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def credentials(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", ACCOUNT)
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", TOKEN)


def intercept_chat(monkeypatch, responses):
    requests = []
    responses = iter(responses)

    def respond(request):
        requests.append(request)
        status, body = next(responses)
        return httpx.Response(status, json=body)

    http = httpx.Client(transport=httpx.MockTransport(respond))
    monkeypatch.setattr("langchain_openai.ChatOpenAI", lambda **kwargs: ChatOpenAI(http_client=http, **kwargs))
    return requests


def completion(content, finish="stop"):
    return {"id": "demo", "model": DEFAULT_CLOUDFLARE_MODEL, "choices": [{"index": 0,
             "finish_reason": finish, "message": {"role": "assistant", "content": content,
                                                    "reasoning_content": TOKEN}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}}


def test_cloudflare_default_model_and_chat_completion(monkeypatch, credentials):
    reply = make_plan().model_dump_json()
    requests = intercept_chat(monkeypatch, [(200, completion(
        f"<think>discard</think>\n<|channel>thought\nignored<channel|>\n```json\n{reply}\n```"
    ))])

    model = create_chat_model()
    result = run_planner("change", code_context=context(), constraints=RULES, model=model)

    assert result["valid"] and result["attempts"] == 1
    assert model.model == DEFAULT_CLOUDFLARE_MODEL
    request, = requests
    assert str(request.url) == f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/v1/chat/completions"
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    body = json.loads(request.content)
    assert body["model"] == DEFAULT_CLOUDFLARE_MODEL
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert "JSON Schema:" in body["messages"][0]["content"]
    assert not {"response_format", "tools"} & body.keys()
    call, = result["model_metadata"]["calls"]
    assert call["latency_ms"] >= 0
    assert call["token_usage"] == {"input_tokens": 10, "output_tokens": 5, "total_tokens": 15}
    assert TOKEN not in json.dumps(result)


def test_alternative_model_endpoint_and_timeout(monkeypatch, credentials):
    requests = intercept_chat(monkeypatch, [(200, completion("OK"))])
    monkeypatch.setenv("MODEL", f"cloudflare:{ALTERNATIVE}")
    monkeypatch.setenv("CLOUDFLARE_BASE_URL", "https://gateway.example/ai/v1/")
    monkeypatch.setenv("CLOUDFLARE_TIMEOUT_SECONDS", "17")

    model = create_chat_model()
    assert model.complete("ping", system="Reply plainly.", max_tokens=64) == "OK"
    request, = requests
    assert str(request.url) == "https://gateway.example/ai/v1/chat/completions"
    body = json.loads(request.content)
    assert body["model"] == ALTERNATIVE
    assert "chat_template_kwargs" not in body
    assert request.extensions["timeout"]["read"] == 17


def test_dotenv_sets_only_missing_values(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text(f"MODEL=cloudflare:{ALTERNATIVE}\nCLOUDFLARE_API_TOKEN={TOKEN}\n", encoding="utf-8")
    monkeypatch.setenv("MODEL", "openai:existing-model")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "")
    monkeypatch.delenv("CLOUDFLARE_API_TOKEN")
    load_local_environment()

    assert os.environ["MODEL"] == "openai:existing-model"
    assert os.environ["CLOUDFLARE_API_TOKEN"] == TOKEN


def test_missing_credentials_prevent_initialization():
    with pytest.raises(CloudflareError, match="CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN"):
        create_chat_model()


@pytest.mark.parametrize("name,value", [
    ("CLOUDFLARE_TIMEOUT_SECONDS", "inf"),
    ("CLOUDFLARE_BASE_URL", "https://user:pass@gateway.example/ai/v1"),
])
def test_invalid_config_does_not_echo_values(credentials, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(CloudflareError, match=name) as caught:
        create_chat_model()
    assert value not in str(caught.value)


def test_malformed_and_schema_invalid_responses_repair(monkeypatch, credentials):
    requests = intercept_chat(monkeypatch, [(200, completion("{invalid")),
        (200, completion('{"task_summary":"incomplete"}')), (200, completion(make_plan().model_dump_json()))])

    result = run_planner("change", code_context=context(), constraints=RULES, max_repairs=9)

    assert result["valid"] and len(requests) == result["attempts"] == 3
    assert "not valid JSON" in json.loads(requests[1].content)["messages"][1]["content"]
    assert "schema errors" in json.loads(requests[2].content)["messages"][1]["content"]
    assert len(result["model_metadata"]["calls"]) == 3


def test_truncation_exhausts_repair_without_serializing_bad_plan(monkeypatch, credentials):
    requests = intercept_chat(monkeypatch, [(200, completion("{", "length"))] * 3)
    result = run_planner("change", code_context=context(), constraints=RULES)
    assert not result["valid"] and result["plan"] is None and len(requests) == result["attempts"] == 3
    assert "truncated" in result["validation_errors"][0]["description"]


@pytest.mark.parametrize("status,explanation", [(401, "authentication"), (403, "permissions"),
                                               (404, "unavailable"), (429, "rate limit")])
def test_provider_errors_are_redacted_and_do_not_retry(monkeypatch, credentials, status, explanation):
    requests = intercept_chat(monkeypatch, [(status, {"error": {"message": f"{TOKEN} {ACCOUNT}"}})])
    result = run_planner("change", code_context=context(), constraints=RULES)
    assert explanation in result["error"] and str(status) in result["error"]
    assert TOKEN not in json.dumps(result) and ACCOUNT not in json.dumps(result)
    assert not result["valid"] and len(requests) == result["attempts"] == 1


def test_network_failure_is_actionable_and_redacted(credentials, monkeypatch):
    def offline(request):
        raise httpx.ConnectError(TOKEN, request=request)

    http = httpx.Client(transport=httpx.MockTransport(offline))
    monkeypatch.setattr("langchain_openai.ChatOpenAI", lambda **kwargs: ChatOpenAI(http_client=http, **kwargs))
    result = run_planner("change", code_context=context(), constraints=RULES)
    assert "Could not connect" in result["error"] and TOKEN not in result["error"]
    assert result["attempts"] == 1


def test_legacy_model_still_uses_langchain(monkeypatch):
    monkeypatch.setenv("MODEL", "openai:legacy")
    calls = []
    from langchain import chat_models
    monkeypatch.setattr(chat_models, "init_chat_model", lambda selection, **kwargs: calls.append((selection, kwargs)))
    create_chat_model()
    assert calls == [("openai:legacy", {"temperature": 0, "timeout": 120, "max_retries": 2})]


def test_no_policy_prevents_cloudflare_call(monkeypatch, credentials):
    requests = intercept_chat(monkeypatch, [])
    orchestrator = build_change_orchestrator(knowledge=FakeKnowledge(empty=True), model=create_chat_model())
    result = orchestrator.run("change")["result"]
    assert not requests and result["attempts"] == 0 and "no cited enterprise evidence" in result["error"]


def test_strict_live_without_credentials_never_simulates(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("KNOWLEDGE_CORPUS_DIR", str(tmp_path))
    output = tmp_path / "out.json"
    assert demo_planner.main(["--live", "--output", str(output)]) == 1
    printed = capsys.readouterr().out
    assert "CLOUDFLARE_API_TOKEN" in printed and "SIMULATED" not in printed
    assert not output.exists()


def test_smoke_uses_selected_model_and_only_reports_metadata(monkeypatch, credentials, capsys):
    requests = intercept_chat(monkeypatch, [(200, completion("OK"))])
    assert test_cloudflare_connection.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["success"] and output["model"] == DEFAULT_CLOUDFLARE_MODEL
    assert output["token_usage"]["total_tokens"] == 15 and len(requests) == 1


def test_strict_live_saves_only_valid_redacted_output(monkeypatch, credentials, tmp_path, capsys):
    from types import SimpleNamespace
    import app.api

    replies = [(200, completion(make_plan(task_summary=TOKEN).model_dump_json())),
               (200, completion(make_plan().model_dump_json()))]
    requests = intercept_chat(monkeypatch, replies)
    monkeypatch.setenv("KNOWLEDGE_CORPUS_DIR", str(tmp_path))
    source = demo_planner.ROOT / "demo-corpus" / "redirect" / "redirect-security-policy.md"
    knowledge = FakeKnowledge()
    monkeypatch.setattr(knowledge, "ask", lambda _: {"evidence": [{"content": "Rate limit", "source": str(source)}]})
    orchestrator = build_change_orchestrator(knowledge=knowledge, model=create_chat_model())
    monkeypatch.setattr(app.api, "create_repository_qa_service", lambda: SimpleNamespace(orchestrator=orchestrator))

    path = tmp_path / "out.json"
    assert demo_planner.main(["--live", "--output", str(path)]) == 0

    raw = path.read_text(encoding="utf-8")
    doc = json.loads(raw)
    assert doc["simulated"] is False and doc["result"]["valid"]
    assert len(requests) == doc["result"]["attempts"] == 2
    assert doc["result"]["grounding"]["constraints"][0]["source"] == "demo-corpus/redirect/redirect-security-policy.md"
    assert TOKEN not in raw and ACCOUNT not in raw and TOKEN not in capsys.readouterr().out
