import { useState } from 'react'
import { Activity, ArrowDownToLine, ArrowLeft, CheckCircle2, ChevronRight, Clock3, FileCode2, GitBranch,
  GitPullRequest, ListChecks, ShieldAlert } from 'lucide-react'
import { activeStates, base, counts, diffLines, executionLabel, fields, label, list, runRepository, type Fields, type Json,
  type Options, type Run } from './model'

const tabs = ['Activity', 'Evidence', 'Plan', 'Patch', 'Verification']
const string = (value: Json | undefined) => typeof value === 'string' ? value : ''
const displayPolicyPath = (value: Json | undefined) => {
  const path = string(value).replaceAll('\\', '/')
  const marker = '/demo-corpus/'
  const position = path.lastIndexOf(marker)
  return position < 0 ? path : path.slice(position + 1)
}
const when = (date: string) => new Date(date).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })
const ms = (value: Json | undefined) => typeof value === 'number' ? (value / 1000).toFixed(2) + ' s' : '—'

function SimpleList({ items }: { items: Json[] }) {
  return items.length ? <ul className="facts">{items.map((item, i) =>
    <li key={i}>{typeof item === 'object' ? string(fields(item).detail) || JSON.stringify(item) : String(item)}</li>)}</ul> : null
}

function Grid({ rows }: { rows: [string, string][] }) {
  return <dl className="details-grid">{rows.map(([name, value]) =>
    <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}</dl>
}

function Evidence({ result, onEvidence }: { result: Fields; onEvidence: (pointer: string) => void }) {
  const grounding = fields(result.grounding ?? fields(result.handoff).grounding)
  const pointers = list(grounding.repository_evidence)
  const retrieved = list(result.retrieved_repository_evidence)
  const rules = list(grounding.policy_evidence)
  const excerpts = rules.length ? rules : list(grounding.retrieved_policy_evidence)
  const effectivePointers = pointers.length ? pointers : retrieved
  return <div className="stack">
    <section className="panel inner"><h2>Repository evidence</h2>
      <p>{pointers.length ? 'Source ranges cited by the workflow.' : 'Retrieved ranges awaiting scope verification.'}</p>
      {!effectivePointers.length && <p>No repository evidence recorded.</p>}
      <ul className="pointer-list">{effectivePointers.map((item, i) => <li key={i}>
        <button onClick={() => onEvidence(string(item))}><FileCode2 size={14} /><code>{string(item)}</code><ChevronRight size={15} /></button>
      </li>)}</ul>
    </section>
    <section className="panel inner"><h2>Enterprise constraints</h2>
      <p>{rules.length ? 'Sourced excerpts carried into assessment.' : 'Retrieved policy excerpts without verified applicability.'}</p>
      {!excerpts.length && <p>No policy excerpts recorded.</p>}
      {excerpts.map((item, i) => { const rule = fields(item); return <blockquote key={i}>
        <span className="badge neutral">{label(rule.id)}</span><p>{string(rule.rule)}</p><cite>{string(rule.source)}</cite>
      </blockquote> })}
    </section>
  </div>
}

function Plan({ result, onEvidence }: { result: Fields; onEvidence: (pointer: string) => void }) {
  const planner = fields(result.planner)
  const plan = fields(planner.plan)
  const fast = fields(result.decision).execution_path === 'fast'
  if (!Object.keys(planner).length) return <section className="panel inner"><h2>Implementation plan</h2><p>
    {fast ? 'Detailed planning was skipped. Coding used the fast change specification.' : 'This run has no recorded plan.'}
  </p><SimpleList items={list(fields(result.handoff).acceptance_criteria)} /></section>
  return <section className="panel inner"><h2>{result.historical_planner_only ? 'Historical plan under review' : 'Implementation plan'}</h2>
    <Grid rows={([['Structural validity', label(planner.valid)], ['Semantic verdict', label(planner.semantic_review_verdict)],
      ['Generation attempts', label(planner.attempts)], ['Review calls', label(planner.review_calls)]])} />
    {string(planner.error) && <p>{string(planner.error)}</p>}
    <SimpleList items={list(planner.validation_errors)} />
    <SimpleList items={list(fields(fields(planner.semantic_review).review).findings)} />
    {Object.keys(plan).length > 0 && <>
      <h3>Affected files</h3>
      {list(plan.affected_files).map((value, i) => { const file = fields(value); return <div className="row-card" key={i}>
        <code>{string(file.path)}</code><p>{list(file.symbols).join(', ')}</p>
        {list(file.evidence).map(pointer => <button key={string(pointer)} className="text-button" onClick={() => onEvidence(string(pointer))}>{string(pointer)}</button>)}
      </div> })}
      <h3>Implementation steps</h3>
      {list(plan.steps).map((value, i) => { const step = fields(value); return <article key={i} className="row-card">
        <strong>{label(step.id ?? step.step_id)} · {string(step.title ?? step.description)}</strong>
        {step.title && <p>{string(step.description)}</p>}
        <Grid rows={([['Dependencies', list(step.depends_on ?? step.dependencies).join(', ') || 'None'],
          ['Constraints', list(step.constraint_ids).join(', ') || 'None'], ['Acceptance', string(step.acceptance_criteria)]])} />
      </article> })}
      <h3>Existing tests</h3><SimpleList items={list(fields(plan.tests).existing_to_run)} />
      <h3>Proposed tests</h3><SimpleList items={list(fields(plan.tests).new_to_add)} />
    </>}
  </section>
}

function Patch({ run, result, onEvidence }: { run: Run; result: Fields; onEvidence: (pointer: string) => void }) {
  const [initial, setInitial] = useState(false)
  const coding = fields(result.coding)
  const testing = fields(result.testing)
  const final = string(testing.final_patch)
  const proposal = string(coding.patch)
  const patch = initial ? proposal : final || proposal
  const changed = list(coding.affected_files).map(item => string(fields(item).path))
  return <div className="stack">
    <section className="panel inner"><div className="section-title"><div><h2>Patch verification</h2>
      <p>{run.state === 'completed' ? 'Verified proposal for the bound original source snapshot.' : 'P4 proposal and validation evidence.'}</p></div>
      {run.state === 'completed' && <a className="secondary" href={base + '/' + run.id + '/artifacts/patch'}><ArrowDownToLine size={15} /> Download patch</a>}</div>
      <Grid rows={([['Patch SHA-256', string(initial ? coding.patch_sha256 : testing.patch_sha256 ?? coding.patch_sha256) || '—'],
        ['P4 scope validation', label(coding.scope_validation_passed)], ['P4 Python syntax', label(coding.syntax_validation_passed)],
        ['P4 replay', label(coding.patch_reproduced)], ['P5 behavioral status', label(testing.status)]])} />
      {changed.length > 0 && <><h3>Files in scope</h3><SimpleList items={Object.keys(fields(coding.source_files_sha256))} />
        <h3>Changed files</h3><SimpleList items={changed} /></>}
      {list(coding.repository_evidence).map(pointer => <button key={string(pointer)} className="text-button" onClick={() => onEvidence(string(pointer))}>{string(pointer)}</button>)}
      {list(coding.enterprise_constraints).length > 0 && <><h3>Linked constraints</h3>
        <SimpleList items={list(coding.enterprise_constraints).map(item => fields(item).id + ' · ' + string(fields(item).rule))} /></>}
    </section>
    <section className="panel diff"><div className="code-title"><GitPullRequest size={16} /> Unified diff
      {final && proposal && final !== proposal && <button className="text-button" onClick={() => setInitial(value => !value)}>
        {initial ? 'View final revision' : 'View initial proposal'}</button>}</div>
      {patch ? <div className="diff-lines" role="region" aria-label="Original and proposed source changes" tabIndex={0}>
        {diffLines(patch).map(row => <div key={row.id} className={row.kind}><span>{row.before}</span><span>{row.after}</span><code>{row.line || ' '}</code></div>)}
      </div> : <p className="inner">No patch was generated.</p>}
    </section>
  </div>
}

function TestResult({ title, data }: { title: string; data: Fields }) {
  const totals = counts(data)
  return <section className="panel inner"><h3>{title}</h3>
    <p>{label(data.status)} · {ms(data.duration_ms)}</p>
    <Grid rows={Object.entries(totals).map(([name, value]) => [name, Object.keys(data).length ? String(value) : '—'])} />
    <div className="test-cases">{Object.entries(fields(data.outcomes)).map(([test, value]) =>
      <details key={test}><summary><code>{test}</code><span className={'badge ' + fields(value).status}>{label(fields(value).status)}</span></summary>
        {fields(value).detail && <pre>{string(fields(value).detail)}</pre>}</details>)}</div>
    {!!Object.keys(data).length && <details className="row-card"><summary>Execution provenance</summary>
      <pre>{JSON.stringify({ command: data.command, environment: data.environment, collected: data.collected }, null, 2)}</pre>
    </details>}
  </section>
}

function Verification({ run, result }: { run: Run; result: Fields }) {
  const testing = fields(result.testing)
  const difference = fields(testing.comparison)
  const repairs = list(testing.repair_history)
  const sections: [string, Json | undefined][] = [['Introduced failures', difference.introduced_failures],
    ['Pre-existing failures', difference.unchanged_failures], ['Resolved failures', difference.resolved_failures],
    ['Unchanged passing tests', difference.unchanged_passes], ['Collection changes', difference.changed_collection],
    ['Skip changes', difference.changed_skip_behavior], ['Missing suggested tests', fields(testing.discovery).missing_suggestions]]
  return <div className="stack">
    <section className="panel inner"><h2>Verification</h2><p>{run.isolation}</p>
      <Grid rows={([['Verdict', label(testing.status)], ['Completion eligible', label(testing.eligible_for_completion)],
        ['P5 duration', ms(testing.execution_duration_ms)], ['Repair cycles', String(repairs.length)]])} />
      <SimpleList items={list(testing.blocking_issues)} />
      {sections.filter(([, value]) => list(value).length).map(([name, value]) =>
        <div key={name}><h3>{name}</h3><SimpleList items={list(value)} /></div>)}
    </section>
    {Boolean(testing.baseline || testing.patched) && <div className="verify-grid">
      <TestResult title="Baseline tests" data={fields(testing.baseline)} />
      <TestResult title="Patched tests" data={fields(testing.patched)} />
    </div>}
    <section className="panel inner"><h2>Policy verification</h2>
      {!list(testing.policy_verification).length && <p>No executable policy verification was recorded.</p>}
      {list(testing.policy_verification).map((value, i) => { const rule = fields(value); return <div key={i} className="row-card">
        <b>{label(rule.id)}</b> <span className="badge neutral">{label(rule.status)}</span><p>{displayPolicyPath(rule.source)}</p><SimpleList items={list(rule.checks)} />
      </div> })}
      {!!list(testing.generated_tests).length && <details className="row-card"><summary>Acceptance test proposals</summary>
        <pre>{JSON.stringify(testing.generated_tests, null, 2)}</pre></details>}
    </section>
    {repairs.length > 0 && <section className="panel inner"><h2>Automated repair</h2>
      {repairs.map((value, i) => { const entry = fields(value); return <details className="row-card" key={i} open>
        <summary>Repair {label(entry.cycle)}</summary>
        <Grid rows={([['Previous patch', string(entry.previous_patch_sha256)], ['Revised patch', string(entry.new_patch_sha256)]])} />
        {list(entry.feedback).map((message, j) => { const info = fields(message); return <div key={j} className="row-card">
          <code>{string(info.test_id)}</code><p>{string(info.observed)} {string(info.expected)}</p><pre>{string(info.assertion_and_traceback)}</pre>
        </div> })}
      </details> })}
    </section>}
  </div>
}

function Intervention({ run, options, busy, onSubmit }: { run: Run; options?: Options; busy: boolean;
  onSubmit: (path: string, body: object) => Promise<void> }) {
  const [notes, setNotes] = useState('')
  const [profile, setProfile] = useState('')
  const data = run.intervention
  const actions = list(data.available_actions)
  if (run.state !== 'awaiting_human' && !Object.keys(fields(run.result?.escalation)).length) return null
  return <section className="panel intervention">
    <div className="panel-title"><div className="icon-tile"><ShieldAlert size={19} /></div><div>
      <h2>{run.state === 'awaiting_human' ? 'Human intervention required' : 'Completion blocker'}</h2>
      <p>{label(data.stage)} · {label(data.reason)}</p></div></div>
    <SimpleList items={list(data.blocking_issues)} />
    {data.suggested_resolution && <p>{string(data.suggested_resolution)}</p>}
    {run.mode === 'replay' && <p>This is a historical run. Start a live request to submit new information.</p>}
    {(actions.includes('clarify') || actions.includes('retry')) && <form onSubmit={e => {
      e.preventDefault()
      void onSubmit('/' + run.id + '/resume', { revision: run.revision, action: actions.includes('clarify') ? 'clarify' : 'retry',
        notes, template: profile || null })
    }}>
      {actions.includes('clarify') && <label>Clarify as an exact supported request
        <select value={profile} onChange={e => setProfile(e.target.value)} required>
          <option value="">Select a verified profile</option>{options?.templates.map(t => <option key={t.id} value={t.id}>{t.title}</option>)}
        </select></label>}
      <label>Reason for reassessment<textarea required value={notes} onChange={e => setNotes(e.target.value)} maxLength={2000} rows={2} /></label>
      <button className="secondary" disabled={busy}>Record and {actions.includes('retry') ? 'retry' : 'reassess'}</button>
    </form>}
    {actions.includes('cancel') && <button className="text-button" disabled={busy}
      onClick={() => void onSubmit('/' + run.id + '/cancel', { revision: run.revision })}>Cancel workflow</button>}
  </section>
}

export function RunPanel({ run, onNew, onEvidence, onSubmit, options, busy }: {
  run: Run; onNew: () => void; onEvidence: (pointer: string) => void
  onSubmit: (path: string, body: object) => Promise<void>; options?: Options; busy: boolean
}) {
  const [tab, setTab] = useState('Activity')
  const result = run.result ?? {}
  const decision = fields(result.decision)
  const metrics = run.metrics ?? {}
  const live = activeStates.has(run.state)
  const historical = options?.demos.find(d => d.id === run.input.case)
  const runWorkspace = runRepository(run)
  const title = string(result.developer_request) || run.title
  return <>
    <section className="heading run-heading">
      <div className="breadcrumb"><button className="text-button" onClick={onNew}><ArrowLeft size={15} /> New change request</button><ChevronRight size={13} /> {run.id.slice(0, 8)}</div>
      <div className="run-badges"><span className={'badge ' + run.state}>{live ? <Activity size={13} /> : run.state === 'completed' ? <CheckCircle2 size={13} /> : <Clock3 size={13} />}{label(run.state)}</span>
        <span className="badge neutral">{executionLabel(run)}</span></div>
      <h1>{title.replace(/^CHANGE_REQUEST:\s*/i, '')}</h1>
      <p>{historical?.provenance ?? (runWorkspace ? `Current ${runWorkspace === 'click' ? 'Click' : 'Requests'} workspace` : 'Repository identity unavailable')} · {new Date(run.created_at).toLocaleDateString()} · {ms(run.duration_ms)}</p>
    </section>
    <Intervention run={run} options={options} busy={busy} onSubmit={onSubmit} />
    <div className="tabs" aria-label="Run views">{tabs.map(name => <button className={tab === name ? 'current' : ''} key={name}
      aria-pressed={tab === name} onClick={() => setTab(name)}>{name}</button>)}</div>
    {tab === 'Activity' && <div className="stack">
      <section className="panel inner"><div className="panel-title"><div className="icon-tile"><GitBranch size={18} /></div>
        <div><h2>Adaptive decision</h2><p>{live ? 'Waiting for assessment results.' : 'Scope, evidence, and validation requirements'}</p></div></div>
        <Grid rows={([['Execution path', label(decision.execution_path)], ['Task complexity', label(decision.task_complexity)],
          ['Risk level', label(decision.risk_level)], ['Evidence sufficient', label(decision.evidence_sufficient)],
          ['Planner invocations', label(metrics.planner_invocations)], ['Human intervention', label(decision.human_intervention_required)],
          ['Structural validation', label(metrics.structural_valid)], ['Semantic review', label(metrics.semantic_verdict)]])} />
        <SimpleList items={list(decision.decision_reasons)} />
        {!!Object.keys(fields(result.task_assessment)).length && <details className="row-card">
          <summary>Evidence-grounded task assessment</summary>
          <Grid rows={([['Repository', label(runRepository(run))], ['Retrieval snapshot', label(fields(result.index_provenance).snapshot_id)],
            ['Encoder revision', label(fields(result.index_provenance).model_revision)]])} />
          <pre>{JSON.stringify(result.task_assessment, null, 2)}</pre>
        </details>}
        <SimpleList items={list(fields(result.handoff).required_checks)} />
      </section>
      <section className="panel inner"><div className="panel-title"><div className="icon-tile"><ListChecks size={18} /></div>
        <div><h2>Execution activity</h2><p>{run.mode === 'replay' ? 'Archive events are recorded separately from the original execution.' : 'Events emitted by the running workflow.'}</p></div></div>
        <ol className="timeline">{run.events.map(event => <li key={event.revision}><span className={'dot ' + event.state} />
          <div><strong>{label(event.state)}</strong><p>{event.message}</p></div><time>{when(event.at)}</time>
        </li>)}</ol>
        {run.state === 'created' && <button className="secondary" disabled={busy} onClick={() =>
          void onSubmit('/' + run.id + '/cancel', { revision: run.revision })}>Cancel queued run</button>}
      </section>
      {run.metrics && <section className="panel inner"><h2>Recorded metrics</h2>
        <Grid rows={([['Provider', label(metrics.provider)], ['Model', label(metrics.model)], ['Coding attempts', label(metrics.coding_attempts)],
          ['Retrieval attempts', label(metrics.retrieval_attempts)], ['Repair cycles', label(metrics.repair_cycles)], ['Input tokens', label(metrics.input_tokens)],
          ['Output tokens', label(metrics.output_tokens)], ['Model latency', ms(metrics.model_latency_ms)],
          ['Workflow duration', ms(run.duration_ms)]])} />
        {!!Object.keys(fields(result.archive)).length && <><h3>Archive provenance</h3><pre>{JSON.stringify(result.archive, null, 2)}</pre></>}
      </section>}
    </div>}
    {tab === 'Evidence' && <Evidence result={result} onEvidence={onEvidence} />}
    {tab === 'Plan' && <Plan result={result} onEvidence={onEvidence} />}
    {tab === 'Patch' && <Patch run={run} result={result} onEvidence={onEvidence} />}
    {tab === 'Verification' && <Verification run={run} result={result} />}
  </>
}
