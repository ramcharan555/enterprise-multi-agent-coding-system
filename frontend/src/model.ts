export type Json = null | string | number | boolean | Json[] | { [key: string]: Json }
export type Fields = { [key: string]: Json }
export type Event = { revision: number; at: string; state: string; message: string }
export type RunSummary = {
  id: string; title: string; state: string; mode: 'live' | 'replay'
  repository?: 'requests' | 'click'
  snapshot: string; created_at: string; updated_at: string; revision: number; duration_ms: number | null
}
export type Run = RunSummary & {
  input: Fields; result: Fields | null; events: Event[]; metrics: Fields | null
  intervention: Fields; isolation: string
}
export type Repository = 'requests' | 'click'
export function runRepository(run: Run | RunSummary): Repository | undefined {
  const recorded = 'input' in run ? run.input.repository ?? run.repository : run.repository
  return recorded === 'requests' || recorded === 'click' ? recorded : undefined
}
export function matchingIndex(index: Index | undefined, repository: Repository, snapshot?: string): Index | undefined {
  return index?.name === repository && (!snapshot || index.snapshot_id === snapshot) ? index : undefined
}
export type Index = {
  name: string; snapshot_id: string; indexed_revision: string; chunk_count: number
  consistent: boolean; stale_files: string[]
  files: { path: string; symbol_count: number; line_count: number }[]
}
export type Source = {
  path: string; source: string
  symbols: { chunk_id: string; name: string; start_line: number; end_line: number }[]
}
export type Policy = { id: string; path: string; text: string; provenance: string }
export type Options = {
  repositories: ('requests' | 'click')[]
  demos: { id: string; title: string; provenance: string; available: boolean; missing: string[]; modified: string[] }[]
  templates: { id: string; title: string; text: string }[]
}

export const activeStates = new Set(['created', 'retrieving', 'assessing', 'planning', 'reviewing',
  'coding', 'validating_patch', 'testing', 'repairing'])

export const fields = (value: Json | undefined): Fields =>
  value && typeof value === 'object' && !Array.isArray(value) ? value : {}
export const list = (value: Json | undefined): Json[] => Array.isArray(value) ? value : []
export const label = (value: Json | undefined) => typeof value === 'string' ? value.replaceAll('_', ' ') :
  typeof value === 'boolean' ? (value ? 'Yes' : 'No') : typeof value === 'number' ? String(value) : '—'

export function executionLabel(run: Pick<RunSummary, 'mode'>) {
  return run.mode === 'replay' ? 'Archive replay' : 'Live execution'
}

export function counts(value: Json | undefined) {
  const observed = { passed: 0, failed: 0, skipped: 0, errors: 0 }
  for (const record of Object.values(fields(fields(value).outcomes))) {
    const state = fields(record).status
    if (state === 'passed' || state === 'failed' || state === 'skipped') observed[state]++
    else observed.errors++
  }
  return observed
}

export function diffLines(patch: string) {
  let before: number | undefined
  let after: number | undefined
  return patch.split(/\r?\n/).map((line, id) => {
    const header = /^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/.exec(line)
    if (header) {
      before = Number(header[1])
      after = Number(header[2])
      return { line, id, kind: 'hunk' }
    }
    if (line.startsWith('diff --git') || line.startsWith('--- ') || line.startsWith('+++ ') || line.startsWith('index ')) {
      before = after = undefined
      return { line, id, kind: 'metadata' }
    }
    if (before === undefined || after === undefined) return { line, id, kind: 'metadata' }
    if (line.startsWith('+')) return { line, id, after: after++, kind: 'addition' }
    if (line.startsWith('-')) return { line, id, before: before++, kind: 'removal' }
    if (line.startsWith(' ')) return { line, id, before: before++, after: after++, kind: 'context' }
    return { line, id, kind: 'metadata' }
  })
}

export const base = '/api/v1/workflows'
export async function api<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(base + path, body === undefined ? {} : {
    method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Workflow-Client': 'local' },
    body: JSON.stringify(body),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(typeof error?.detail === 'string' ? error.detail : 'Request failed (' + response.status + ').')
  }
  return response.json()
}
