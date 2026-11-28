from app.agents.planner import (
    AffectedFile, ChangePlan, PlanStep, TestPlan, run_planner, validate_plan,
)
from app.agents.orchestrator import AgentOrchestrator
from app.query.router import QueryRouter


def make_plan(**overrides):
    data = {
        "task_summary": "Add a request limit",
        "assumptions": [], "open_questions": [],
        "affected_files": [AffectedFile(path="app/auth.py", action="modify",
            symbols=["login"], reason="Add a request limit", evidence=["app/auth.py:L2-4"])],
        "steps": [PlanStep(id="S1", description="Implement the limit", files=["app/auth.py"],
            constraint_ids=["C1"], acceptance_criteria="Repeated requests receive HTTP 429")],
        "tests": TestPlan(existing_to_run=[], new_to_add=[]), "risks": [],
    }
    data.update(overrides)
    return ChangePlan(**data)


def context():
    return {"summary": "app/auth.py:L2-4 login", "files": {"app/auth.py"}, "symbols": {"login"},
            "symbol_files": {"login": {"app/auth.py"}},
            "evidence": ["app/auth.py:L2-4"], "file_lines": {"app/auth.py": 8}}


def test_valid_grounded_plan():
    result = validate_plan(make_plan(), context(), [{"id": "C1", "rule": "Rate limit", "source": "policy.md"}])
    assert result.valid


def test_unknown_file_symbol_evidence_and_constraint_rejected():
    plan = make_plan(affected_files=[AffectedFile(path="fake.py", action="modify",
        symbols=["ghost"], reason="", evidence=["missing.py:L99"])])
    plan.steps[0].constraint_ids = ["made-up"]
    result = validate_plan(plan, context(), [{"id": "C1", "rule": "Rule", "source": "policy.md"}])
    assert not result.valid
    assert {e.category for e in result.errors} >= {"grounding", "evidence", "constraints"}


def test_created_file_must_be_new_and_step_graph_is_checked():
    created = AffectedFile(path="app/new.py", action="create", reason="New module",
                           evidence=["request:change scope"])
    plan = make_plan(affected_files=[created], steps=[
        PlanStep(id="S1", description="one", files=["app/new.py"], depends_on=["S2"],
                 constraint_ids=[], acceptance_criteria="works"),
        PlanStep(id="S2", description="two", files=["other.py"], depends_on=["S1"],
                 constraint_ids=[], acceptance_criteria="works"),
    ])
    result = validate_plan(plan, context(), [])
    assert not result.valid
    assert any("cycle" in e.description for e in result.errors)
    assert any("undeclared" in e.description for e in result.errors)


def test_change_request_is_additive_to_existing_coding_route():
    router = QueryRouter()
    assert router.route("Add retry handling to HTTPAdapter").intent == "coding"
    assert router.route("Add rate limiting while following security requirements").intent == "change_request"


def test_model_output_failure_is_returned_without_false_success():
    class BrokenModel:
        def with_structured_output(self, schema):
            return self

        def invoke(self, prompt):
            raise TimeoutError("provider timed out")

    result = run_planner("change", code_context=context(), constraints=[], model=BrokenModel())
    assert not result["valid"]
    assert result["plan"] is None
    assert "TimeoutError" in result["error"]
    assert result["attempts"] == 1


def test_valid_structured_plan_returns_without_repair():
    class Model:
        def with_structured_output(self, schema):
            self.schema = schema
            return self

        def invoke(self, prompt):
            return make_plan()

    result = run_planner("Add a request limit", code_context=context(),
                         constraints=[{"id": "C1", "rule": "Rate limit", "source": "policy.md"}],
                         model=Model())
    assert result["valid"]
    assert result["attempts"] == 1
    assert result["error"] is None


def test_agent2_missing_or_empty_evidence_fails_explicitly():
    from app.agents.planner import get_knowledge_context

    class NoEvidenceAgent:
        def ask(self, request):
            return type("Response", (), {"evidence": []})()

    try:
        get_knowledge_context("change", NoEvidenceAgent())
    except RuntimeError as exc:
        assert "no cited enterprise evidence" in str(exc)
    else:
        raise AssertionError("empty Agent 2 evidence must not look like verified no constraints")


def test_agent2_real_knowledge_agent_loads_corpus_and_preserves_source(tmp_path):
    from app.agents.knowledge_adapter import create_knowledge_agent
    from app.agents.planner import get_knowledge_context

    policy = tmp_path / "security_policy.md"
    policy.write_text("# Authentication\nAll authentication endpoints must rate limit failed login attempts.", encoding="utf-8")
    agent = create_knowledge_agent(tmp_path)
    constraints = get_knowledge_context("authentication rate limit", agent)
    assert constraints
    assert "rate limit" in constraints[0]["rule"].lower()
    assert str(policy) in constraints[0]["source"]


