"""Read-only Requests and project-authored policy workspace."""

import json
from collections import defaultdict

from app.agents.workspace import WorkspaceError, digest, safe_file
from app.llm.config import PROJECT_ROOT


ROOT = PROJECT_ROOT
VENDOR = ROOT / 'repositories/requests'
REPOSITORIES = {
    'requests': {'root': VENDOR, 'index': ROOT / 'data/requests-v2', 'revision': 'vendored-requests'},
    'click': {'root': ROOT / '.workspace/verified-click-lf',
              'index': ROOT / 'data/click-v2',
              'revision': '934813e4d421071a1b3db3973c02fe2721359a6e'},
}


def repository_config(repository):
    try:
        return REPOSITORIES[repository]
    except KeyError:
        raise WorkspaceError('The repository identifier is not registered.') from None
POLICIES = {
    'AP': 'demo-corpus/adaptive/change-policy.md',
    'TP': 'demo-corpus/testing/verification-policy.md',
    'RS': 'demo-corpus/redirect/redirect-security-policy.md',
}
INDEX_FILES = ('repository', 'chunks', 'embeddings', 'graph')


def canonical_hash(value):
    return digest(json.dumps(value, sort_keys=True, ensure_ascii=True).encode())


def read_source(root, path, limit=512_000):
    file = safe_file(root, path)
    if file.stat().st_size > limit:
        raise WorkspaceError('The approved file exceeds the preview limit.')
    return file.read_bytes()


def policy_documents():
    return [{'id': key, 'path': path, 'provenance': 'Project-authored demonstration policy',
             'text': read_source(ROOT, path, 64_000).decode('utf-8')} for key, path in POLICIES.items()]


class Workspace:
    def __init__(self, repository='requests'):
        self.repository = repository
        config = repository_config(repository)
        self.root = config['root']
        if repository == 'click':
            self._init_versioned(config)
            return
        data = {name: read_source(ROOT, f'data/{name}.json', 16_000_000) for name in INDEX_FILES}
        self.inventory = json.loads(data['repository'])
        self.chunks = json.loads(data['chunks'])
        vectors, graph = (json.loads(data[name]) for name in ('embeddings', 'graph'))
        ids = {c['chunk_id'] for c in self.chunks}
        self.consistent = (len(ids) == len(self.chunks) == vectors['count'] == len(vectors['chunk_ids'])
                           == len(vectors['embeddings']) and ids == set(vectors['chunk_ids'])
                           and ids <= {node['id'] for node in graph['nodes']}
                           and all(len(vector) == vectors['dimension'] for vector in vectors['embeddings']))
        self.index_hashes = {name: digest(raw) for name, raw in data.items()}
        self.symbols = defaultdict(list)
        for chunk in self.chunks:
            self.symbols[chunk['file_path'].replace('\\', '/')].append(chunk)
        self.paths = [item['path'].replace('\\', '/') for item in self.inventory['files']]

    def _init_versioned(self, config):
        from app.repository.versioned_index import verify

        manifest = verify(self.root, config['index'])
        self.chunks = json.loads(read_source(config['index'], 'chunks.json', 16_000_000))
        vectors = json.loads(read_source(config['index'], 'embeddings.json', 40_000_000))
        graph = json.loads(read_source(config['index'], 'graph.json', 16_000_000))
        self.paths = list(manifest['source_sha256'])
        self.symbols = defaultdict(list)
        for chunk in self.chunks:
            self.symbols[chunk['file_path']].append(chunk)
        ids = {chunk['chunk_id'] for chunk in self.chunks}
        self.consistent = (len(ids) == len(self.chunks) == len(vectors['chunk_ids'])
                           and ids == set(vectors['chunk_ids'])
                           and ids <= {node['id'] for node in graph['nodes']})
        self.inventory = {
            'name': self.repository, 'git': {'commit': config['revision']},
            'files': [{'path': path, 'line_count': len(read_source(self.root, path).splitlines())}
                      for path in self.paths],
        }
        self.index_hashes = {'manifest': digest(read_source(config['index'], 'manifest.json')),
                             **manifest['artifact_sha256']}

    def snapshot(self):
        hashes, stale = {}, []
        for path in self.paths:
            try:
                raw = read_source(self.root, path)
                hashes[path] = digest(raw)
                lines = raw.decode('utf-8').splitlines()
                if any('\n'.join(lines[c['start_line'] - 1:c['end_line']]).strip()
                       != '\n'.join(c['source'].splitlines()).strip() for c in self.symbols[path]):
                    stale.append(path)
            except (OSError, ValueError):
                stale.append(path)
        stale.extend(sorted(self.symbols.keys() - set(self.paths)))
        policies = {d['id']: digest(d['text'].encode()) for d in policy_documents()}
        binding = {'index_sha256': self.index_hashes, 'source_sha256': hashes, 'policy_sha256': policies}
        if self.repository != 'requests':
            binding['repository'] = self.repository
        return {'snapshot_id': canonical_hash(binding), 'consistent': self.consistent, 'stale_files': stale,
                'index': self.index_hashes, 'source': hashes, 'policies': policies}

    def describe(self):
        return {'name': self.inventory['name'], 'indexed_revision': self.inventory['git'].get('commit'),
                'files': [{**item, 'path': path, 'symbol_count': len(self.symbols[path])}
                          for item, path in zip(self.inventory['files'], self.paths)],
                'chunk_count': len(self.chunks), **self.snapshot()}

    def preview(self, path):
        if path not in self.paths:
            raise WorkspaceError('File is outside the indexed repository inventory.')
        return {'path': path, 'source': read_source(self.root, path).decode('utf-8'),
                'symbols': [{key: c[key] for key in ('chunk_id', 'name', 'start_line', 'end_line', 'chunk_type')}
                            for c in self.symbols[path]]}
