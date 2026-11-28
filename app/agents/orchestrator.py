from app.agents.locator import LocatorAgent
from app.agents.explainer import ExplainerAgent
from app.agents.debugger import DebuggerAgent
from app.agents.dependency import DependencyAgent


class AgentOrchestrator:

    def __init__(self, router, toolkit=None, repository_search=None,
                 knowledge_agent=None, planner_model=None, repository_root='repositories/requests'):
        self.router = router
        self.knowledge_agent = knowledge_agent
        self.planner_model = planner_model
        self.repository_root = repository_root

        if toolkit is None and repository_search is not None:
            toolkit = repository_search

        self.agents = {
            "location": LocatorAgent(toolkit),
            "explanation": ExplainerAgent(toolkit),
            "debugging": DebuggerAgent(toolkit),
            "dependency": DependencyAgent(toolkit),
        }

    def run(self, query, context=None, *, repository_hints=None, semantic_review=False,
            baseline_plan=None, prior_feedback="", max_reviews=3, adaptive=None,
            decision_policy=None, known_blockers=(), previous_outputs=None, coding_agent=None, testing_agent=None,
            progress=None, resolution_history=(), workflow_model=None):
        route = self.router.route(query)

        intent = route.intent

        if adaptive is not None and intent in {'change_request', 'coding'}:
            from app.agents.adaptive_workflow import AdaptiveWorkflow

            workflow = AdaptiveWorkflow(self.agents['location'].toolkit, self.knowledge_agent,
                                        self.planner_model if workflow_model is None else workflow_model,
                                        policy=decision_policy, repository_root=self.repository_root)
            options = {'hints': repository_hints or '', 'known_blockers': known_blockers,
                       'previous_outputs': previous_outputs}
            if progress:
                options['progress'] = progress
            if resolution_history:
                options['resolution_history'] = resolution_history
            if testing_agent is not None:
                options['testing_agent'] = testing_agent
            result = (coding_agent.run(workflow, query, adaptive, **options) if coding_agent is not None
                      else workflow.run(query, adaptive, **options))
            return {'agent': 'adaptive', 'intent': intent, 'query': query, 'context': context or [], 'result': result}

        if intent == "change_request":
            from app.agents.planner import (
                get_code_context, get_knowledge_context, run_planner,
            )
            try:
                code_context = get_code_context(
                    query, self.agents["location"].toolkit, repository_hints=repository_hints,
                )
                constraints = get_knowledge_context(query, self.knowledge_agent)
                result = run_planner(query, code_context=code_context,
                                     constraints=constraints, model=self.planner_model,
                                     semantic_review=semantic_review, baseline_plan=baseline_plan,
                                     prior_feedback=prior_feedback, max_reviews=max_reviews)
            except Exception as exc:
                result = {"plan": None, "valid": False, "validation_errors": [],
                          "attempts": 0,
                          "error": f"Change request context gathering failed: {type(exc).__name__}: {exc}"}
                if semantic_review:
                    result.update(structural_valid=False, semantic_review_verdict="uncertain", semantic_review=None,
                                  generation_history=[], review_history=[], review_calls=0,
                                  human_approval_status="pending", ready_for_p4=False,
                                  eligible_for_human_approval=False)
            return {"agent": "planner", "intent": intent, "query": query,
                    "context": context or [], "result": result}

        agent = self.agents.get(intent)

        if agent is None:
            return {
                "agent": None,
                "intent": intent,
                "query": query,
                "context": context or [],
                "result": None,
            }

        if intent in {
            "location",
            "explanation",
            "debugging",
            "dependency",
        } and agent.toolkit is None:
            result = {
                "agent": agent.name,
                "query": query,
                "task": agent.name,
                "context": context or [],
            }

            if intent == "location":
                result["results"] = []

        else:
            result = agent.run(
                query,
                context=context,
            )

        return {
            "agent": agent.name,
            "intent": intent,
            "query": query,
            "context": context or [],
            "result": result,
        }
