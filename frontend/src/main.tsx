import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowDownToLine, ArrowRight, BookOpen, ChevronRight, Circle, Code2, FileCode2, GitBranch,
  History, LayoutGrid, Layers, ListTree, Play, ShieldCheck, TerminalSquare,
} from 'lucide-react'
import { activeStates, api, base, executionLabel, fields, label, matchingIndex, runRepository, type Index, type Options, type Policy,
  type Run, type RunSummary, type Source } from './model'
import { RunPanel } from './panels'
import './style.css'

type Area = 'workflow' | 'repository' | 'policies'
type EvidenceSelection = { path: string; line?: number; end?: number }

function App() {
  const [area, setArea] = useState<Area>('workflow')
  const [index, setIndex] = useState<Index>()
  const [options, setOptions] = useState<Options>()
  const [policies, setPolicies] = useState<Policy[]>([])
  const [history, setHistory] = useState<RunSummary[]>([])
  const [run, setRun] = useState<Run>()
  const [selected, setSelected] = useState<string>()
  const [pollVersion, setPollVersion] = useState(0)
  const [source, setSource] = useState<Source & { repository: 'requests' | 'click' }>()
  const [selection, setSelection] = useState<EvidenceSelection>()
  const [filter, setFilter] = useState('')
  const [document, setDocument] = useState('AP')
  const [draft, setDraft] = useState('')
  const [template, setTemplate] = useState('')
  const [plan, setPlan] = useState(false)
  const [repository, setRepository] = useState<'requests' | 'click'>('requests')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let stopped = false
    Promise.all([api<Index>('/workspace?repository=' + repository), api<Options>('/options'), api<Policy[]>('/policies'), api<RunSummary[]>('')])
      .then(([workspace, config, docs, runs]) => {
        if (stopped) return
        setIndex(workspace); setOptions(config); setPolicies(docs); setHistory(runs)
        setSelection(workspace.files[0] ? { path: workspace.files[0].path } : undefined)
      })
      .catch((err: Error) => { if (!stopped) setError(err.message) })
    return () => { stopped = true }
  }, [repository])

  useEffect(() => {
    if (!selected) return
    let stopped = false
    let timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const current = await api<Run>('/' + selected)
        if (stopped) return
        setRun(current)
        const recorded = runRepository(current)
        if (recorded && recorded !== repository) switchRepository(recorded)
        setHistory(previous => [current, ...previous.filter(item => item.id !== current.id)])
        if (activeStates.has(current.state)) timer = setTimeout(poll, 900)
      } catch (err) {
        if (stopped) return
        setError((err as Error).message)
        timer = setTimeout(poll, 3000)
      }
    }
    void poll()
    return () => { stopped = true; clearTimeout(timer) }
  }, [selected, pollVersion, repository])

  useEffect(() => {
    if (!selection) return
    let stopped = false
    void api<Source>('/workspace/source?repository=' + repository + '&path=' + encodeURIComponent(selection.path))
      .then(value => { if (!stopped) setSource({ ...value, repository }) })
      .catch((err: Error) => { if (!stopped) setError(err.message) })
    return () => { stopped = true }
  }, [selection, repository])

  useEffect(() => {
    if (area === 'repository' && selection?.line && source?.path === selection.path)
      window.document.getElementById('source-' + selection.line)?.scrollIntoView({ block: 'center' })
  }, [area, selection, source])

  function selectRun(id: string) {
    if (id !== selected) {
      setRun(undefined); setSelected(id)
      const recorded = history.find(item => item.id === id)
      const target = recorded && runRepository(recorded)
      if (target) switchRepository(target)
    }
    setArea('workflow')
  }
  function newRequest() {
    setSelected(undefined); setRun(undefined); setArea('workflow'); setError('')
  }
  function switchRepository(next: 'requests' | 'click') {
    if (next === repository) return
    setSelection(undefined); setSource(undefined); setIndex(undefined); setFilter(''); setError('')
    setRepository(next); setTemplate('')
  }
  function chooseTemplate(id: string) {
    if (id) switchRepository('requests')
    setTemplate(id)
    setDraft(options?.templates.find(t => t.id === id)?.text ?? '')
  }
  async function submit(path: string, body: object) {
    setBusy(true); setError('')
    try {
      const current = await api<Run>(path, body)
      setRun(current); setSelected(current.id); setArea('workflow')
      setHistory(previous => [current, ...previous.filter(item => item.id !== current.id)])
      if (selected === current.id) setPollVersion(version => version + 1)
    } catch (err) {
      setError((err as Error).message)
    } finally { setBusy(false) }
  }
  function evidence(pointer: string) {
    const matched = /^(.*):L(\d+)-(\d+)$/.exec(pointer)
    if (matched) {
      setSelection({ path: matched[1], line: Number(matched[2]), end: Number(matched[3]) })
      setArea('repository')
    }
  }

  const chosenDocument = policies.find(item => item.id === document)
  const currentIndex = matchingIndex(index, repository, run?.snapshot)
  const currentSource = source?.repository === repository ? source : undefined
  const fresh = currentIndex?.consistent && !currentIndex.stale_files.length
  return <div className="shell">
    <header className="topbar">
      <button className="brand" onClick={newRequest} aria-label="Change Workspace home">
        <span className="mark"><Layers size={20} /></span><span>Change Workspace<small>Adaptive engineering</small></span>
      </button>
      <span className="top-context"><GitBranch size={15} /> {repository === 'click' ? 'Click' : 'Requests'} <span>/</span> local workspace</span>
      <span className="health"><Circle size={8} fill="currentColor" /> {currentIndex ? (fresh ? 'Index verified' : 'Index needs attention') : 'Checking index'}</span>
    </header>
    <div className="layout">
      <aside className="sidebar" aria-label="Workspace navigation">
        <p className="side-label">Workspace</p>
        <button className={area === 'workflow' ? 'nav active' : 'nav'} onClick={() => setArea('workflow')}><LayoutGrid size={16} /> Change requests</button>
        <button className={area === 'repository' ? 'nav active' : 'nav'} onClick={() => setArea('repository')}><GitBranch size={16} /> Repository</button>
        <button className={area === 'policies' ? 'nav active' : 'nav'} onClick={() => setArea('policies')}><BookOpen size={16} /> Policy corpus</button>
        <div className="side-rule" />
        <p className="side-label"><History size={14} /> Recent runs</p>
        {history.length === 0 && <p className="empty-side">Runs appear here after execution or replay.</p>}
        {history.slice(0, 12).map(item => <button key={item.id} className={'run-link ' + (selected === item.id ? 'chosen' : '')}
          onClick={() => selectRun(item.id)} title={item.title}>
          <span className={'dot ' + item.state} /><span><strong>{item.title.replace(/^CHANGE_REQUEST:\s*/i, '')}</strong>
            <small>{executionLabel(item)} · {label(item.state)}</small></span>
        </button>)}
        <div className="sidebar-footer"><ShieldCheck size={16} /><span>Reviewed execution<small>Registered repository profiles</small></span></div>
      </aside>
      <main>
        {error && <div className="alert" role="alert">{error}<button onClick={() => setError('')} aria-label="Dismiss error">×</button></div>}
        {area === 'workflow' && <>
          {!selected && <>
            <section className="heading">
              <div className="breadcrumb"><GitBranch size={14} /> {repository === 'click' ? 'Click' : 'Requests'} <ChevronRight size={13} /> Change requests</div>
              <h1>Change requests</h1>
              <p>Propose a repository change and follow the evidence, decisions, and verification that determine its outcome.</p>
            </section>
            <section className="panel request-panel">
              <div className="panel-title"><div className="icon-tile"><TerminalSquare size={19} /></div><div><h2>New change request</h2><p>Choose a verified profile or describe a change for assessment.</p></div></div>
              <form onSubmit={e => { e.preventDefault(); void submit('', { text: draft, template: template || null, plan, repository,
                submission_id: window.crypto.randomUUID() }) }}>
                <div className="resources">
                  <label>Repository<select value={repository} onChange={e => switchRepository(e.target.value as 'requests' | 'click')}>
                    {options?.repositories.map(id => <option key={id} value={id}>{id === 'click' ? 'Click 8.1.8' : 'Requests'}</option>)}
                  </select></label>
                  <label>Execution profile<select value={template} onChange={e => chooseTemplate(e.target.value)}>
                    <option value="">Custom request · evidence-grounded assessment</option>
                    {repository === 'requests' && options?.templates.map(t => <option key={t.id} value={t.id}>{t.title}</option>)}
                  </select></label>
                  <label className="checkbox"><input type="checkbox" checked={plan} onChange={e => setPlan(e.target.checked)} /> Request detailed planning</label>
                </div>
                <label htmlFor="request">Developer request</label>
                <textarea id="request" value={draft} maxLength={4000} rows={4} required readOnly={Boolean(template)}
                  placeholder="Describe the change, what should stay compatible, and how to verify it." onChange={e => setDraft(e.target.value)} />
                <div className="form-footer"><span><ShieldCheck size={15} /> Proposed patches are verified in a temporary workspace.</span>
                  <button className="primary" disabled={busy || !draft.trim()}><Play size={15} /> Run workflow</button></div>
              </form>
            </section>
            <section className="archive">
              <div className="section-title"><div><h2>Experiment library</h2><p>Open preserved evidence from earlier project runs.</p></div><span className="badge neutral"><History size={13} /> Archive replay</span></div>
              <div className="demo-grid">{options?.demos.map(item => <button key={item.id} className="demo" disabled={busy || !item.available}
                onClick={() => void submit('/demos/' + item.id, {})}>
                <div className="demo-icon">{item.id === 'D' || item.id === 'F' ? <ShieldCheck size={17} /> : <ListTree size={17} />}</div>
                <div><strong>{item.title}</strong><small>{item.available ? item.provenance :
                  item.modified.length ? 'Archive integrity failed' : 'Original archive unavailable'}</small></div><ArrowRight size={16} />
              </button>)}</div>
            </section>
          </>}
          {selected && !run && <p className="loading">Loading run evidence…</p>}
          {run && <RunPanel key={run.id} run={run} onNew={newRequest} onEvidence={evidence}
            onSubmit={submit} options={options} busy={busy} />}
        </>}
        {area === 'repository' && <>
          <section className="heading"><div className="breadcrumb"><GitBranch size={14} /> {repository === 'click' ? 'Click' : 'Requests'} <ChevronRight size={13} /> Repository</div>
            <h1>Repository</h1><p>Browse the indexed {repository === 'click' ? 'Click' : 'Requests'} snapshot and inspect the original source behind citations.</p></section>
          {currentIndex && <div className="summary-strip">
            <span><b>{currentIndex.files.length}</b> indexed files</span><span><b>{currentIndex.chunk_count}</b> chunks</span>
            <span><b>{fresh ? 'Verified' : 'Stale or inconsistent'}</b> index</span>
            <span title={currentIndex.snapshot_id}><b>{currentIndex.snapshot_id.slice(0, 12)}</b> snapshot</span>
            <span title={currentIndex.indexed_revision}><b>{currentIndex.indexed_revision.slice(0, 8)}</b> indexed revision</span>
          </div>}
          <div className="browse-grid">
            <section className="panel inventory"><h2>File inventory</h2>
              <input aria-label="Filter paths" placeholder="Filter by path" value={filter} onChange={e => setFilter(e.target.value)} />
              {currentIndex?.files.filter(file => file.path.includes(filter.toLowerCase())).map(file =>
                <button key={file.path} className={file.path === currentSource?.path ? 'item current' : 'item'}
                  onClick={() => setSelection({ path: file.path })}><FileCode2 size={15} /> <span>{file.path}</span><small>{file.symbol_count}</small></button>)}
            </section>
            <section className="panel source-view">
              <div className="code-title"><Code2 size={16} /> {currentSource?.path ?? 'Select a file'}</div>
              {currentSource && <>
                <label className="symbol-label">Jump to symbol<select value={currentSource.symbols.find(item => item.start_line === selection?.line)?.chunk_id ?? ''}
                  onChange={e => { const symbol = currentSource.symbols.find(item => item.chunk_id === e.target.value)
                    if (symbol) setSelection({ path: currentSource.path, line: symbol.start_line, end: symbol.end_line }) }}>
                  <option value="">Select a symbol</option>{currentSource.symbols.map(symbol => <option key={symbol.chunk_id} value={symbol.chunk_id}>{symbol.name} · L{symbol.start_line}</option>)}
                </select></label>
                <div className="source-lines">{currentSource.source.split(/\r?\n/).map((line, i) =>
                  <div key={i} id={'source-' + (i + 1)} className={selection?.line && i + 1 >= selection.line && i + 1 <= (selection.end ?? selection.line) ? 'highlight' : ''}><span>{i + 1}</span><code>{line || ' '}</code></div>)}</div>
              </>}
            </section>
          </div>
        </>}
        {area === 'policies' && <>
          <section className="heading"><div className="breadcrumb"><BookOpen size={14} /> Policy corpus</div>
            <h1>Policy corpus</h1><p>Project-authored documents used by the local demonstration. Each run records the excerpts it retrieved.</p></section>
          <div className="browse-grid"><section className="panel inventory"><h2>Documents</h2>{policies.map(p =>
            <button key={p.id} className={p.id === document ? 'item current' : 'item'} onClick={() => setDocument(p.id)}><BookOpen size={15} /><span>{p.path.split('/').at(-1)}</span></button>)}</section>
            <section className="panel"><div className="code-title"><ShieldCheck size={16} /> {chosenDocument?.path}</div>
              <div className="policy-content"><span className="badge neutral">{chosenDocument?.provenance}</span>
                <pre>{chosenDocument?.text}</pre></div></section></div>
        </>}
      </main>
      {area === 'workflow' && <aside className="context" aria-label="Workspace context">
        <section className="context-block"><p className="side-label">Repository</p><div className="context-title"><GitBranch size={18} /> {repository === 'click' ? 'Click' : 'Requests'}</div>
          <dl><dt>Indexed files</dt><dd>{currentIndex?.files.length ?? '—'}</dd><dt>Retrieval chunks</dt><dd>{currentIndex?.chunk_count ?? '—'}</dd>
            <dt>Snapshot</dt><dd className="mono">{(run?.snapshot ?? currentIndex?.snapshot_id)?.slice(0, 10) ?? '—'}</dd></dl>
          <button className="text-button" onClick={() => setArea('repository')}>Browse source <ArrowRight size={14} /></button></section>
        <section className="context-block"><p className="side-label">Execution policy</p><div className="context-title"><ShieldCheck size={18} /> Trusted profiles</div>
          <p>Open changes run only with a reviewed source snapshot, approved tests and the restricted Docker backend. Other changes require review.</p>
          <button className="text-button" onClick={() => setArea('policies')}>Read policies <ArrowRight size={14} /></button></section>
        {run && !activeStates.has(run.state) && <section className="context-block"><p className="side-label">Artifacts</p>
          {run.state === 'completed' && <a className="text-button" href={base + '/' + run.id + '/artifacts/patch'}><ArrowDownToLine size={15} /> Verified patch</a>}
          <a className="text-button" href={base + '/' + run.id + '/artifacts/report'}><ArrowDownToLine size={15} /> Workflow report</a>
          {Object.keys(fields(run.result?.archive)).length > 0 && <p>Original experiment files are kept separately.</p>}</section>}
      </aside>}
    </div>
  </div>
}

createRoot(window.document.getElementById('root')!).render(<StrictMode><App /></StrictMode>)
