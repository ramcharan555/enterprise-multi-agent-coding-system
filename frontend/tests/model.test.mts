import { test } from 'node:test'
import { deepStrictEqual, strictEqual } from 'node:assert/strict'
import { activeStates, counts, diffLines, executionLabel } from '../src/model.ts'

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
