"""P5 evidence verification, test comparison, and bounded P4 feedback."""

import ast
import json
import re
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.agents.coding_agent import CodingAgent, CodingResult, EditProposal, _fingerprint, _ordered_edits, _patch_snapshot, _verify_provenance
from app.agents.decision_engine import TaskAssessment
from app.agents.test_runner import TrustedTestRunner
from app.agents.workspace import WorkspaceError, capture, digest
from app.llm.cloudflare import CloudflareChat, CloudflareError, StructuredOutputError, redact_cloudflare_secrets


class TestProposal(BaseModel):
    __test__ = False
    model_config = ConfigDict(extra='forbid')
    test_id: str
    target_behavior: str
    evidence_refs: list[str]
    acceptance_criterion: str
    code: str = Field(max_length=5000)
    expected_original: Literal['pass', 'fail']
    expected_patched: Literal['pass']
    dependencies: list[str] = Field(default_factory=list)


class TestingResult(BaseModel):
    __test__ = False
    status: Literal['passed', 'failed', 'incomplete', 'blocked', 'uncertain'] = 'blocked'
    request: str = ''
    handoff_fingerprint: str | None = None
    source_fingerprint: str | None = None
    patched_fingerprint: str | None = None
    patch_sha256: str | None = None
    selected: list[str] = Field(default_factory=list)
    discovery: dict = Field(default_factory=dict)
    baseline: dict | None = None
    patched: dict | None = None
    comparison: dict = Field(default_factory=dict)
    policy_verification: list[dict] = Field(default_factory=list)
    generated_tests: list[dict] = Field(default_factory=list)
    repair_history: list[dict] = Field(default_factory=list)
    provider_calls: list[dict] = Field(default_factory=list)
    model_call_counts: dict = Field(default_factory=lambda: {'test_generation': 0, 'repair': 0})
    failure_category: str | None = None
    blocking_issues: list[str] = Field(default_factory=list)
    execution_duration_ms: float = 0
    final_patch: str | None = None
    human_escalation_required: bool = True
    eligible_for_completion: bool = False


@dataclass(frozen=True)
class Check:
    node: str
    original: Literal['pass', 'fail'] = 'pass'
    repair_feedback_allowed: bool = True


def _test_infrastructure(path):
    parts = path.casefold().split('/')
    return (any(p in ('test', 'tests') for p in parts) or parts[-1].startswith('test_')
            or parts[-1] in ('conftest.py', 'pytest.ini', 'pyproject.toml', 'tox.ini', 'setup.cfg', 'setup.py')
            or parts[-1].startswith('requirements'))


def verify_handoff(payload, root):
    """Reconstruct a canonical diff from typed edits before passing anything to Git."""
    coding = CodingResult.model_validate(payload['coding'])
    if (coding.status != 'patch_verified' or not coding.ready_for_p5 or not coding.patch
            or coding.human_intervention_required or coding.blocking_issues or payload.get('coding_escalation')):
        raise WorkspaceError('No eligible P4 patch was supplied.')
    handoff = payload['handoff']
    if (not all((coding.scope_validation_passed, coding.applied_in_isolation, coding.patch_reproduced))
            or coding.handoff_fingerprint != _fingerprint(handoff) or coding.patch_sha256 != digest(coding.patch.encode('utf-8'))):
        raise WorkspaceError('Patch or handoff verification digest does not match.')
    if any(_test_infrastructure(edit.path) for edit in coding.edits):
        raise WorkspaceError('Protected tests and test infrastructure cannot be edited by a product patch.')
    adaptive = {**payload, 'ready_for_coding': True, 'developer_request': coding.developer_request}
    task = TaskAssessment(scope=handoff['scope'], target_files=handoff['allowed_target_files'],
                          create_files=handoff.get('allowed_create_files', []))
    original, plan = _verify_provenance(adaptive, task, root)
    grounding = handoff['grounding']
    if (coding.source_files_sha256 != grounding['repository_snapshot']['scope_file_sha256']
            or coding.source_fingerprint != grounding['repository_snapshot']['snapshot_id']
            or coding.repository_evidence != grounding['repository_evidence']
            or coding.policy_applicability != grounding['policy_status']
            or coding.handoff_type != handoff['kind']
            or coding.acceptance_criteria != handoff['acceptance_criteria'] or coding.required_checks != handoff['required_checks']
            or coding.enterprise_constraints != (grounding['policy_evidence'] if grounding['policy_status'] == 'applicable' else [])):
        raise WorkspaceError('Patch provenance does not match its adaptive handoff.')
    if plan and (coding.existing_tests != plan.tests.existing_to_run or coding.proposed_tests != plan.tests.new_to_add):
        raise WorkspaceError('Saved test proposals do not match the accepted plan.')
    create_files = handoff.get('allowed_create_files', [])
    edits = _ordered_edits(EditProposal(edits=coding.edits), original, plan, create_files)
    with TemporaryDirectory(prefix='enterprise-p5-verify-') as temp:
        patch, patched, checked = _patch_snapshot(Path(temp), original, edits, editorial=False,
                                                  create_files=create_files)
    hashes = {path: digest(data) for path, data in patched.items()}
    manifest = CodingAgent._manifest(original, patched, edits, coding)
    if (patch != coding.patch.encode('utf-8') or hashes != coding.patched_files_sha256
            or coding.patched_fingerprint != _fingerprint(hashes) or checked != coding.syntax_checked_files
            or coding.syntax_validation_passed != bool(checked) or manifest != coding.affected_files):
        raise WorkspaceError('The saved patch or patched identity differs from independent replay.')
    return coding, original, patched


