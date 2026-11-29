"""Scoped text snapshots and reproducible Git patches without a nested checkout."""

import difflib
import hashlib
import os
import re
import stat
import subprocess
from pathlib import Path


class WorkspaceError(ValueError):
    pass


def digest(content):
    return hashlib.sha256(content).hexdigest()


def check_name(name):
    parts = name.split('/')
    for part in parts:
        lower = part.casefold()
        stem = lower.split('.', 1)[0]
        if (not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.-]*', part) or part.endswith('.')
                or re.fullmatch(r'con|prn|aux|nul|com[0-9]|lpt[0-9]', stem)
                or any(word in lower for word in ('credential', 'secret', 'password'))
                or lower in ('env', 'venv', 'site-packages')
                or lower.endswith(('.env', '.key', '.pem', '.pfx', '.p12'))):
            raise WorkspaceError('Path is noncanonical, Windows-ambiguous or protected.')


def _plain(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise WorkspaceError('Symlinks and reparse points are outside the permitted workspace boundary.')
    return info


def safe_file(root, name):
    check_name(name)
    cursor = root
    _plain(cursor)
    for part in name.split('/'):
        cursor = cursor / part
        _plain(cursor)
    if not stat.S_ISREG(cursor.lstat().st_mode) or not cursor.resolve(strict=True).is_relative_to(root.resolve()):
        raise WorkspaceError('Scope must refer to an existing regular file within the root.')
    return cursor


def safe_new_file(root, name):
    """Resolve an explicitly authorized new file without following a reparse point."""
    check_name(name)
    cursor = root
    _plain(cursor)
    for part in name.split('/')[:-1]:
        cursor = cursor / part
        if not cursor.exists():
            raise WorkspaceError('New files require an existing, verified parent directory.')
        info = _plain(cursor)
        if not stat.S_ISDIR(info.st_mode):
            raise WorkspaceError('New file parent is not a directory.')
    target = cursor / name.split('/')[-1]
    # A case-only spelling must not turn a create into a modify on Windows,
    # or become a different operation when the patch is replayed on Linux.
    if any(entry.name.casefold() == target.name.casefold() for entry in os.scandir(cursor)):
        raise WorkspaceError('Create operation cannot overwrite an existing path.')
    if not target.parent.resolve(strict=True).is_relative_to(root.resolve(strict=True)):
        raise WorkspaceError('Create operation escapes the scoped root.')
    return target


def capture(root, expected):
    if not expected or len({p.casefold() for p in expected}) != len(expected):
        raise WorkspaceError('Scope is empty or contains case-equivalent paths.')
    captured = {}
    for name, fingerprint in expected.items():
        try:
            file = safe_file(root, name)
            if file.stat().st_size > 512_000:
                raise WorkspaceError('Scoped source exceeds the text snapshot size limit.')
            data = file.read_bytes()
            if digest(data) != fingerprint:
                raise WorkspaceError('Source fingerprint is stale. Retrieve and reassess the current source.')
            text = data.decode('utf-8')
            if '\x00' in text or text.startswith('\ufeff'):
                raise WorkspaceError('Scoped source must be plain UTF-8 text without a byte order mark.')
        except (OSError, UnicodeError):
            raise WorkspaceError('Scoped source is unavailable or is not UTF-8 text.') from None
        captured[name] = data
    return captured


def materialize(root, files):
    root.mkdir()
    for name, data in files.items():
        check_name(name)
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def inspect(root, expected):
    allowed_directories = {parent.as_posix() for name in expected for parent in Path(name).parents if parent != Path('.')}
    observed = {}
    _plain(root)
    for directory, directories, files in os.walk(root, followlinks=False):
        current = Path(directory)
        for name in directories:
            child = current / name
            _plain(child)
            if child.relative_to(root).as_posix() not in allowed_directories:
                raise WorkspaceError('Unexpected workspace directory.')
        for name in files:
            relative = (current / name).relative_to(root).as_posix()
            if relative not in expected:
                raise WorkspaceError('Unexpected workspace file.')
            observed[relative] = safe_file(root, relative).read_bytes()
    if observed.keys() != expected.keys():
        raise WorkspaceError('A scoped workspace file was removed or renamed.')
    return observed


def git_patch(before, after):
    pieces = []
    for name in sorted(set(before) | set(after)):
        if before.get(name) == after.get(name):
            continue
        old, new = f'a/{name}'.encode(), f'b/{name}'.encode()
        pieces.append(b'diff --git ' + old + b' ' + new + b'\n')
        if name not in before:
            pieces.append(b'new file mode 100644\n')
        for line in difflib.diff_bytes(
                difflib.unified_diff,
                before.get(name, b'').splitlines(keepends=True),
                after.get(name, b'').splitlines(keepends=True),
                fromfile=old if name in before else b'/dev/null',
                tofile=new):
            pieces.append(line if line.endswith(b'\n') else line + b'\n\\ No newline at end of file\n')
    return b''.join(pieces)


def replay(directory, patch):
    # Git runs only its built-in patch parser. The process does not inherit credentials or Git overrides.
    env = {name: os.environ[name] for name in ('PATH', 'SystemRoot', 'WINDIR', 'TEMP', 'TMP', 'HOME', 'USERPROFILE')
           if name in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull, GIT_CEILING_DIRECTORIES=str(directory.parent))
    for flags in (['--check'], []):
        try:
            result = subprocess.run(['git', 'apply', '--no-index', '--whitespace=nowarn', *flags, '-'], cwd=directory,
                                    env=env, input=patch, capture_output=True, timeout=15, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise WorkspaceError('Git patch verification could not run.') from None
        if result.returncode:
            raise WorkspaceError('Git could not replay the patch against the original snapshot.')
