"""Timeout-bounded execution of a trusted pytest profile in a copied snapshot."""

import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from pydantic import BaseModel, Field

from app.agents.workspace import materialize
from app.llm.cloudflare import redact_cloudflare_secrets


HARNESS = Path(__file__).with_name('trusted_pytest.py').resolve()
NODE_ID = re.compile(r'tests/[A-Za-z0-9_]+\.py::[A-Za-z0-9_]+(?:::[A-Za-z0-9_]+)?\Z')


class TestRun(BaseModel):
    __test__ = False
    status: str
    exit_code: int | None = None
    duration_ms: float = 0
    command: list[str] = Field(default_factory=list)
    collected: list[str] = Field(default_factory=list)
    outcomes: dict[str, dict] = Field(default_factory=dict)
    environment: dict[str, str] = Field(default_factory=dict)
    stdout: str = ''
    stderr: str = ''


class UnsupportedTestRunner:
    """Report absence of an approved backend without spawning a host process."""

    def run(self, files, selected, *, trusted_profile=None):
        return TestRun(status='unsupported_isolation',
                       stderr='An approved isolation backend or matching trusted test profile is required.')


class TrustedTestRunner:
    """Only fixed, in-process trusted profiles may invoke this host backend."""

    def __init__(self, timeout=30, max_tests=30, max_bytes=3_000_000):
        self.timeout = max(0.1, min(timeout, 120))
        self.max_tests = max(1, min(max_tests, 100))
        self.max_bytes = max(1, min(max_bytes, 10_000_000))

    def run(self, files, selected, *, trusted_profile):
        result = TestRun(status='blocked')
        if (trusted_profile is None or not trusted_profile.permits_execution(files)
                or not selected or len(selected) > self.max_tests
                or sum(map(len, files.values())) > self.max_bytes
                or any(not NODE_ID.fullmatch(node) or node not in trusted_profile.available_tests for node in selected)):
            result.stderr = 'Execution denied by the trusted test profile, selector or resource limits.'
            return result
        env = {name: os.environ[name] for name in ('SystemRoot', 'WINDIR') if name in os.environ}
        env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
        with TemporaryDirectory(prefix='enterprise-p5-') as directory:
            root = Path(directory) / 'source'
            materialize(root, files)
            (root / 'isolated-pytest.ini').write_text('[pytest]\n', encoding='utf-8')
            env.update(TEMP=str(root), TMP=str(root), TMPDIR=str(root))
            command = [sys.executable, '-I', '-B', str(HARNESS), *selected]
            result.command = [Path(sys.executable).name, '-I', '-B', HARNESS.name, *selected]
            started = perf_counter()
            with (Path(directory) / 'stdout').open('w+b') as out, (Path(directory) / 'stderr').open('w+b') as err:
                try:
                    process = subprocess.Popen(command, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                               stdout=out, stderr=err, start_new_session=os.name != 'nt',
                                               creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0)
                    try:
                        result.exit_code = process.wait(timeout=self.timeout)
                    except subprocess.TimeoutExpired:
                        result.status = 'timeout'
                        try:
                            _kill_tree(process)
                        except (OSError, subprocess.TimeoutExpired):
                            result.stderr = 'Timed-out test process termination could not be confirmed.'
                        result.exit_code = process.returncode
                    else:
                        result.status = 'completed' if result.exit_code in (0, 1) else 'environment_error'
                except OSError:
                    result.status = 'environment_error'
                result.duration_ms = round((perf_counter() - started) * 1000, 1)
                result.stdout = _tail(out)
                result.stderr = '\n'.join(filter(None, (result.stderr, _tail(err))))
            report = root / 'p5-results.json'
            if result.status == 'completed':
                try:
                    data = json.loads(report.read_text(encoding='utf-8'))
                    result.collected = data['collected']
                    result.outcomes = data['outcomes']
                    result.environment = data['environment']
                except (OSError, ValueError, KeyError):
                    result.status = 'environment_error'
        return result


def _tail(stream):
    size = stream.seek(0, os.SEEK_END)
    stream.seek(max(0, size - 12000))
    return redact_cloudflare_secrets(stream.read().decode('utf-8', errors='replace'))


def _kill_tree(process):
    try:
        if os.name == 'nt':
            executable = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'taskkill.exe'
            subprocess.run([str(executable), '/PID', str(process.pid), '/T', '/F'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False)
        else:
            os.killpg(process.pid, signal.SIGKILL)
    except (OSError, subprocess.TimeoutExpired):
        pass
    if process.poll() is None:
        process.kill()
    process.wait(timeout=5)
