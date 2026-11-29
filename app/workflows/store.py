"""Transactional state, events and artifact bindings for one local API process."""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from uuid import uuid4

from app.agents.workspace import WorkspaceError
from app.workflows.workspace import canonical_hash


ACTIVE = frozenset(('created', 'retrieving', 'assessing', 'planning', 'reviewing', 'coding',
                    'validating_patch', 'testing', 'repairing'))
TERMINAL = frozenset(('awaiting_human', 'completed', 'incomplete', 'failed', 'interrupted', 'cancelled'))
NEXT = {
    'created': {'retrieving', 'cancelled', 'failed', 'interrupted'},
    'retrieving': {'assessing'},
    'assessing': {'planning', 'coding', 'awaiting_human'},
    'planning': {'reviewing', 'coding', 'awaiting_human'},
    'reviewing': {'planning'},
    'coding': {'validating_patch', 'retrieving'},
    'validating_patch': {'coding', 'testing', 'awaiting_human'},
    'testing': {'repairing', 'completed', 'awaiting_human'},
    'repairing': {'testing'},
    'awaiting_human': {'created', 'cancelled'},
}


class Conflict(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


class RunStore:
    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        with self.transaction() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY, state TEXT NOT NULL, mode TEXT NOT NULL,
                    title TEXT NOT NULL, body TEXT NOT NULL, snapshot TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL, revision INTEGER NOT NULL,
                    result TEXT, result_hash TEXT, duration_ms REAL
                );
                CREATE TABLE IF NOT EXISTS events (
                    run_id TEXT NOT NULL, revision INTEGER NOT NULL, at TEXT NOT NULL,
                    state TEXT NOT NULL, message TEXT NOT NULL, PRIMARY KEY (run_id, revision)
                );
                CREATE TABLE IF NOT EXISTS intake_keys (
                    key TEXT PRIMARY KEY, run_id TEXT NOT NULL, request_hash TEXT NOT NULL
                );
            ''')
        with self.transaction() as db:
            for row in db.execute('SELECT * FROM runs WHERE state IN (' + ','.join('?' for _ in ACTIVE)
                                  + ')', tuple(ACTIVE)).fetchall():
                self.advance(db, row, 'interrupted', 'Previous API process stopped before a terminal result.')

    @contextmanager
    def transaction(self, write=True):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            if write:
                db.execute('BEGIN IMMEDIATE')
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def row(db, run_id):
        row = db.execute('SELECT * FROM runs WHERE id=?', (run_id,)).fetchone()
        if row is None:
            raise KeyError(run_id)
        return row

    @staticmethod
    def encode(row, detail=True):
        record = dict(row)
        result = json.loads(record.pop('result') or 'null')
        expected = record.pop('result_hash')
        if result is not None and canonical_hash(result) != expected:
            raise WorkspaceError('Persisted workflow result failed its integrity check.')
        body = json.loads(record.pop('body'))
        if detail:
            record.update(input=body, result=result)
        return record

    def create(self, mode, title, body, snapshot, submission_id=None):
        run_id, stamp = str(uuid4()), now()
        with self.transaction() as db:
            if submission_id:
                request_hash = canonical_hash(body)
                previous = db.execute('SELECT * FROM intake_keys WHERE key=?', (submission_id,)).fetchone()
                if previous:
                    if request_hash != previous['request_hash']:
                        raise Conflict('This submission identifier is bound to a different request.')
                    return self.encode(self.row(db, previous['run_id']))
            if mode == 'live' and db.execute('SELECT count(*) FROM runs WHERE state IN ('
                                             + ','.join('?' for _ in ACTIVE) + ')', tuple(ACTIVE)).fetchone()[0] >= 3:
                raise Conflict('Three runs are already active or queued.')
            db.execute('INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                       (run_id, 'created', mode, title, json.dumps(body), snapshot, stamp, stamp, 0, None, None, None))
            db.execute('INSERT INTO events VALUES (?,?,?,?,?)', (run_id, 0, stamp, 'created',
                       'Live request queued.' if mode == 'live' else 'Archive playback requested.'))
            if submission_id:
                db.execute('INSERT INTO intake_keys VALUES (?,?,?)', (submission_id, run_id, request_hash))
            return self.encode(self.row(db, run_id))

    def list(self):
        with self.transaction(write=False) as db:
            rows = db.execute('SELECT id,state,mode,title,body,snapshot,created_at,updated_at,revision,duration_ms '
                              'FROM runs ORDER BY created_at DESC LIMIT 60')
            return [{**{key: value for key, value in dict(row).items() if key != 'body'},
                     'repository': json.loads(row['body']).get('repository', 'requests')} for row in rows]

    def get(self, run_id):
        with self.transaction(write=False) as db:
            db.execute('BEGIN')
            record = self.encode(self.row(db, run_id))
            record['events'] = [dict(e) for e in db.execute(
                'SELECT revision,at,state,message FROM events WHERE run_id=? ORDER BY revision', (run_id,))]
            return record

    @staticmethod
    def advance(db, row, state, message, *, result=None, elapsed=None, body=None):
        source = row['state']
        same_active = state == source and source in ACTIVE
        archived = source == 'created' and row['mode'] == 'replay' and state in TERMINAL
        worker_end = source in ACTIVE and state in {'failed', 'interrupted', 'incomplete', 'awaiting_human'}
        if not (same_active or archived or worker_end or state in NEXT.get(source, ())):
            raise Conflict(f'Cannot transition from {source} to {state}.')
        revision, stamp = row['revision'] + 1, now()
        result_value, result_hash = row['result'], row['result_hash']
        if result is not None:
            result_value, result_hash = json.dumps(result), canonical_hash(result)
        db.execute('UPDATE runs SET state=?,updated_at=?,revision=?,result=?,result_hash=?,duration_ms=?,body=? WHERE id=?',
                   (state, stamp, revision, result_value, result_hash, elapsed if elapsed is not None else row['duration_ms'],
                    json.dumps(body) if body is not None else row['body'], row['id']))
        db.execute('INSERT INTO events VALUES (?,?,?,?,?)', (row['id'], revision, stamp, state, message))

    def progress(self, run_id, state, message, **data):
        with self.transaction() as db:
            self.advance(db, self.row(db, run_id), state, message, **data)

    def claim(self, run_id):
        with self.transaction() as db:
            row = self.row(db, run_id)
            if row['state'] != 'created' or row['mode'] != 'live':
                return None
            self.advance(db, row, 'retrieving', 'Live worker claimed the queued request.')
            return self.encode(row)
