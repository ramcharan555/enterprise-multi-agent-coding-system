"""Child-side trusted harness. Source admission is enforced by the parent profile."""

import json
import os
import sys
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pytest


class Results:
    def __init__(self):
        self.collected = []
        self.outcomes = {}

    def pytest_collection_finish(self, session):
        self.collected = [item.nodeid for item in session.items]

    def pytest_collectreport(self, report):
        if report.failed:
            self.outcomes[report.nodeid] = {'status': 'error', 'detail': str(report.longrepr)[-3500:]}

    def pytest_runtest_logreport(self, report):
        if report.when == 'call' or report.failed or report.skipped:
            status = 'error' if report.when != 'call' and report.failed else report.outcome
            self.outcomes[report.nodeid] = {'status': status, 'detail': str(report.longrepr or '')[-3500:]}


def main():
    root = Path.cwd().resolve()
    readable = (root, Path(sys.prefix).resolve(), Path(sys.base_prefix).resolve())
    dependencies = {'python': sys.version.split()[0], 'pytest': pytest.__version__, 'backend': 'trusted-host'}
    for package in ('urllib3', 'certifi', 'idna', 'charset-normalizer'):
        try:
            dependencies[package] = version(package)
        except PackageNotFoundError:
            dependencies[package] = 'missing'

    def guard(event, args):
        if event.startswith('socket.') or event in ('subprocess.Popen', 'os.system', 'os.exec', 'os.spawn'):
            raise PermissionError('Network and child process calls are disabled in trusted checks.')
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            write = args[2] & (os.O_CREAT | os.O_TRUNC | os.O_APPEND | os.O_WRONLY | os.O_RDWR)
            if (any(part.lower().startswith('.env') for part in path.parts)
                    or not any(path.is_relative_to(directory) for directory in readable)
                    or (write and not path.is_relative_to(root))):
                raise PermissionError('File access is outside the trusted pytest profile.')

    sys.path[:0] = [str(root / 'src'), str(root)]
    sys.addaudithook(guard)
    results = Results()
    code = pytest.main(['-c', 'isolated-pytest.ini', '--noconftest', '-p', 'no:cacheprovider',
                        '-p', 'no:logging', '-p', 'no:faulthandler', '-s',
                        '--import-mode=importlib', '-q', *sys.argv[1:]], plugins=[results])
    (root / 'p5-results.json').write_text(json.dumps({'collected': results.collected, 'outcomes': results.outcomes,
                                                      'environment': dependencies}), encoding='utf-8')
    return int(code)


if __name__ == '__main__':
    raise SystemExit(main())
