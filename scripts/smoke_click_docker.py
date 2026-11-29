"""Benign Click baseline Docker smoke using the pinned source."""
import json
from pathlib import Path
from app.agents.docker_runner import DockerTestRunner
from app.agents.workspace import safe_file
from verification.docker_profile import DockerProfile

root = Path('repositories/click-8.1.8').resolve()
target = 'src/click/core.py'
source = safe_file(root, target).read_bytes()
profile = DockerProfile('click', root, [target])
base, _ = profile.prepare(root, {target: source}, {target: source})
result = DockerTestRunner(timeout=30).run(base, profile.required, trusted_profile=profile)
print(json.dumps({'status': result.status, 'exit_code': result.exit_code,
                  'collected': result.collected, 'outcomes': result.outcomes,
                  'environment': result.environment, 'stderr': result.stderr}, indent=2))
assert result.status == 'completed'
assert result.outcomes[profile.required[0]]['status'] == 'passed'
