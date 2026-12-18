"""Owner-supplied in-memory registrations; never load policy from task input.

This is a cooperative policy boundary, not same-UID host isolation.
"""
from dataclasses import dataclass
from query import Denied, query


@dataclass(frozen=True)
class Registration:
    repo: str
    commit: str
    paths: tuple
    purposes: tuple
    public_approved: bool = False


class Registry:
    def __init__(self, owner_entries):
        self.entries = dict(owner_entries)

    def collect(self, name, paths, *, purpose, body_enabled=False, budget=8192):
        entry = self.entries.get(name)
        if (entry is None or purpose not in entry.purposes
                or (purpose == 'public' and not entry.public_approved)):
            raise Denied('source not admitted')
        if not body_enabled:
            raise Denied('body delivery disabled')
        return query(entry.repo, entry.commit, paths, entry.paths, budget=budget)

    def diagnose(self, name):
        entry = self.entries.get(name)
        if entry is None:
            raise Denied('source not admitted')
        return dict(commit=entry.commit, allowed_paths=list(entry.paths),
                    freshness='unknown', loaded_bytes=0)


def audit(result):
    """Separate metadata channel; never serialize result bodies to logs."""
    return {key: result[key] for key in ('commit', 'freshness', 'loaded_bytes')}
