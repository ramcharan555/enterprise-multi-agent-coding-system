# P3 final validation — live Gemma 4

**Date** 28 November 2026 · **Model** `@cf/google/gemma-4-26b-a4b-it` · **Target** vendored Requests, `repositories/requests` · **Corpus** `demo-corpus/redirect/redirect-security-policy.md`

## Configuration and connectivity

The project `.venv` ran Python 3.11.9. Both required credentials loaded from the Git-ignored `.env`. The corresponding `.env.example` fields were blank. Gemma 4 was selected, and the provider used its standard Workers AI endpoint. The repository index contained 716 chunks and 716 vectors in the same ID order. The policy corpus resolved to the requested directory.

The sandboxed `scripts/test_cloudflare_connection.py` run returned a connection error after 223.5 ms. The same command with approved network access authenticated successfully and returned a real Gemma 4 completion (`finish_reason=stop`) in **2,913.5 ms**, using **27 input + 94 output = 121 tokens**. No credentials were printed.

## Developer request

> CHANGE_REQUEST: Modify HTTP redirect handling to prevent HTTPS-to-HTTP downgrade redirects while complying with the project's redirect security policy.

Repository hints were `Session resolve_redirects test_auth_is_stripped_on_http_downgrade test_should_strip_auth_http_downgrade test_manual_redirect_with_partial_body_read`. The entry point was `scripts/demo_planner.py --live` with `--output P3_LIVE_OUTPUT.json`. Both attempts used the real repository index and project-authored policy, with the same model and request.

## Initial strict run and targeted fix

The initial strict run gathered 12 repository pointers and three sourced constraints. All three real model generations ended at the 4,096-token cap. The structured-output handler rejected the truncated results before plan validation. The demo exited `1` without creating a plan artifact.

| Provider call | Latency (ms) | Input | Output | Total |
| --- | ---: | ---: | ---: | ---: |
| 1 | 106,929.6 | 14,445 | 4,096 | 18,541 |
| 2 | 76,651.9 | 14,480 | 4,096 | 18,576 |
| 3 | 75,632.3 | 14,479 | 4,096 | 18,575 |

