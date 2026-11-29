"""Fail-closed Docker backend for reviewed Python test snapshots."""
import json
import os
import re
import subprocess
import uuid
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from app.agents.test_runner import TestRun
from app.agents.workspace import WorkspaceError, check_name, materialize
from app.llm.cloudflare import redact_cloudflare_secrets

IMAGE = 'sha256:3001e0913e0e1ad1d885fc167b9d02866395e1dc4234490d9947b7d93a91a20e'
BASE_IMAGE = 'sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34'
HARNESS = Path(__file__).with_name('docker_pytest.py')
SELECTOR = re.compile(r'tests/[A-Za-z0-9_]+\.py::[A-Za-z0-9_]+(?:::[A-Za-z0-9_]+)?\Z')
MARKER = 'P5_DOCKER_RESULT='

class DockerTestRunner:
    """No host fallback; the Docker daemon must be independently accessible."""

    def __init__(self, *, image=IMAGE, timeout=30, max_tests=30, max_bytes=3_000_000):
        if not re.fullmatch(r'sha256:[0-9a-f]{64}', image):
            raise ValueError('A local immutable image ID is required.')
        self.image = image
        self.timeout = max(1, min(timeout, 120))
        self.max_tests = max(1, min(max_tests, 100))
        self.max_bytes = max(1, min(max_bytes, 10_000_000))

    def available(self):
        try:
            result = subprocess.run(['docker', 'image', 'inspect', self.image],
                                    capture_output=True, text=True, timeout=10, check=False)
            if result.returncode:
                return False
            image = json.loads(result.stdout)[0]
            if image.get('Id') != self.image or image.get('Os') != 'linux' or image.get('Architecture') != 'amd64':
                return False
            daemon = subprocess.run(['docker', 'version', '--format', '{{.Server.Os}}'],
                                    capture_output=True, text=True, timeout=10, check=False)
            return daemon.returncode == 0 and daemon.stdout.strip() == 'linux'
        except (OSError, ValueError, IndexError, KeyError, subprocess.TimeoutExpired):
            return False

    def run(self, files, selected, *, trusted_profile):
        result = TestRun(status='blocked')
        if (trusted_profile is None or not trusted_profile.permits_execution(files)
                or not selected or len(selected) > self.max_tests
                or sum(map(len, files.values())) > self.max_bytes
                or any(not SELECTOR.fullmatch(node) or node not in trusted_profile.available_tests
                       for node in selected)):
            result.stderr = 'Snapshot, selector or resource limit was not approved.'
            return result
        if not self.available():
            return TestRun(status='unsupported_isolation', stderr='Pinned Linux image or Docker daemon is unavailable.')
        with TemporaryDirectory(prefix='enterprise-docker-p5-') as directory:
            root = Path(directory) / 'source'
            try:
                for name in files:
                    check_name(name)
                    if name in ('docker_pytest.py', 'isolated-pytest.ini'):
                        raise WorkspaceError('Harness path is reserved.')
                materialize(root, files)
                (root / 'docker_pytest.py').write_bytes(HARNESS.read_bytes())
                (root / 'isolated-pytest.ini').write_text('[pytest]\n', encoding='utf-8')
            except (OSError, WorkspaceError):
                return TestRun(status='blocked', stderr='The isolated snapshot could not be materialized.')
            name = 'enterprise-p5-' + uuid.uuid4().hex[:16]
            command = [
                'docker', 'run', '--rm', '--pull', 'never', '--name', name,
                '--network', 'none', '--memory', '512m', '--memory-swap', '512m',
                '--cpus', '1', '--pids-limit', '64', '--cap-drop', 'ALL',
                '--security-opt', 'no-new-privileges', '--user', '65534:65534',
                '--read-only', '--tmpfs', '/tmp:rw,nosuid,nodev,noexec,size=64m,mode=1777',
                '--mount', f'type=bind,source={root.resolve()},target=/workspace,readonly',
                '--workdir', '/workspace', '--env', 'HOME=/tmp',
                '--env', 'TMPDIR=/tmp', '--env', 'PYTHONPATH=/workspace/src:/workspace',
                '--env', 'PYTEST_DISABLE_PLUGIN_AUTOLOAD=1',
                '--env', 'PYTHONDONTWRITEBYTECODE=1',
                '--env', f'P5_IMAGE_DIGEST={self.image}',
                self.image, 'python', '-B', '/workspace/docker_pytest.py', *selected,
            ]
            result.command = ['docker', 'run', '[restricted flags]', self.image, 'python', 'docker_pytest.py', *selected]
            started = perf_counter()
            try:
                completed = subprocess.run(command, capture_output=True, text=True,
                                           timeout=self.timeout, check=False, errors='replace')
                result.exit_code = completed.returncode
                stdout, stderr = completed.stdout, completed.stderr
                result.status = 'completed' if completed.returncode in (0, 1) else 'environment_error'
            except subprocess.TimeoutExpired as exc:
                stdout = exc.stdout or b''
                stderr = exc.stderr or b''
                if isinstance(stdout, bytes):
                    stdout = stdout.decode('utf-8', errors='replace')
                if isinstance(stderr, bytes):
                    stderr = stderr.decode('utf-8', errors='replace')
                result.status = 'timeout'
            except OSError:
                stdout, stderr = '', 'Docker CLI could not start.'
                result.status = 'environment_error'
            finally:
                try:
                    cleanup = subprocess.run(['docker', 'rm', '-f', name], capture_output=True,
                                             text=True, timeout=10, check=False)
                    remaining = subprocess.run(['docker', 'container', 'inspect', name],
                                               capture_output=True, text=True, timeout=10, check=False)
                    if (remaining.returncode == 0 or
                            (remaining.returncode != 0 and 'No such' not in remaining.stderr)):
                        result.status = 'environment_error'
                        stderr = str(stderr) + '\nContainer cleanup could not be confirmed.'
                except (OSError, subprocess.TimeoutExpired):
                    result.status = 'environment_error'
                    stderr = str(stderr) + '\nContainer cleanup could not be confirmed.'
            result.duration_ms = round((perf_counter() - started) * 1000, 1)
            result.stdout = redact_cloudflare_secrets(stdout[-12000:])
            result.stderr = redact_cloudflare_secrets(str(stderr)[-12000:])
            if result.status == 'completed':
                rows = [line[len(MARKER):] for line in stdout.splitlines() if line.startswith(MARKER)]
                try:
                    data = json.loads(rows[-1])
                    result.collected = data['collected']
                    result.outcomes = data['outcomes']
                    result.environment = data['environment']
                except (IndexError, ValueError, KeyError, TypeError):
                    result.status = 'environment_error'
            return result
