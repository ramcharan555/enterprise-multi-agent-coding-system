"""Static child harness copied into a read-only container snapshot."""
import json
import os
import sys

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
    sys.path[:0] = ['/workspace/src', '/workspace']
    results = Results()
    args = ['-c', '/workspace/isolated-pytest.ini', '-p', 'no:cacheprovider',
            '-p', 'no:logging', '-p', 'no:faulthandler', '--import-mode=importlib',
            '-q', *sys.argv[1:]]
    code = pytest.main(args, plugins=[results])
    print('P5_DOCKER_RESULT=' + json.dumps({
        'collected': results.collected, 'outcomes': results.outcomes,
        'environment': {'python': sys.version.split()[0], 'pytest': pytest.__version__,
                        'backend': 'docker', 'image': os.environ['P5_IMAGE_DIGEST']}
    }, separators=(',', ':')), flush=True)
    return int(code)

if __name__ == '__main__':
    raise SystemExit(main())