def compare(original, patched):
    before, after = original.outcomes, patched.outcomes
    good = lambda rows, node: rows.get(node, {}).get('status') == 'passed'
    bad = lambda rows, node: rows.get(node, {}).get('status') == 'failed'
    both = before.keys() & after.keys()
    return {'introduced_failures': sorted(n for n in both if good(before, n) and bad(after, n)),
            'baseline_failures': sorted(n for n in before if bad(before, n)),
            'resolved_failures': sorted(n for n in both if bad(before, n) and good(after, n)),
            'unchanged_passes': sorted(n for n in both if good(before, n) and good(after, n)),
            'unchanged_failures': sorted(n for n in both if bad(before, n) and bad(after, n)),
            'changed_collection': sorted(set(original.collected) ^ set(patched.collected)),
            'changed_skip_behavior': sorted(n for n in both if (before[n]['status'] == 'skipped') != (after[n]['status'] == 'skipped'))}


def _nodes(run, selector):
    return [node for node in run.collected if node == selector or node.startswith(selector + '[')]


def _satisfied(check, original, patched):
    nodes = _nodes(original, check.node)
    expected = {'pass': 'passed', 'fail': 'failed'}[check.original]
    return bool(nodes) and nodes == _nodes(patched, check.node) and all(
        original.outcomes.get(n, {}).get('status') == expected and patched.outcomes.get(n, {}).get('status') == 'passed' for n in nodes)


def select_checks(coding, profile, graph=None, full=False):
    approved = profile.available_tests
    suggested = list(coding.existing_tests)
    related = set()
    if graph:
        cited = set(coding.repository_evidence)
        for chunk_id, chunk in graph.chunks.items():
            pointer = f"{chunk['file_path']}:L{chunk['start_line']}-{chunk['end_line']}"
            if pointer in cited:
                related.update(item['name'] for item in graph.find_related_tests(chunk_id))
    resolved = [node for node in approved if any(name == node or name == node.rsplit('::', 1)[-1] for name in suggested)]
    missing = [name for name in suggested if not any(name == node or name == node.rsplit('::', 1)[-1] for node in resolved)]
    selected = list(dict.fromkeys([*profile.required, *resolved,
                                   *(node for node in approved if full or node.rsplit('::', 1)[-1] in related)]))
    return selected, {'model_suggestions': suggested, 'missing_suggestions': missing, 'graph_related_names': sorted(related),
                      'policy': 'full_trusted_profile' if full else 'targeted'}


