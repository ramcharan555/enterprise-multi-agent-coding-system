"""Benign timeout and fail-closed Docker checks."""
import json
from app.agents.docker_runner import DockerTestRunner

class Profile:
    available_tests = {'tests/test_slow.py::test_slow': object()}
    def permits_execution(self, files):
        return set(files) == {'tests/test_slow.py'}

files = {'tests/test_slow.py': b'import time\ndef test_slow():\n    time.sleep(10)\n'}
selector = ['tests/test_slow.py::test_slow']
runner = DockerTestRunner(timeout=1)
unavailable = DockerTestRunner(timeout=1)
unavailable.available = lambda: False
blocked = unavailable.run(files, selector, trusted_profile=Profile())
assert blocked.status == 'unsupported_isolation'
tampered = runner.run({'tests/test_other.py': b'pass\n'}, selector, trusted_profile=Profile())
assert tampered.status == 'blocked'
timed = runner.run(files, selector, trusted_profile=Profile())
print(json.dumps({'unavailable': blocked.status, 'tampered': tampered.status,
                  'timeout': timed.status, 'stderr': timed.stderr}))
assert timed.status == 'timeout'
