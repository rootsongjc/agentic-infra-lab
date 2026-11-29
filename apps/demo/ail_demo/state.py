"""In-memory state: jobs, the vote, the screen's view, and the WebSocket hub.

No database (docs/demo.md, section 6): a restart loses the queue. Images are files in
the data directory.
"""
from __future__ import annotations

import asyncio
import json
import secrets
import time
from dataclasses import dataclass, field

from .config import Settings

STAGES = ("sandbox", "agent", "collect")


@dataclass
class Job:
    id: str
    session: str
    instruction: str
    theme: str | None
    photo: bytes = field(repr=False)
    status: str = "queued"            # queued, running, done, failed
    stage: str | None = None
    error: str | None = None
    created: float = field(default_factory=time.time)
    timings: dict[str, int] = field(default_factory=dict)   # stage -> milliseconds
    steps: list[dict] = field(default_factory=list)          # what the agent did, in order
    started_ns: int = 0
    spans: list[dict] = field(default_factory=list, repr=False)   # the application's own spans of this job
    trace_id: str = field(default_factory=lambda: secrets.token_hex(16))
    span_id: str = field(default_factory=lambda: secrets.token_hex(8))
    sandbox_id: str | None = None
    normalized: bool = False
    edited: bool = False
    finished_by: str | None = None    # "agent", or "application" when the agent skipped the last step
    prompt: str | None = None         # the editing prompt the agent wrote
    backend: str | None = None
    backend_real: bool = False
    mode: str = "stub"                # edit, reimagine or stub: what the result is (imaging/__init__.py)
    description: str | None = None    # reimagine only: what the vision model said about the photo
    image_prompt: str | None = None   # reimagine only: the prompt the image model got
    description_cut: bool = False     # reimagine only: the description did not fit the prompt limit
    has_source: bool = False          # the normalised photo was kept, to show beside the result
    attempts: int = 0
    started: float = 0.0              # monotonic clock, when the job began to run
    prepared: dict | None = None      # what was started ahead of the job, and how long that took
    prompt_added: str | None = None   # what the application added to the agent's prompt
    edit_task: object | None = field(default=None, repr=False)   # the edit, running beside the agent
    edit_error: str | None = None
    finish_called: bool = False       # the last sandbox step was started
    edit_at: int | None = None        # ms into the job at which the image model was started
    raced: int = 1                    # identical requests sent to the image provider at once
    race: list | None = None          # what became of each of them, once known
    race_records: list = field(default_factory=list, repr=False)   # the same, with the times the trace needs
    edit_started_ns: int = 0
    spans_sent: int = 0               # how many of `spans` have been sent to the trace store

    @property
    def traceparent(self) -> str:
        return f"00-{self.trace_id}-{self.span_id}-01"

    def public(self) -> dict:
        return {"id": self.id, "status": self.status, "stage": self.stage, "error": self.error,
                "instruction": self.instruction, "theme": self.theme, "timings": self.timings,
                "steps": self.steps, "prompt": self.prompt, "backend": self.backend,
                "backend_real": self.backend_real, "finished_by": self.finished_by, "attempts": self.attempts,
                "mode": self.mode, "description": self.description, "image_prompt": self.image_prompt,
                "description_cut": self.description_cut, "prepared": self.prepared,
                "prompt_added": self.prompt_added, "edit_at": self.edit_at, "raced": self.raced, "race": self.race,
                # How long the job has run, so that a page opened in the middle shows the right clock.
                "running_ms": int((time.monotonic() - self.started) * 1000) if self.status == "running" and self.started else None,
                "source": f"/api/images/{self.id}-source.jpg" if self.has_source else None,
                "trace_id": self.trace_id, "image": f"/api/images/{self.id}.jpg" if self.status == "done" else None}


class QueueFull(Exception):
    pass


class State:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.jobs: dict[str, Job] = {}
        self.queue: asyncio.Queue[Job] = asyncio.Queue()
        self.clients: set[asyncio.Queue[str]] = set()
        self.view = "vote"
        self.vote_open = False
        self.votes: dict[str, str] = {}                 # session -> theme id
        self.first_reached: dict[tuple[str, int], float] = {}
        self.winner: str | None = None
        self.stage_photo: bytes | None = None
        self.taps = 0                                    # requests that reached /api/tap
        self.phone_rejected: dict[str, int] = {}         # session -> 429 answers that phone counted
        self.drop_hits = 0                               # requests that reached the drill's receiving end
        self.drill: dict | None = None
        self.backend_name, self.backend_real, self.backend_mode = "stub", False, "stub"
        self.prepared = False   # a sandbox and a runtime stand ready for the next job

    # -- the vote (docs/demo.md, section 11) ---------------------------------------------
    def tally(self) -> dict[str, int]:
        counts = {t.id: 0 for t in self.settings.themes}
        for theme in self.votes.values():
            counts[theme] += 1
        return counts

    def cast(self, session: str, theme: str) -> None:
        if not self.vote_open or self.settings.theme(theme) is None:
            return
        self.votes[session] = theme
        count = self.tally()[theme]
        self.first_reached.setdefault((theme, count), time.monotonic())

    def decide(self) -> str:
        """Most votes wins; a tie goes to the theme that reached that count first; no votes: the first theme."""
        counts = self.tally()
        best = max(counts.values())
        if best == 0:
            return self.settings.themes[0].id
        tied = [t for t, c in counts.items() if c == best]
        return min(tied, key=lambda t: self.first_reached.get((t, best), float("inf")))

    # -- jobs ----------------------------------------------------------------------------
    def submit(self, session: str, instruction: str, theme: str | None, photo: bytes, presenter: bool) -> Job:
        waiting = sum(1 for j in self.jobs.values() if j.status in ("queued", "running"))
        if waiting >= self.settings.max_queue_length:
            raise QueueFull("the queue is full")
        mine = sum(1 for j in self.jobs.values() if j.session == session)
        if not presenter and mine >= self.settings.max_jobs_per_session:
            raise QueueFull("this phone has used all its jobs")
        job = Job(id=secrets.token_urlsafe(8), session=session, instruction=instruction, theme=theme, photo=photo)
        self.jobs[job.id] = job
        self.queue.put_nowait(job)
        return job

    def running(self) -> list[Job]:
        return [j for j in self.jobs.values() if j.status == "running"]

    # -- the hub -------------------------------------------------------------------------
    def snapshot(self) -> dict:
        latest = max(self.jobs.values(), key=lambda j: j.created, default=None)
        return {"view": self.view, "vote_open": self.vote_open, "tally": self.tally(), "votes": len(self.votes),
                "winner": self.winner, "has_stage_photo": self.stage_photo is not None, "taps": self.taps,
                "phone_rejected": sum(self.phone_rejected.values()), "drop_hits": self.drop_hits,
                "drill": self.drill, "tap_limit": self.settings.tap_limit,
                "themes": [{"id": t.id, "label": t.label} for t in self.settings.themes],
                "job": latest.public() if latest else None,
                "queued": sum(1 for j in self.jobs.values() if j.status == "queued"),
                "max_concurrent_jobs": self.settings.max_concurrent_jobs, "prepared": self.prepared}

    def publish(self) -> None:
        message = json.dumps(self.snapshot())
        for client in list(self.clients):
            if client.full():      # a slow page skips states; the next one it reads is current
                client.get_nowait()
            client.put_nowait(message)
