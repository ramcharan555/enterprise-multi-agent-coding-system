import { test } from 'node:test'
import { deepStrictEqual, strictEqual } from 'node:assert/strict'
import { activeStates, counts, diffLines, executionLabel, matchingIndex, runRepository } from '../src/model.ts'

test('unified diff keeps independent line numbers for deleted and added source', () => {
  const rows = diffLines('--- a/file\r\n+++ b/file\r\n@@ -10,2 +50,2 @@\r\n-old\r\n+new\r\n context')
  deepStrictEqual(rows.map(row => row.kind), ['metadata', 'metadata', 'hunk', 'removal', 'addition', 'context'])
  deepStrictEqual([rows[3].before, rows[4].after, rows[5].before, rows[5].after], [10, 50, 11, 51])
})

test('skips and errors are separate from passing verification', () => {
  deepStrictEqual(counts({ outcomes: { a: { status: 'passed' }, b: { status: 'skipped' },
    c: { status: 'failed' }, d: { status: 'error' } } }), { passed: 1, failed: 1, skipped: 1, errors: 1 })
})

test('archive and live runs have distinct labels and terminal states stop active polling', () => {
  strictEqual(executionLabel({ mode: 'live' }), 'Live execution')
  strictEqual(executionLabel({ mode: 'replay' }), 'Archive replay')
  strictEqual(activeStates.has('repairing'), true)
  strictEqual(activeStates.has('awaiting_human'), false)
  strictEqual(activeStates.has('completed'), false)
})

test('historical run repository comes from persisted metadata', () => {
  strictEqual(runRepository({ repository: 'click' } as never), 'click')
  strictEqual(runRepository({ input: { repository: 'requests' } } as never), 'requests')
  strictEqual(runRepository({ input: { repository: 'click' }, repository: 'requests' } as never), 'click')
})

test('workspace inventory cannot display under a different repository', () => {
  const requests = { name: 'requests', snapshot_id: 'requests-snapshot', files: Array(37), chunk_count: 716 }
  strictEqual(matchingIndex(requests as never, 'requests'), requests)
  strictEqual(matchingIndex(requests as never, 'click'), undefined)
  strictEqual(matchingIndex(requests as never, 'requests', 'old-snapshot'), undefined)
})