class FakeRouter:
    def route(self, query):
        return type("Route", (), {"intent": "change_request"})()


class FakeSearch:
    def __init__(self, fail=False):
        self.retriever = type("Retriever", (), {
            "chunks": {"app/auth.py:2:login": {"file_path": "app/auth.py", "end_line": 8}},
            "graph_nodes": {"app/auth.py:2:login": {"name": "login", "file_path": "app/auth.py", "start_line": 2, "end_line": 8}},
        })()
        self.fail = fail

    def run(self, request, top_k=12):
        if self.fail:
            raise RuntimeError("Agent 1 unavailable")
        return [{"file_path": "app/auth.py", "start_line": 2, "end_line": 4,
                 "name": "login", "source": "def login(): pass"}]


class FakeKnowledge:
    def __init__(self, fail=False, empty=False):
        self.fail, self.empty = fail, empty

    def ask(self, request):
        if self.fail:
            raise RuntimeError("Agent 2 unavailable")
        evidence = [] if self.empty else [type("Evidence", (), {
            "content": "Rate limit failed authentication attempts.",
            "source": "security_policy.md#Authentication",
        })()]
        return type("Response", (), {"evidence": evidence})()


class PlanModel:
    def __init__(self, plan=None):
        self.plan = plan or make_plan()

    def with_structured_output(self, schema):
        return self

    def invoke(self, prompt):
        return self.plan


def build_change_orchestrator(knowledge=None, model=None, search_fail=False):
    toolkit = type("Toolkit", (), {"repository_search": FakeSearch(search_fail)})()
    return AgentOrchestrator(FakeRouter(), toolkit=toolkit,
                             knowledge_agent=knowledge or FakeKnowledge(),
                             planner_model=model or PlanModel())


def test_change_request_uses_both_agents_and_retains_grounding():
    result = build_change_orchestrator().run("implement change")
    assert result["result"]["valid"]
    grounding = result["result"]["grounding"]
    assert grounding["code_evidence"] == ["app/auth.py:L2-4"]
    assert grounding["constraints"][0]["source"] == "security_policy.md#Authentication"


def test_repository_hints_only_extend_code_search(monkeypatch):
    orchestrator = build_change_orchestrator()
    search = orchestrator.agents["location"].toolkit.repository_search
    original_search = search.run
    original_ask = orchestrator.knowledge_agent.ask
    original_invoke = orchestrator.planner_model.invoke
    calls = {}

    def record(name, delegate):
        def run(query, **kwargs):
            calls[name] = query
            return delegate(query, **kwargs)

        return run

    monkeypatch.setattr(search, "run", record("search", original_search))
    monkeypatch.setattr(orchestrator.knowledge_agent, "ask", record("knowledge", original_ask))
    monkeypatch.setattr(orchestrator.planner_model, "invoke", record("prompt", original_invoke))
    request = "CHANGE_REQUEST: Plan the authentication limit"
    hints = "test_login_limit"

    output = orchestrator.run(request, repository_hints=hints)

    assert output["result"]["valid"]
    assert calls["search"] == f"{request} {hints}"
    assert calls["knowledge"] == request
    assert f"Request: {request}\n" in calls["prompt"]
    assert hints not in calls["prompt"]


def test_change_request_missing_enterprise_evidence_fails_explicitly():
    result = build_change_orchestrator(knowledge=FakeKnowledge(empty=True)).run("implement change")
    assert not result["result"]["valid"]
    assert "no cited enterprise evidence" in result["result"]["error"]


def test_change_request_agent_failures_do_not_generate_plans():
    for orchestrator, text in [
        (build_change_orchestrator(search_fail=True), "Agent 1 unavailable"),
        (build_change_orchestrator(knowledge=FakeKnowledge(fail=True)), "Agent 2 unavailable"),
    ]:
        result = orchestrator.run("implement change")["result"]
        assert result["plan"] is None
        assert text in result["error"]


def test_invalid_plan_and_exhausted_repairs_remain_invalid():
    bad = make_plan(affected_files=[AffectedFile(path="unknown.py", action="modify",
        symbols=[], reason="unsupported", evidence=["unknown.py:L1"])])
    result = run_planner("change", code_context=context(), constraints=[],
                         model=PlanModel(bad), max_repairs=2)
    assert not result["valid"]
    assert result["attempts"] == 3
    assert result["validation_errors"]

