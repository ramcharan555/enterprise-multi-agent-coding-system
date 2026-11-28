"""Build and verify a source-bound index without changing the legacy artifacts."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import networkx as nx

from app.agents.workspace import WorkspaceError, digest, safe_file
from app.embedding.encoder import CodeEmbedder, MODEL_NAME, MODEL_REVISION
from app.graph.qualified import build_qualified_graph
from app.parser.python_parser import PythonParser


ARTIFACTS = ('chunks.json', 'graph.json', 'embeddings.json')
EXCLUDED = {'.git', '.venv', 'venv', '__pycache__', 'heldout', 'evaluator', 'reference_solutions'}


def source_files(root, excluded_paths=()):
    sources = {}
    for path in sorted(root.rglob('*.py')):
        relative = path.relative_to(root)
        if (any(part in EXCLUDED or part.startswith('.') for part in relative.parts)
                or any(relative.is_relative_to(prefix) for prefix in excluded_paths)):
            continue
        full = safe_file(root, relative.as_posix())
        if full.stat().st_size > 512_000:
            raise WorkspaceError('Indexed Python file exceeds the source size limit.')
        sources[relative.as_posix()] = full.read_bytes()
    return sources


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True).encode())


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=True, allow_nan=False), encoding='utf-8')


def build(repository, output, *, source_prefix='src', embedder=None, excluded_paths=()):
    repository, output = Path(repository).resolve(), Path(output).resolve()
    if output.exists() or output.is_relative_to(repository):
        raise WorkspaceError('Choose a new index directory outside the repository snapshot.')
    excluded_paths = sorted(set(excluded_paths))
    sources = source_files(repository, excluded_paths)
    hashes = {path: digest(raw) for path, raw in sources.items()}
    parser = PythonParser()
    chunks = []
    for path, raw in sources.items():
        text = raw.decode('utf-8').replace('\r\n', '\n')
        if text.strip():
            chunks.append({'chunk_id': path + ':1:<module>', 'chunk_type': 'module', 'name': Path(path).stem,
                           'file_path': path, 'start_line': 1, 'end_line': len(text.splitlines()), 'source': text})
        chunks.extend(chunk.to_dict() for chunk in parser.parse_file(safe_file(repository, path), path))
    if not chunks:
        raise WorkspaceError('No Python chunks were indexed.')
    graph = build_qualified_graph(chunks, sources, source_prefix)
    model = embedder or CodeEmbedder()
    vectors = model.encode([chunk['source'] for chunk in chunks])
    if len(vectors) != len(chunks) or any(len(v) != model.dimension() for v in vectors):
        raise WorkspaceError('Embedding shape does not match the chunk inventory.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='index-', dir=output.parent) as tmp:
        stage = Path(tmp) / 'ready'
        stage.mkdir()
        write(stage / 'chunks.json', chunks)
        write(stage / 'graph.json', nx.node_link_data(graph, edges='edges'))
        write(stage / 'embeddings.json', {'model': MODEL_NAME, 'revision': MODEL_REVISION, 'count': len(chunks),
              'dimension': model.dimension(), 'chunk_ids': [c['chunk_id'] for c in chunks], 'embeddings': vectors})
        write(stage / 'manifest.json', {'schema_version': 2, 'source_prefix': source_prefix, 'source_sha256': hashes,
              'excluded_paths': excluded_paths,
              'snapshot_id': fingerprint(hashes), 'model': MODEL_NAME, 'model_revision': MODEL_REVISION,
              'embedding_origin': 'codet5' if embedder is None else 'injected',
              'artifact_sha256': {name: digest((stage / name).read_bytes()) for name in ARTIFACTS}})
        if source_files(repository, excluded_paths) != sources:
            raise WorkspaceError('Source changed during indexing.')
        stage.rename(output)
    return output


def verify(repository, index, *, allow_fixture=False):
    repository, index = Path(repository).resolve(), Path(index).resolve()
    manifest = json.loads(safe_file(index, 'manifest.json').read_bytes())
    if (manifest['schema_version'] != 2 or manifest['model'] != MODEL_NAME or manifest['model_revision'] != MODEL_REVISION
            or not (allow_fixture or manifest.get('embedding_origin') == 'codet5')):
        raise WorkspaceError('Unsupported index schema or embedding provenance.')
    observed = {name: digest(raw) for name, raw in source_files(repository, manifest.get('excluded_paths', ())).items()}
    if observed != manifest['source_sha256'] or fingerprint(observed) != manifest['snapshot_id']:
        raise WorkspaceError('Repository snapshot differs from its versioned index.')
    if {name: digest(safe_file(index, name).read_bytes()) for name in ARTIFACTS} != manifest['artifact_sha256']:
        raise WorkspaceError('Versioned index artifact integrity check failed.')
    return manifest


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('repository')
    cli.add_argument('output')
    cli.add_argument('--source-prefix', default='src')
    cli.add_argument('--exclude', action='append', default=[])
    args = cli.parse_args()
    print(build(args.repository, args.output, source_prefix=args.source_prefix, excluded_paths=args.exclude))
