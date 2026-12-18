"""Metadata-only verifier for an isolated trusted owner with authenticated gh."""
import json
import re
import subprocess
from query import Denied


def verify(repository_id, full_name, runner=subprocess.run):
    if type(repository_id) is not int or repository_id <= 0 or not re.fullmatch(
            r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', full_name):
        raise Denied('invalid repository binding')
    try:
        result = runner(['gh', 'api', '--hostname', 'github.com', 'repos/' + full_name],
                        capture_output=True, timeout=15)
        if result.returncode or len(result.stdout) > 1048576:
            raise ValueError()
        data = json.loads(result.stdout)
        if (type(data['id']) is not int or data['id'] != repository_id
                or data['full_name'] != full_name or data['private'] is not True
                or data['permissions']['pull'] is not True):
            raise ValueError()
        return dict(id=repository_id, full_name=full_name, private=True, authorized=True)
    except Exception:
        raise Denied('GitHub verification denied') from None
