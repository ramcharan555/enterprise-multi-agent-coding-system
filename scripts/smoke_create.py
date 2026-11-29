"""Handwritten controlled-file-creation protocol smoke."""
from pathlib import Path
from tempfile import TemporaryDirectory

from app.agents.coding_agent import TextEdit, _patch_snapshot
from app.agents.workspace import WorkspaceError, safe_new_file, git_patch

original = {'src/pkg/old.py': b'def old():\n    return 1\n'}
with TemporaryDirectory(prefix='p4-create-') as folder:
    edit = TextEdit(path='src/pkg/new.py', action='create', old='',
                    new='def new():\n    return 2\n')
    print(git_patch(original, {**original, 'src/pkg/new.py': edit.new.encode()}).decode())
    patch, after, checked = _patch_snapshot(Path(folder), original, [edit], False,
                                             create_files=['src/pkg/new.py'])
    assert after['src/pkg/new.py'] == edit.new.encode()
    assert 'new file mode 100644' in patch.decode()
    assert checked == ['src/pkg/new.py']
    print('create and Git replay passed')

with TemporaryDirectory(prefix='p4-create-invalid-') as folder:
    root = Path(folder)
    (root / 'src').mkdir()
    (root / 'src' / 'existing.py').write_text('x')
    for name in ('../escape.py', '/absolute.py', 'src/existing.py', 'src/missing/new.py',
                 'src/secret_token.py', 'C:/device.py'):
        try:
            safe_new_file(root, name)
        except WorkspaceError:
            pass
        else:
            raise AssertionError(f'unsafe create accepted: {name}')
    print('unsafe creates rejected')
