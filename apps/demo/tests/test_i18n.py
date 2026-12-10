"""The page's two string tables, and that the code and the tables agree.

A key in one language and not in the other, a sentence that takes other values than its
translation, a key the code uses and the tables lack, a key no code uses: each fails here.
"""
import ast
import dataclasses
import re
from pathlib import Path

import pytest

from ail_demo import i18n, pipeline, telemetry, web
from ail_demo.config import THEMES, Settings
from ail_demo.state import State

SOURCE = Path(i18n.__file__).parent
EN, ZH = i18n.table("en"), i18n.table("zh")
KEY = re.compile(r"[a-z_]+(?:\.[a-z0-9_]+)+")
NAMESPACES = {key.split(".")[0] for key in EN}


def keys_in_python() -> set[str]:
    """Every string in the application's modules that has the shape and the first word of a key."""
    found = set()
    for path in SOURCE.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and KEY.fullmatch(node.value) \
                    and node.value.split(".")[0] in NAMESPACES:
                found.add(node.value)
    return found


def keys_in_page() -> set[str]:
    """Keys the page's script hands to t(), K() or M(), and the keys its HTML names."""
    script = (SOURCE / "static" / "console.js").read_text()
    html = web.NO_TOKEN + "".join((SOURCE / name).read_text() for name in ("static/console.html", "demos.html", "release.html"))
    release = (SOURCE / "release.js").read_text()
    topology = (SOURCE / "static" / "topology.js").read_text()
    usage = (SOURCE / "static" / "model-usage.js").read_text()
    topology_keys = set(re.findall(r'"(topology\.[a-z_]+)"', topology))
    usage_keys = set(re.findall(r'"(model_usage\.[a-z_]+)"', usage))
    return topology_keys | usage_keys | set(re.findall(r'"(rollout\.[a-z_]+)"', release)) | set(re.findall(r"""\b[tKM]\(\s*"([^"]+)\"""", script)) | set(re.findall(r'data-i18n(?:-[a-z]+)?="([^"]+)"', html))


def test_both_languages_have_the_same_keys_and_take_the_same_values():
    assert sorted(set(EN) - set(ZH)) == [], "in English, not in Chinese"
    assert sorted(set(ZH) - set(EN)) == [], "in Chinese, not in English"
    for key in EN:
        assert sorted(i18n.PLACEHOLDER.findall(EN[key])) == sorted(i18n.PLACEHOLDER.findall(ZH[key])), key
        assert EN[key], key
    assert [key for key in ZH if not ZH[key]] == ["sentence.sep"]      # Chinese sentences follow each other without a space


def test_every_key_the_code_uses_is_in_the_tables_and_every_key_is_used():
    assert [theme.id for theme in THEMES] == ["space", "felt", "cartoon"]                # the Moon first: it is what the page starts with
    used = keys_in_python() | keys_in_page() | {f"theme.{theme.id}" for theme in THEMES}
    assert len(keys_in_python()) > 80 and len(keys_in_page()) > 150          # the searches found what they are for
    assert sorted(used - set(EN)) == [], "used in the code, missing from the tables"
    used |= {"list.clause"}                                                  # read by name in i18n.render and in the page's show()
    assert sorted(set(EN) - used) == [], "in the tables, used nowhere"
    # the script takes no key from a place the search above cannot see
    script = (SOURCE / "static" / "console.js").read_text()
    for call in re.findall(r"\bt\(([^\"`)][^,)]*)", script):
        assert re.fullmatch(r"(?:LANE|FROM|CAPTION|CAMERA_HEAD|STAGE)\[[\w.?]+\]|key|message\.k|node\.dataset\.\w+", call.strip()), call
    assert re.findall(r"\bt\(`([^`]*)`", script) == ["theme.${theme.id}"]