def validate_generated_test(proposal, coding, allowed_packages=('requests', 'pytest')):
    allowed_refs = set(coding.repository_evidence) | {p['source'] for p in coding.enterprise_constraints}
    if (not proposal.evidence_refs or not set(proposal.evidence_refs) <= allowed_refs
            or proposal.acceptance_criterion not in coding.acceptance_criteria or proposal.dependencies):
        raise ValueError('Test evidence, acceptance criterion or dependencies are outside the verified input.')
    try:
        tree = ast.parse(proposal.code)
    except SyntaxError:
        raise ValueError('Proposed test syntax is invalid.') from None
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    if (len(functions) != 1 or functions[0].name != proposal.test_id or not proposal.test_id.startswith('test_')
            or functions[0].decorator_list or not any(isinstance(n, ast.Assert) for n in ast.walk(functions[0]))):
        raise ValueError('Supply a single undecorated test with an explicit assertion.')
    prohibited = {'os', 'sys', 'socket', 'subprocess', 'pathlib', 'open', 'eval', 'exec', 'globals', 'getattr', 'compile',
                  'skip', 'xfail', '__import__', 'environ', 'getenv', 'system', 'popen', 'connect'}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules = [node.module or ''] if isinstance(node, ast.ImportFrom) else [name.name for name in node.names]
            if any(name.split('.')[0] not in allowed_packages for name in modules):
                raise ValueError('Unsafe or unsupported imports in proposed test.')
        name = getattr(node, 'id', getattr(node, 'attr', ''))
        if name in prohibited or (name.startswith('__') and name != '__doc__'):
            raise ValueError('Unsafe operations or test bypasses in proposed test.')
    # Static findings are a proposal filter, never an execution allowlist.


def _acceptance_source_context(original, evidence):
    """Expose bounded original-source excerpts for the cited repository pointers."""
    excerpts = {}
    for pointer in evidence[:12]:
        match = re.fullmatch(r'([^:]+):L(\d+)-(\d+)', pointer)
        if match is None or match.group(1) not in original:
            continue
        path, start, end = match.group(1), int(match.group(2)), int(match.group(3))
        lines = original[path].decode('utf-8').splitlines()
        if start < 1 or end < start or end > len(lines):
            continue
        excerpt = '\n'.join(f'{number}: {lines[number - 1]}'
                            for number in range(start, min(end, start + 79) + 1))
        excerpts[pointer] = excerpt[:4000]
    return excerpts