The existing adapter now requests `enable_thinking=false` in Gemma 4's chat-template settings and strips a leading tagged thought block if present. Prompt instructions ask for concise JSON and explicit handling of each policy requirement. The Planner abbreviates oversized source excerpts while preserving exact retrieval pointers. The excerpt limit leaves the complete 122-line `resolve_redirects` body in the prompt. The Cloudflare configuration, deterministic rules and three-attempt limit remain in use. [Cloudflare model interface](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/) · [Google's Gemma 4 chat template](https://huggingface.co/google/gemma-4-26B-A4B-it/blob/main/chat_template.jinja)

## First retry and repair feedback

The first retry returned complete structured responses within the output cap. It exhausted three attempts without passing structural validation. On the final attempt, the validator rejected a `create` action for existing `src/requests/exceptions.py`, an unknown symbol, missing evidence, a pointer with an appended symbol name, and an undeclared test file. The final draft also proposed propagating a blocking exception under `allow_redirects=False` and retaining the old integration test expectation, both of which needed revision. That run exited `1` and did not save an approved result.

| Provider call | Latency (ms) | Input | Output | Total |
| --- | ---: | ---: | ---: | ---: |
| 1 | 27,815.8 | 11,201 | 1,273 | 12,474 |
| 2 | 31,357.0 | 11,429 | 1,326 | 12,755 |
| 3 | 19,818.7 | 11,487 | 1,375 | 12,862 |

The Planner now lists exact pointers separately, explains the affected-file and existing-symbol rules, and gives a repair call both the previous parsed draft and validator feedback. The prompt also asks for a test that observes zero attempts at a prohibited action and calls for revising previous test expectations that conflict with the policy. The validation rules did not change.

## Second retry and remaining issues

The second retry resolved the preceding citation, symbol and missing-file errors. Its final draft still declared `tests/test_requests.py` twice and failed structural validation. It also proposed changing the direct `should_strip_auth` helper test to expect a redirect exception. That helper evaluates credential stripping and should keep its direct behavior. The next prompt explicitly requires one affected-file declaration per path, distinguishes no-follow and mixed-scheme chains, and says to preserve independent helper contracts. It lists retrieved symbols instead of sending the full symbol inventory to the model.

| Provider call | Latency (ms) | Input | Output | Total |
| --- | ---: | ---: | ---: | ---: |
| 1 | 25,149.4 | 11,522 | 1,210 | 12,732 |
| 2 | 26,436.9 | 12,524 | 1,357 | 13,881 |
| 3 | 35,674.6 | 12,560 | 1,357 | 13,917 |

## Saved live result and structural validation

The final strict demo used real Cloudflare Gemma 4 and exited `0` after **one generation attempt**. The provider call took **33,171.1 ms** and used **6,372 input + 1,718 output = 8,090 tokens**, with `finish_reason=stop`. The demo saved the genuine result in [P3_LIVE_OUTPUT.json](P3_LIVE_OUTPUT.json). Its `valid=true` records the deterministic check only.

I parsed the saved result as a `ChangePlan`, reran the validator against the saved pointers and current repository graph, and independently matched all 12 cited line ranges to the checked-out Requests source. I checked that every affected symbol exists in its named file. The plan modifies `src/requests/sessions.py` and `tests/test_requests.py`. Affected symbols include the correct implementation method, `SessionRedirectMixin.resolve_redirects`, plus the parent `Session` class and `session` factory. The factory and several named tests are broader than the steps require. `Session.send` is mentioned as a possible change and is within the cited `Session` range. All dependency edges resolve and the step graph is acyclic. `step_1` has no dependency and cites `C1`. `step_2` depends on `step_1` and cites `C1` and `C3`. `step_3` depends on both prior steps and cites `C2`.

| Repository evidence | Verified symbol |
| --- | --- |
| `src/requests/sessions.py:L395-905` | `Session`, including `send` and its `Response.next` setup |
| `src/requests/sessions.py:L186-307` | `resolve_redirects` |
| `src/requests/sessions.py:L908-920` | `session` |
| `tests/test_requests.py:L1946-1948` | `test_should_strip_auth_http_downgrade` |
| `tests/test_requests.py:L1988-2005` | `test_manual_redirect_with_partial_body_read` |
| `tests/test_requests.py:L1921-1931` | `test_auth_is_stripped_on_http_downgrade` |
| `tests/test_requests.py:L262-275` | `test_HTTP_302_TOO_MANY_REDIRECTS_WITH_PARAMS` |
| `tests/test_requests.py:L239-249` | `test_HTTP_307_ALLOW_REDIRECT_POST_WITH_SEEKABLE` |
| `tests/test_requests.py:L228-237` | `test_HTTP_307_ALLOW_REDIRECT_POST` |
| `tests/test_requests.py:L214-218` | `test_HTTP_302_ALLOW_REDIRECT_GET` |
| `tests/test_requests.py:L306-311` | `test_http_303_changes_post_to_get` |
| `tests/test_requests.py:L251-260` | `test_HTTP_302_TOO_MANY_REDIRECTS` |

All three rules in [the original policy](demo-corpus/redirect/redirect-security-policy.md) were retained verbatim in the saved result. I checked the texts against that file. Runtime constraint IDs are `C1` for transport security (`RS-1`), `C2` for verification (`RS-3`), and `C3` for compatibility (`RS-2`).

## Independent policy review

| Requirement | Assessment |
| --- | --- |
| `RS-1` Prevent any HTTPS-to-HTTP hop | **Partial, with a blocking contradiction.** `step_1` places the scheme check inside the loop after target resolution and before `self.send()`. This covers a later downgrade in automatic following. `step_2` tells the implementer to store the forbidden HTTP `PreparedRequest` in `_next`. `Session.send` populates `_next` via `yield_requests=True` and callers can use `Response.next` to obtain and send it. The plan must define the block before either dispatch or yield and specify a Requests-compatible failure without credentials or a full sensitive URL. It leaves the exception type and error-text decision open. |
| `RS-2` Preserve permitted redirects and no-follow semantics | **Incomplete.** `step_3` names all three permitted scheme transitions. Placing the guard after URL resolution is appropriate. The plan identifies scheme-relative handling as a risk but does not require explicit relative and scheme-relative tests or specify how no-follow returns the original response without furnishing a sendable downgrade. Its proposed no-follow test would enforce the policy conflict. |
| `RS-3` Deterministically prove no insecure transmission | **Incomplete.** The plan proposes a later-hop test and names existing history-limit, method/body and authentication cases. Its criteria only say the downgrade is blocked. They do not specify an instrumented transport assertion with zero dispatches to the HTTP target or explicit coverage of `HTTP → HTTPS → HTTP`. The plan calls for reconciling the old end-to-end downgrade test and keeps the direct stripping test in `existing_to_run`. That distinction should be explicit in the acceptance criteria. Retain an unrelated auth regression such as `test_auth_is_retained_for_redirect_on_host` and run the existing redirect-history case. |

The proposed tests have not been implemented or executed. No vendored Requests files or index artifacts changed during this validation. The generated JSON records the model's proposal as returned, including its policy conflicts.

## Regression verification

- Targeted Cloudflare, Planner, router, and orchestrator tests passed **50/50**. This includes the Gemma 4 chat-template argument and tagged reasoning extraction checks.
- The complete root suite passed **115/115** in 69.75 seconds with cached CodeT5+ and offline model flags.
- `git diff --check` passed. The live artifact and `.env` are ignored by Git. The saved artifact and report were checked in-process for the configured credential values without displaying them.

## Readiness decision

**P3 INCOMPLETE — BLOCKERS REMAIN.** Live connectivity, structured generation, evidence retrieval and deterministic validation are demonstrated. The saved draft needs a revision that prevents a sendable downgrade in the no-follow path, explicitly protects permitted target resolution and authentication behavior, and makes the zero-dispatch proof observable. A subsequent live plan needs to pass the same structural checks and a fresh manual review before P4.

## Complete generated ChangePlan

This is the plan from the saved live artifact. Its policy gaps are documented above.

```json
{
  "task_summary": "Modify the redirect handling logic in `Session.resolve_redirects` to prevent HTTPS-to-HTTP downgrade redirects. This involves checking the scheme of the current request against the scheme of the target URL for every hop in a redirect chain. If a downgrade is detected, the redirect must be blocked by raising a specific exception before the HTTP request is transmitted. The implementation must also ensure that `allow_redirects=False` mode correctly exposes the blocked next hop via the `_next` attribute without violating security policies.",
  "assumptions": [
    "A new exception type or a standard `requests.exceptions.RequestException` subclass will be used to signal a blocked downgrade redirect.",
    "The `resolve_redirects` generator is the primary location for intercepting the redirect chain.",
    "The existing `should_strip_auth` logic remains valid for legitimate (non-downgrade) HTTP transitions but is superseded by the block for HTTPS-to-HTTP."
  ],
  "open_questions": [
    "What is the most appropriate exception class to use that is 'Requests-compatible' for a security-related block?",
    "Should the error message contain the target URL? (Policy says avoid full sensitive URLs in error text)."
  ],
  "affected_files": [
    {
      "path": "src/requests/sessions.py",
      "action": "modify",
      "symbols": [
        "Session",
        "resolve_redirects",
        "session"
      ],
      "reason": "Modify `resolve_redirects` to implement the scheme check and block HTTPS-to-HTTP downgrades. Update `Session.send` to handle the new exception if necessary.",
      "evidence": [
        "src/requests/sessions.py:L395-905",
        "src/requests/sessions.py:L186-307",
        "src/requests/sessions.py:L908-920"
      ]
    },
    {
      "path": "tests/test_requests.py",
      "action": "modify",
      "symbols": [
        "test_HTTP_302_ALLOW_REDIRECT_GET",
        "test_HTTP_302_TOO_MANY_REDIRECTS",
        "test_HTTP_302_TOO_MANY_REDIRECTS_WITH_PARAMS",
        "test_HTTP_307_ALLOW_REDIRECT_POST",
        "test_HTTP_307_ALLOW_REDIRECT_POST_WITH_SEEKABLE",
        "test_auth_is_stripped_on_http_downgrade",
        "test_http_303_changes_post_to_get",
        "test_manual_redirect_with_partial_body_read",
        "test_should_strip_auth_http_downgrade"
      ],
      "reason": "Update existing tests to reflect the new security policy (e.g., auth stripping vs. blocking) and add new deterministic tests for blocked downgrades and mixed-scheme chains.",
      "evidence": [
        "tests/test_requests.py:L1946-1948",
        "tests/test_requests.py:L1988-2005",
        "tests/test_requests.py:L1921-1931",
        "tests/test_requests.py:L262-275",
        "tests/test_requests.py:L239-249",
        "tests/test_requests.py:L228-237",
        "tests/test_requests.py:L214-218",
        "tests/test_requests.py:L306-311",
        "tests/test_requests.py:L251-260"
      ]
    }
  ],
  "steps": [
    {
      "id": "step_1",
      "description": "Implement scheme validation in `resolve_redirects` to detect HTTPS-to-HTTP downgrades.",
      "files": [
        "src/requests/sessions.py"
      ],
      "depends_on": [],
      "constraint_ids": [
        "C1"
      ],
      "acceptance_criteria": "The loop in `resolve_redirects` must check if `req.url` is HTTPS and the new `url` is HTTP. If so, it must raise an exception before `self.send` is called."
    },
    {
      "id": "step_2",
      "description": "Ensure `allow_redirects=False` preserves the blocked next hop.",
      "files": [
        "src/requests/sessions.py"
      ],
      "depends_on": [
        "step_1"
      ],
      "constraint_ids": [
        "C1",
        "C3"
      ],
      "acceptance_criteria": "When `allow_redirects` is False, the `_next` attribute of the response should contain the `PreparedRequest` that would have caused the downgrade, allowing inspection without executing the request."
    },
    {
      "id": "step_3",
      "description": "Update existing tests and add new regression tests for downgrade scenarios.",
      "files": [
        "tests/test_requests.py"
      ],
      "depends_on": [
        "step_1",
        "step_2"
      ],
      "constraint_ids": [
        "C2"
      ],
      "acceptance_criteria": "Tests must verify: 1) HTTPS -> HTTP is blocked. 2) HTTPS -> HTTPS is allowed. 3) HTTP -> HTTPS is allowed. 4) HTTP -> HTTP is allowed. 5) A chain like HTTPS -> HTTPS -> HTTP is blocked at the second hop. 6) `test_auth_is_stripped_on_http_downgrade` is reconciled with the new policy."
    }
  ],
  "tests": {
    "existing_to_run": [
      "test_HTTP_302_ALLOW_REDIRECT_GET",
      "test_HTTP_302_TOO_MANY_REDIRECTS",
      "test_HTTP_302_TOO_MANY_REDIRECTS_WITH_PARAMS",
      "test_HTTP_307_ALLOW_REDIRECT_POST",
      "test_HTTP_307_ALLOW_REDIRECT_POST_WITH_SEEKABLE",
      "test_auth_is_stripped_on_http_downgrade",
      "test_http_303_changes_post_to_get",
      "test_manual_redirect_with_partial_body_read",
      "test_should_strip_auth_http_downgrade"
    ],
    "new_to_add": [
      "test_https_to_http_downgrade_blocked",
      "test_mixed_scheme_chain_downgrade_blocked",
      "test_no_follow_mode_exposes_blocked_next_hop",
      "test_https_to_https_redirect_allowed"
    ]
  },
  "risks": [
    "Breaking existing code that relies on successful HTTP redirects from HTTPS (though this is a security violation, it is a breaking change).",
    "Incorrectly blocking legitimate scheme-relative redirects (e.g., '//example.com')."
  ]
}
```
