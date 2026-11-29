"""Benign container boundary probe: no project code or credentials."""
import json
import os
import socket
from pathlib import Path

def read(path):
    try:
        return Path(path).read_text().strip()
    except OSError as exc:
        return type(exc).__name__

try:
    Path('/etc/p5-write-probe').write_text('x')
    root_write = 'unexpectedly_allowed'
except OSError as exc:
    root_write = type(exc).__name__

sock = socket.socket()
sock.settimeout(1)
try:
    sock.connect(('1.1.1.1', 443))
    network = 'unexpectedly_connected'
except OSError as exc:
    network = type(exc).__name__
finally:
    sock.close()

status = read('/proc/self/status')
fields = dict(line.split(':', 1) for line in status.splitlines() if ':' in line)
print(json.dumps({
    'uid': os.getuid(), 'gid': os.getgid(),
    'cap_eff': fields.get('CapEff', '').strip(),
    'no_new_privs': fields.get('NoNewPrivs', '').strip(),
    'root_write': root_write, 'external_network': network,
    'memory_max': read('/sys/fs/cgroup/memory.max'),
    'memory_swap_max': read('/sys/fs/cgroup/memory.swap.max'),
    'cpu_max': read('/sys/fs/cgroup/cpu.max'),
    'pids_max': read('/sys/fs/cgroup/pids.max'),
    'docker_socket_present': Path('/var/run/docker.sock').exists(),
    'provider_keys_present': any('CLOUDFLARE' in key or 'OPENAI_API_KEY' in key for key in os.environ),
}, sort_keys=True))
