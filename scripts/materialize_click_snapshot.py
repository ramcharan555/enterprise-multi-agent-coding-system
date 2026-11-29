"""Build a verified LF Click view without changing the original checkout."""

import json
from pathlib import Path

from app.agents.workspace import WorkspaceError, digest, inspect, materialize, safe_file
from app.repository.versioned_index import verify
from app.workflows.workspace import ROOT


def prepare():
    original = ROOT / 'repositories/click-8.1.8'
    index = ROOT / 'data/click-v2'
    destination = ROOT / '.workspace/verified-click-lf'
    manifest = json.loads((index / 'manifest.json').read_text(encoding='utf-8'))
    files = {}
    for name, expected in manifest['source_sha256'].items():
        raw = safe_file(original, name).read_bytes()
        normalized = raw.replace(b'\r\n', b'\n')
        if b'\r' in normalized or digest(normalized) != expected:
            raise WorkspaceError(f'Click source does not match its pinned versioned index: {name}')
        files[name] = normalized
    if not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        materialize(destination, files)
    if inspect(destination, files) != files:
        raise WorkspaceError('The verified Click view differs from its pinned source.')
    verify(destination, index)
    return destination


if __name__ == '__main__':
    print(prepare())
