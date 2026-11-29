# Independent P7 reviewer package — draft, unsealed

This package is for an independent reviewer. **Do not run B1–B5 held-out comparisons from it.** The 30 entries in `P7_DATASET_MANIFEST.md` are candidate assignments with proposed behavior and reference criteria, not final tasks or hidden oracles. `P7_EXPERIMENT_PROTOCOL.md` defines the proposed common model, context, execution, scoring and telemetry rules. The three project-authored policy documents are copies of the currently indexed sources.

## Current package inventory

| File | SHA-256 |
| --- | --- |
| `P7_DATASET_MANIFEST.md` | `4977f413426d4c9fcf7047bcf94b2241435b0945ea0876d59368eca695b0a465` |
| `P7_EXPERIMENT_PROTOCOL.md` | `6d87024309f398aca156dcda9a677c457998d9e49beb9943c0305d38a5286e45` |
| `policies/change-policy.md` | `763a2d59c83a61d5e2b1b1b9048218e0a5e7f6742f7a0c6ccf838826548225ce` |
| `policies/redirect-security-policy.md` | `5a881c5590c536f883437b3733a888c2f53fbaea15cbb351dfacb029cb723192` |
| `policies/verification-policy.md` | `fbc1a5de05bde325d527ec5fea39ccb1902dc93a131337cbf01fbc5c7abe4d8e` |

These hashes identify the present draft bytes; they are **not** an independent seal.

## Missing independent review artifacts

- Exact task text, pinned base source and index identity, approved scope, and task-specific policy applicability for each candidate.
- Reference behavior and reference implementation or independently justified outcome for each task.
- Independent evaluator test files and their hashes, including discriminating fail-to-pass, pass-to-pass, policy and escalation checks. No private evaluator tests have been authored or supplied in this package.
- Pilot exclusion audit, reviewer identity and sign-off, immutable final manifest and sealed evaluator store outside all model-visible roots.

## Sealing instructions for the reviewer

1. Inspect every candidate for task clarity, source ancestry, feasibility on the pinned snapshot, applicable policy and independence from development pilots and archived demonstrations. Reject or replace unsuitable cases.
2. Freeze exact prompts and permitted basic source context for B1. Fix a single Gemma model identifier and provider configuration, context and call budgets, repository and policy snapshots, Docker image, run order and scoring rules shared across B1–B5.
3. Author and inspect independent evaluator tests outside the indexed repositories and the agent's accessible workspace. Confirm each oracle fails on the pinned baseline when a change is required, passes a reviewed reference behavior, and preserves relevant prior behavior. For expected escalations, verify that no unapproved patch or test execution occurs.
4. Record SHA-256 for every final task, source snapshot, policy, reference criterion and evaluator file in an immutable manifest. Sign the manifest and the development/held-out exclusion audit. Self-generated hashes above do not substitute for this step.
5. Make the sealed evaluator and labels inaccessible to retrieval, generation, planning and repair. Permit only the independent scorer to read them after each attempt. Keep every blocked, failed and incomplete attempt in the denominator.
6. Authorize held-out B1–B5 execution only after the package and independent seal are complete. Archive the reviewed manifest and all raw attempt telemetry.