def test_chinese_is_plain_with_half_width_digits_and_no_dashes():
    for key, sentence in ZH.items():
        assert not re.search(r"[—–]|--", sentence), key                       # no dashes
        assert not re.search(r"[０-９％]", sentence), key                       # half-width digits and units
        if key not in ("who.sandbox", "tl.who.opensandbox", "sim.trace", "tl.tag.real", "step.prompt.wrote", "stage.agent", "list.sep", "list.last",
                       "list.clause", "sentence.sep"):
            assert re.search(r"[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]", sentence), f"{key} is not translated"
    for name in ("OpenSandbox", "gVisor", "Jaeger", "Prometheus", "HTTPS", "127.0.0.1", "JPEG", "token"):
        for key in EN:                                                         # names stay as they are
            assert (name in EN[key]) <= (name in ZH[key]), (key, name)


def messages(node):
    if isinstance(node, dict):
        if "k" in node or "raw" in node:
            yield node
        for value in node.values():
            yield from messages(value)
    elif isinstance(node, list):
        for item in node:
            yield from messages(item)


@pytest.mark.parametrize("lang", i18n.LANGS)
def test_everything_the_application_reports_can_be_said(tmp_path, lang):
    """Jobs in every state the page knows, and the timeline's rows: each message has its sentence and its values."""
    state = State(dataclasses.replace(Settings(), data_dir=tmp_path))
    said = [pipeline.steps(None)]
    call = lambda tool, detail, at, **more: {"tool": tool, "detail": detail, "at": at, **more}
    for mode, race, extra in (
            ("edit", [{"n": 1, "outcome": "used", "ms": 9000}, {"n": 2, "outcome": "refused", "ms": 4000},
                      {"n": 3, "outcome": "cancelled", "ms": 9000}], {}),
            ("edit", [{"n": n, "outcome": o, "ms": 4000} for n, o in enumerate(("refused", "dropped", "failed", "picture", "running", "odd"), 1)],
             {"fallback": {"from": "azure", "to": "dashscope", "reason": "all failed"}}),
            ("edit", None, {"fallback": {"from": "azure", "to": "dashscope", "reason": "refused"}, "attempts": 2}),
            ("edit", [{"n": n, "outcome": "refused", "ms": 4000} for n in (1, 2)], {"edit_error": "refused by the provider", "status": "failed"}),
            ("stub", None, {"finished_by": "application"}), ("reimagine", None, {"edit_error": "no answer", "status": "failed"})):
        for stage in ("sandbox", "agent", "collect", "done"):
            job = state.submit("x", "space", b"p" * 4096, origin="page" if race else "control")
            job.status, job.backend, job.mode, job.stage, job.raced = "running", "azure", mode, stage if stage != "done" else "collect", 3
            if stage != "sandbox":
                job.timings["sandbox"], job.prepared = 300, {"sandbox_ms": 3000, "runtime_ms": 5000, "age_s": 5} if race else None
                job.steps += [call("sandbox_command_run", "normalize", 2000, returned=2400), call("image_edit_image", "x", 4000),
                              call("sandbox_command_run", "finish", 6000), call("sandbox_command_run", "finish", 14000),
                              {"tool": "reminder", "detail": "reminded"}, {"tool": "application", "kind": "sandbox-retry", "detail": "again"},
                              {"tool": "application", "detail": "something else"}]
                job.has_source, job.prompt, job.edit_at, job.race = True, "put everyone on the Moon", 4000, race
            if stage == "done":
                job.status, job.edited, job.timings["picture"], job.finished_by = "done", True, 15000, "agent"
                job.spans.append({"id": job.span_id})
            for name, value in extra.items():
                setattr(job, name, value)
            if job.status == "failed":
                job.error = f"{job.stage}: it failed"
            said += [pipeline.steps(job), pipeline.notes(job)]
            state.jobs.clear()

    def row(id, name, start, ms, parent="root", service="demo-app", status="", outcome=""):
        return {"service": service, "name": name, "id": id, "parent": parent, "start": start, "ms": ms, "status": status, "outcome": outcome}
    names = [*telemetry.ROOTS, *telemetry.STAGE_LABELS, *telemetry.NAMED, "image backend: azure", "image backend: stub (STUB, no image model)",
             "image backend: zhipu (re-imagined from a description, not an edit)", "image backend: dashscope (after azure failed)",
             "image request", "demo app: something", "another: thing"]
    rows = [row(f"a{n}", name, n, 5) for n, name in enumerate(names)]
    rows += [row(f"q{n}", f"image request {n} of 7: x", 30 + n, 5, outcome=o)
             for n, o in enumerate(("used", "picture", "cancelled", "refused", "dropped", "failed", "odd"), 1)]
    gateway = dict(service="agentgateway", status="200")
    rows += [row("m", "model call", 50, 5, **gateway), row("t1", "tool call: sandbox_command_run", 60, 5, **gateway),
             row("t2", "tool call: image_edit_image", 70, 5, **gateway), row("t3", "tool call: sandbox_command_run", 80, 5, **gateway),
             row("e1", "egress refused: host.invalid", 90, 1, service="agentgateway", status="403"),
             row("e2", "egress refused:", 91, 1, service="agentgateway", status="403"), row("g", "POST /api/tap", 95, 1, service="agentgateway", status="429")]
    said += [telemetry.timeline(rows, [(60, "normalize")]), telemetry.timeline(rows, [(None, i18n.m("tl.the_upload"))] * 2)]
    said += [i18n.m("trace.note.own", why=i18n.m(why)) for why in ("trace.why.off", "trace.why.late")]
    said += [i18n.m("trace.note.jaeger"), i18n.m("trace.note.simulated")]

    found = list(messages(said))
    assert len(found) > 400 and {m["k"] for m in found if "k" in m} >= {"note.race.none", "tl.request", "note.sandbox_retry", "step.finish.app"}
    for message in found:
        sentence = i18n.render(message, lang)             # fails on a key or a value that is missing
        assert "{" not in sentence and sentence == sentence.strip(), message


