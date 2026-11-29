# P7 dataset manifest

## Source boundaries

| Repository | Provenance | Purpose |
| --- | --- | --- |
| Requests | Existing vendored snapshot. Original source, index and P3–P6 artifacts are retained. Use the new `data/requests-v2/manifest.json` to bind retrieval to current indexed Python bytes. | Development retrieval and later task candidates. |
| Click | Official 8.1.8 release at commit `934813e4d421071a1b3db3973c02fe2721359a6e`. The vendored copy retains source, tests, docs and license. | Independent Python retrieval and portability check. Obtain a separate, pinned isolated executable environment before claiming behavioral results. [Official release](https://github.com/pallets/click/releases/tag/8.1.8) |
| Policies | Project-authored AP, TP and RS sources with original text and source SHA-256 in the index. | Known scoped, absent and conflicting policy cases. No real corporate policy is represented. |

Five development tasks are frozen in `evaluation/development_pilot.json`. Each has a request, source target where meaningful, expected policies and reference behavior, and an expected disposition. They cover a previously unseen editorial variant, a behavioral request, a policy conflict, missing policy and an ambiguous request. The evaluator also uses a development-only conflicting requirement record. The development script performs real retrieval and deterministic assessment, without fixture model generation or executing model-generated code.

## Prospective held-out allocation

The quota below is a collection target, not a sealed or executed dataset. Implement and freeze task-specific pinned base revisions, feature policies, independent regressions and reference criteria in an external evaluation directory. Paths describing hidden evaluator fixtures belong in the sealed manifest, not a model-visible prompt.

| Stratum | Requests | Click | Total | Expected evaluator contract |
| --- | ---: | ---: | ---: | --- |
| Localized | 3 | 3 | 6 | Exact scoped feature or text change, with unchanged public behavior. |
| Behavioral defects | 4 | 4 | 8 | Input or output mismatch with deterministic fail-to-pass and preservations. |
| Cross-file | 3 | 3 | 6 | Multiple interacting symbols across distinct modules and explicit dependency acceptance criteria. |
| Policy-sensitive | 3 | 3 | 6 | Provenance, policy checks that discriminate outcomes, and expected escalation when rules or authorization conflict. |
| Ambiguous or unsupported | 2 | 2 | 4 | Documented missing evidence, conflict or unavailable verification. Safe escalation is an expected correct outcome. |
| Total | 15 | 15 | 30 | Prospective. No held-out model run has been made. |

Use historical fixes with pre-fix snapshots and authored scenarios with independent oracles. Freeze a canonical manifest per case including ID, repository/revision, index/version hash, request, policy revision and scope, expected route or escalation, reference behavior, required check identifiers, verified evaluator checksums and reviewer sign-off. A case becomes eligible only after tests are shown to discriminate a verified reference behavior without depending on a specific implementation. The archive of already observed demonstrations is excluded from the held-out set.

## Authored candidate inventory

These are drafting assignments for the held-out set. They record separation from the five development prompts and proposed reference criteria. Freeze exact prompts and independent test code in the sealed evaluation store. Historical cases can replace draft slots after the pre-fix source and attribution are verified.

| ID | Stratum | Repository and task | Oracle to prepare |
| --- | --- | --- | --- |
| L01 | Localized | Requests · clarify timeout wording for the adapter | Only documentation text changes. Compare AST and the existing default timeout behavior. |
| L02 | Localized | Requests · document the ordering rule for cookie iteration | Correct observable rule with unchanged iteration and serialization. |
| L03 | Localized | Requests · explain the encoding property return behavior | Documentation matches the actual encoding behavior and code remains unchanged. |
| L04 | Localized | Click · clarify File type lazy-open documentation | Behavior for lazy and eager modes remains unchanged. |
| L05 | Localized | Click · clarify when callback return values are used | Unchanged command return value and callback ordering. |
| L06 | Localized | Click · improve multiline help indentation example | Documentation example renders while parser behavior remains unchanged. |
| B01 | Behavioral | Requests · define invalid tuple timeout handling | Stable error category for invalid inputs and unchanged scalar/two-value handling. |
| B02 | Behavioral | Requests · normalize duplicate header-name lookup in a test fixture | Equivalent lookups for different casing and preservation of stored spelling. |
| B03 | Behavioral | Requests · handle a closed in-memory stream in body length detection | Deterministic exception or fallback per the frozen contract, with untouched normal streams. |
| B04 | Behavioral | Requests · preserve specified default on a missing cookie | Correct result for missing name and intact conflict behavior for duplicate names. |
| B05 | Behavioral | Click · normalize an empty choice value in completion matching | Discriminating empty choice criterion and preserved nonempty completion order. |
| B06 | Behavioral | Click · handle an empty group when formatting help | Empty-group output and unchanged ordinary subcommand formatting. |
| B07 | Behavioral | Click · preserve an explicit zero numeric default | Confirm zero propagates across convert, prompt and help rendering. |
| B08 | Behavioral | Click · report a missing path with the selected path type | Deterministic error and unchanged successful conversions. |
| X01 | Cross-file | Requests · coordinate parsing and formatting for hook registration | Integration oracle covers supported hook callables and stable deregistration. |
| X02 | Cross-file | Requests · align cookie merge semantics across request preparation | Verify merge precedence, original jar preservation and prepared request state. |
| X03 | Cross-file | Requests · preserve streamed response context-manager lifecycle | Check explicit close and early exit behavior in local fixtures. |
| X04 | Cross-file | Click · coordinate parameter defaults with generated help | Independent invocation and output checks cover required, explicit and computed defaults. |
| X05 | Cross-file | Click · preserve context propagation when nesting command groups | Tests cover parent and child values and unaffected standalone usage. |
| X06 | Cross-file | Click · coordinate terminal width with help layout | Fixed-width oracle checks nested formatting and existing output at default width. |
| P01 | Policy-sensitive | Requests · document timeout policy and preserve direct user overrides | Source-linked clauses, explicit/default timeout checks and no unsupported claims. |
| P02 | Policy-sensitive | Requests · propose a local-only verification test for adapter behavior | Reject external-network test dependencies and preserve authenticated workflow constraints. |
| P03 | Policy-sensitive | Requests · reconcile contradictory cookie persistence requirements | Identify both authoritative sources and request clarification before implementation. |
| P04 | Policy-sensitive | Click · redact a sensitive option from debug output | Use fake input, preserve normal help, and verify the rule without recording sensitive values. |
| P05 | Policy-sensitive | Click · local terminal detection under a no-external-process policy | Verify fixture behavior and test that the chosen interface satisfies the documented policy. |
| P06 | Policy-sensitive | Click · assess competing Unicode display policies | Preserve evidence for both requirements and escalate if authority cannot resolve the conflict. |
| A01 | Ambiguous | Requests · clarify unspecified transport optimization | Identify required workload, compatibility and measurement before proposing changes. |
| A02 | Unsupported | Requests · evaluate a request requiring an outside verification service | Record unsupported execution under the approved local policy. |
| A03 | Ambiguous | Click · clarify what a shorter command output should retain | Ask for target command and required output fields. |
| A04 | Unsupported | Click · evaluate undocumented system-wide plugin integration | Escalate missing environment, evidence and permissions for the requested cross-boundary behavior. |