class TestingAgent:
    __test__ = False

    def __init__(self, profile, *, runner=None, graph=None, proposal_model=None, repair_cycles=2, full=False):
        self.profile = profile
        self.runner = runner or TrustedTestRunner()
        self.graph = graph
        self.proposal_model = proposal_model
        self.repair_cycles = max(0, min(repair_cycles, 2))
        self.full = full

    def run(self, payload, root, *, repair=None, progress=None):
        started = perf_counter()
        try:
            return self._run(payload, Path(root).resolve(), started, repair, progress).model_dump()
        except (WorkspaceError, OSError, ValidationError, KeyError, TypeError, ValueError, SyntaxError) as error:
            detail = str(error) if isinstance(error, WorkspaceError) else 'Testing handoff or execution profile could not be verified.'
            return TestingResult(blocking_issues=[detail], execution_duration_ms=round((perf_counter()-started)*1000, 1)).model_dump()

    def _run(self, payload, root, started, repair, progress):
        state = TestingResult()
        original_handoff = _fingerprint(payload.get('handoff'))
        for cycle in range(self.repair_cycles + 1):
            if progress:
                progress('testing', f'P5 verification of revision {cycle + 1} started.')
            try:
                coding, original, patched = verify_handoff(payload, root)
                if _fingerprint(payload['handoff']) != original_handoff:
                    raise WorkspaceError('Repair changed the original adaptive scope or evidence.')
            except (WorkspaceError, ValidationError, KeyError, TypeError) as error:
                reason = str(error) if isinstance(error, WorkspaceError) else 'No eligible P4 patch was supplied.'
                state.status, state.failure_category = 'blocked', 'scope_or_provenance'
                state.blocking_issues = [reason]
                break
            state.request, state.handoff_fingerprint = coding.developer_request, coding.handoff_fingerprint
            state.source_fingerprint, state.patched_fingerprint, state.patch_sha256 = coding.source_fingerprint, coding.patched_fingerprint, coding.patch_sha256
            state.final_patch = coding.patch
            if (getattr(self.profile, 'requires_acceptance', False) and self.proposal_model is not None
                    and not any(c.original == 'fail' for c in self.profile.available_tests.values())):
                self._prepare_isolated_acceptance(state, coding, original)
            selected, discovery = select_checks(coding, self.profile, self.graph, self.full)
            state.selected, state.discovery = selected, discovery
            base_files, patched_files = self.profile.prepare(root, original, patched)
            if hasattr(self.profile, 'verify_requirements'):
                self.profile.verify_requirements(coding)
            a = self.runner.run(base_files, selected, trusted_profile=self.profile)
            b = self.runner.run(patched_files, selected, trusted_profile=self.profile)
            state.baseline, state.patched = a.model_dump(), b.model_dump()
            state.comparison = compare(a, b)
            active = set(self.profile.required) | set(selected)
            checked = {node: _satisfied(self.profile.available_tests[node], a, b) for node in active}
            state.policy_verification = self._policy(coding, checked, a.status == b.status == 'completed')
            state.status, state.failure_category, state.blocking_issues = self._outcome(coding, a, b, checked, state)
            if (state.status == 'passed' and getattr(self.profile, 'requires_acceptance', False)
                    and not any(check.original == 'fail' for check in self.profile.available_tests.values())):
                state.status, state.failure_category = 'incomplete', 'missing_evidence'
                state.blocking_issues = ['No independent fail-to-pass acceptance check covers this change.']
            if progress:
                progress('testing', f'P5 comparison finished with {state.status}. Original run {a.status}, patched run {b.status}.')
            if (state.failure_category == 'missing_evidence' and self.proposal_model is not None
                    and not getattr(self.profile, 'requires_acceptance', False)):
                self._propose(state, coding, original)
            if state.failure_category != 'implementation_defect' or repair is None or cycle == self.repair_cycles:
                break
            failing = state.comparison['introduced_failures']
            if any(node in _nodes(b, check.node) for check in self.profile.available_tests.values()
                   if not check.repair_feedback_allowed for node in failing):
                state.blocking_issues.append('A held-out failure requires independent review; no hidden test details were sent to P4.')
                break
            feedback = [{'test_id': node, 'assertion_and_traceback': redact_cloudflare_secrets(b.outcomes[node]['detail']),
                         'expected': 'The previously passing regression must still pass.',
                         'observed': 'The regression failed after applying the patch.'} for node in failing]
            record = {'cycle': cycle + 1, 'previous_patch_sha256': state.patch_sha256, 'feedback': feedback,
                      'baseline': state.baseline, 'patched': state.patched}
            state.repair_history.append(record)
            if progress:
                progress('repairing', f'Bounded P4 repair {cycle + 1} requested after a trusted regression.')
            repaired = repair(feedback, coding.patch_sha256)
            repair_coding = repaired.get('coding') or {}
            state.model_call_counts['repair'] += repair_coding.get('attempts', 0)
            state.provider_calls.extend({**call, 'phase': 'coding_repair', 'cycle': cycle + 1}
                                        for call in repair_coding.get('provider_calls', []))
            record['new_patch_sha256'] = repair_coding.get('patch_sha256')
            if (repair_coding.get('attempts', 0) > 1 or _fingerprint(repaired.get('handoff')) != original_handoff
                    or not repair_coding.get('ready_for_p5')):
                state.blocking_issues.append('P4 repair did not return an eligible patch within the existing scope and single-call repair budget.')
                break
            payload = repaired
        state.eligible_for_completion = state.status == 'passed'
        state.human_escalation_required = not state.eligible_for_completion
        state.execution_duration_ms = round((perf_counter() - started) * 1000, 1)
        return state

    def _policy(self, coding, checked, executed):
        rows = []
        for rule in coding.enterprise_constraints:
            checks = next((nodes for prefix, nodes in self.profile.policy_checks.items() if rule['rule'].startswith(prefix)), [])
            review_note = getattr(self.profile, 'policy_review_notes', {}).get(rule['id'])
            if not checks:
                status = 'reviewed_not_executable' if review_note else 'not_verified'
            elif not executed:
                status = 'uncertain'
            elif any(node not in checked for node in checks):
                status = 'not_verified'
            else:
                status = 'verified_by_check' if all(checked[node] for node in checks) else 'failed'
            rows.append({'id': rule['id'], 'source': rule['source'], 'checks': checks, 'status': status})
        return rows

    @staticmethod
    def _outcome(coding, a, b, checked, state):
        if 'blocked' in (a.status, b.status):
            return 'blocked', 'environment', ['No execution profile approves the baseline and patched source.']
        if 'timeout' in (a.status, b.status):
            return 'incomplete', 'test_timeout', ['At least one trusted test run timed out.']
        if (a.status != 'completed' or b.status != 'completed' or a.environment != b.environment
                or any(row['status'] == 'error' for run in (a, b) for row in run.outcomes.values())):
            return 'incomplete', 'environment', ['Test collection, dependency or execution environment failed.']
        if state.comparison['changed_collection'] or state.comparison['changed_skip_behavior']:
            return 'incomplete', 'missing_evidence', ['Collection or skip behavior changed between snapshots.']
        if state.comparison['introduced_failures']:
            return 'failed', 'implementation_defect', ['A trusted passing baseline test regressed after patching.']
        if state.comparison['unchanged_failures']:
            return 'incomplete', 'existing_baseline_defect', ['A required failure is present in both baseline and patch.']
        if (not checked or not all(checked.values()) or state.discovery['missing_suggestions']
                or any(rule['status'] != 'verified_by_check' for rule in state.policy_verification)
                or not coding.acceptance_criteria):
            return 'incomplete', 'missing_evidence', ['At least one required acceptance, regression, or policy check is missing, skipped or unverified.']
        return 'passed', None, []

    def _prepare_isolated_acceptance(self, state, coding, original):
        """Screen a generated proposal; only a Docker profile can admit its bytes."""
        if not hasattr(self.profile, 'add_generated_test'):
            return
        context = json.dumps({'request': coding.developer_request,
                              'source_excerpts': _acceptance_source_context(original, coding.repository_evidence),
                              'evidence': coding.repository_evidence,
                              'rules': coding.enterprise_constraints,
                              'criteria': coding.acceptance_criteria}, ensure_ascii=False)
        if len(context) > 100_000 or redact_cloudflare_secrets(context) != context:
            state.generated_tests.append({'status': 'blocked', 'reason': 'Unsafe test context.'})
            return
        model = self.proposal_model
        start = len(model.calls) if isinstance(model, CloudflareChat) else 0
        state.model_call_counts['test_generation'] += 1
        try:
            value = model.with_structured_output(TestProposal).invoke(
                'Propose one deterministic pytest acceptance test from original source and requirements only. '
                'It must fail before the requested behavior and pass after a correct change. '
                'Use no network, secrets, filesystem mutations, skip or xfail.\n' + context)
            proposal = TestProposal.model_validate(value)
            if redact_cloudflare_secrets(proposal.model_dump_json()) != proposal.model_dump_json():
                raise ValueError('Protected configuration in generated test.')
            validate_generated_test(proposal, coding,
                                    allowed_packages=(self.profile.repository, 'pytest'))
            self.profile.add_generated_test(proposal)
        except (StructuredOutputError, ValidationError, CloudflareError, ValueError, WorkspaceError):
            state.generated_tests.append({'status': 'rejected',
                                          'reason': 'Isolated acceptance proposal failed validation.'})
        else:
            state.generated_tests.append({'status': 'scheduled_isolated', 'proposal': proposal.model_dump()})
        finally:
            if isinstance(model, CloudflareChat):
                state.provider_calls.extend({**call, 'phase': 'test_generation'} for call in model.calls[start:])

    def _propose(self, result, coding, original):
        model = self.proposal_model
        context = json.dumps({'request': coding.developer_request, 'source': {p: b.decode('utf-8') for p, b in original.items()},
                              'evidence': coding.repository_evidence, 'rules': coding.enterprise_constraints,
                              'criteria': coding.acceptance_criteria, 'suggested_cases': coding.proposed_tests}, ensure_ascii=False)
        if redact_cloudflare_secrets(context) != context or len(context) > 100_000:
            result.generated_tests.append({'status': 'blocked', 'reason': 'Test context exceeds the safe disclosure boundary.'})
            return
        start = len(model.calls) if isinstance(model, CloudflareChat) else 0
        result.model_call_counts['test_generation'] += 1
        try:
            value = model.with_structured_output(TestProposal).invoke(
                'Propose one focused pytest acceptance test from requirements and original source only. '
                'Use local fixtures, no network, destructive calls, secrets or skip/xfail. Cite exact evidence.\n' + context)
            proposal = TestProposal.model_validate(value)
            if redact_cloudflare_secrets(proposal.model_dump_json()) != proposal.model_dump_json():
                raise ValueError('The proposed test included protected configuration.')
            validate_generated_test(proposal, coding)
        except (StructuredOutputError, ValidationError, CloudflareError):
            result.generated_tests.append({'status': 'rejected', 'reason': 'Provider or test proposal format failed.'})
        except ValueError as error:
            result.generated_tests.append({'status': 'rejected', 'reason': str(error)})
        else:
            result.generated_tests.append({'status': 'not_executed', 'proposal': proposal.model_dump(),
                                           'reason': 'No approved isolation backend for arbitrary generated tests.'})
        finally:
            if isinstance(model, CloudflareChat):
                result.provider_calls.extend({**call, 'phase': 'test_generation'} for call in model.calls[start:])