def test_the_page_can_say_what_the_application_refused(tmp_path):
    """An answer the page may show carries the key of the page's own sentence beside the words for scripts."""
    import io

    from PIL import Image
    from starlette.testclient import TestClient

    conf = dataclasses.replace(Settings(), data_dir=tmp_path, presenter_token="secret-token", max_upload_bytes=20_000)
    state = State(conf)
    client = TestClient(web.build(conf, state), cookies={"ail_presenter": "secret-token"})
    picture = io.BytesIO()
    Image.new("RGB", (64, 48)).save(picture, "JPEG")
    photo = {"photo": ("a.jpg", picture.getvalue())}
    answers = [client.post("/api/jobs", files={"photo": ("a.txt", b"<html>")}, data={"theme": "space"}),
               client.post("/api/jobs", files={"photo": ("a.jpg", b"\xff\xd8\xff" + b"0" * 30_000)}, data={"theme": "space"}),
               client.post("/api/jobs", data={"theme": "space"}), client.post("/api/jobs", files=photo, data={"theme": "none"}),
               client.post("/api/jobs", files=photo, data={"theme": "space"}), client.post("/api/jobs", files=photo, data={"theme": "space"}),
               client.post("/api/control/drill")]
    assert [(a.status_code, a.json().get("code")) for a in answers] == [
        (415, "err.not_image"), (413, "err.too_large"), (400, "err.no_photo"), (400, "err.theme"), (202, None), (409, "err.busy"),
        (503, "err.no_worker")]
    assert all(a.json()["error"] and a.json()["code"] in EN for a in answers if a.status_code >= 400)   # the words for scripts stay
    assert client.get("/api/state").json()["tap_limit_default"] is True
    assert EN["auth.heading"] in TestClient(web.build(conf, state)).get("/demos/image/").text
