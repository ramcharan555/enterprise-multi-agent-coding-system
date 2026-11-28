"""Human-authored acceptance and failure fixtures for the P5 Requests demo."""

import ast
import os
import time
from pathlib import Path

from requests._internal_utils import unicode_is_ascii
import requests.adapters


def test_cert_verify_docstring():
    assert requests.adapters.HTTPAdapter.cert_verify.__doc__.startswith('Verify an SSL certificate.')
    tree = ast.parse(Path('src/requests/adapters.py').read_bytes())
    method = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == 'cert_verify')
    assert ast.get_docstring(method).startswith('Verify an SSL certificate.')


def test_non_string_is_not_ascii():
    assert unicode_is_ascii(b'ascii') is False
    assert unicode_is_ascii(None) is False


def test_no_credentials_in_child_environment():
    assert not any(key.startswith('CLOUDFLARE_') for key in os.environ)
    assert not Path('.env').exists()


def test_known_baseline_failure():
    assert False, 'Deliberate pre-existing failure fixture'


def test_timeout_fixture():
    time.sleep(10)
