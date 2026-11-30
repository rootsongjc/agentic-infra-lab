#!/usr/bin/env python3
"""Virtual test: paper compatibility checks for the versions pinned in versions.yaml.

Runs without a cluster and without credentials; it needs network access only to fetch
charts, official manifests, JSON schemas and registry metadata. For every profile, and for
every sandbox runtime the profile offers (`sandbox_runtimes`; the first is the default, the
others are reported as `<profile>+<runtime>`), it walks the install steps in order. A
profile that offers both tracing settings (`tracing: [<default>, <other>]`; the local profile,
where the default is off) is walked once more with the default runtime and the other setting,
reported as `<profile>+tracing` (or `<profile>+notracing` where the default is on). Checked
per step:

  fetch         the pinned chart / official manifest can be fetched at the pinned version
  kube-version  Chart.yaml kubeVersion constraints (chart and subcharts) accept the pinned
                Kubernetes version
  render        `helm template` succeeds with the profile's values files
  schema        rendered manifests validate against Kubernetes schemas of the pinned version
                (kubeconform, strict); custom resources validate against the schemas of the
                CRDs installed by this or an earlier step, never ignored
  crd-versions  every custom resource uses a group/version/kind served by one of those CRDs
  sandbox-runtime  the OpenSandbox server config a step renders names the selected runtime,
                and the RuntimeClass it names is created by an earlier step; once per run,
                the runtime-*.yaml config variants differ only in [secure_runtime]
  namespace     every namespace a step uses (a chart's release namespace, and the namespace
                of every rendered or hand-written resource) is created by a Namespace object
                of an earlier step or of the step itself; and no chart renders a Namespace
                that an earlier step already created (Helm refuses to adopt it)

and once per profile variant, over everything it rendered:

  gateway-refs  every Gateway API reference resolves: a route's parent Gateway and listener
                exist and the listener admits the route's namespace; a route's backend, an
                AgentgatewayPolicy's target and an MCP target inside the cluster exist. A
                Service this repository does not create yet (the demo application, the
                OpenSandbox MCP server) passes only if the step declares it as `unbuilt`
  mcp-tools     the tools an agent sees on the gateway's MCP endpoint are exactly the ones
                the demo application's agent calls (apps/demo/ail_demo/agent.py): each
                `<target>_<tool>` that the authorisation rule allows the role `agent`
                names a declared MCP target, every declared target has such a rule, and
                no rule names a target that is not declared. Static: whether a server
                really offers the tool is seen only on a running cluster
  sandbox-egress  the sandbox NetworkPolicy lets sandbox pods out to one place only, the
                port of the gateway listener `egress`; that listener has a catch-all route
                with no backend, answered by the gateway with a 4xx direct response; and
                every route on it that does forward names a host
  demo-limits   the number of jobs the demo application may run at once, in the rendered
                ConfigMap `demo-limits`, is the number the profile declares
                (`demo_concurrency`; 1 in the local profile)
  gpu-node      for a profile that declares a tainted GPU node (`gpu_node`; the full
                profile): every workload that selects the node tolerates the taint, and the
                workloads that must not run there (Agent Substrate's node agent) neither
                tolerate it nor select the node
  kagent-install  for a profile installed in part by the kagent CLI (`kagent_install`; the
                full profile): the CLI's configuration names the pinned charts and the
                values files the profile's steps render with; and, with the CLI's own
                `kagent install --dry-run`, the releases, charts, versions, namespaces and
                order it would apply are the profile's steps and its merged values are
                the rendered ones
  tracing       with tracing on, every OTLP endpoint a manifest names is a Service and port
                the tracing step renders; with tracing off, nothing is rendered into the
                tracing namespace and no manifest names an endpoint in it

and once per run:

  k8s-range     the pinned Kubernetes minor is inside each component's documented range
  source        API versions agree across components, read from upstream source at the tags
  image         every referenced image tag exists in its registry (anonymous lookup)
  image-arch    for a profile that declares a `platform` (the local profile: linux/arm64),
                every image it renders is published for that platform

It proves nothing about GPUs, drivers, KVM, Kata boot, scheduling or performance.
Exit status is non-zero if any check fails.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROFILES = ["external-api", "minimal", "full", "local"]
PASS, FAIL, SKIP = "PASS", "FAIL", "SKIP"

# API groups served by Kubernetes itself. Anything else needs a CRD.
BUILTIN_GROUP_SUFFIXES = (".k8s.io",)
BUILTIN_GROUPS = {
    "", "apps", "batch", "autoscaling", "policy", "extensions",
}
# *.k8s.io groups that are NOT built in (they come from CRDs).
CRD_K8S_IO_GROUPS = {
    "gateway.networking.k8s.io", "inference.networking.k8s.io",
    "gateway.networking.x-k8s.io", "inference.networking.x-k8s.io",
    "nfd.k8s-sigs.io", "leaderworkerset.x-k8s.io", "autoscaling.k8s.io",
}


# Namespaces every cluster has. Nothing else is assumed to exist: the profiles create every
# namespace they use explicitly, and `make deploy` will not rely on `helm --create-namespace`.
BUILTIN_NAMESPACES = {"default", "kube-system", "kube-public", "kube-node-lease"}


class _Loader(yaml.SafeLoader):
    """SafeLoader without the YAML 1.1 '=' value tag, which Kubernetes manifests use as a string."""


_Loader.yaml_implicit_resolvers = {
    key: [(tag, regexp) for tag, regexp in resolvers if tag != "tag:yaml.org,2002:value"]
    for key, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


class Results:
    """Check results. A check with the same outcome in several profiles is one row."""

    def __init__(self) -> None:
        self.labels: list[str] = []   # every profile/runtime variant of this run
        self.rows: dict[tuple[str, str, str, str], dict] = {}
        self.order: list[tuple[str, str, str, str]] = []

    def add(self, check: str, subject: str, status: str, detail: str, profile: str = "-") -> None:
        key = (check, subject, status, detail)
        row = self.rows.get(key)
        if row is None:
            self.rows[key] = {"check": check, "subject": subject, "status": status,
                              "detail": detail, "profiles": [profile]}
            self.order.append(key)
        elif profile not in row["profiles"]:
            row["profiles"].append(profile)

    def counts(self) -> dict[str, int]:
        out = {PASS: 0, FAIL: 0, SKIP: 0}
        for row in self.rows.values():
            out[row["status"]] += 1
        return out

    def render(self) -> str:
        header = ["#", "CHECK", "SUBJECT", "PROFILES", "RESULT", "DETAIL"]
        table = [header]
        for i, key in enumerate(self.order, 1):
            r = self.rows[key]
            profiles = "-" if r["profiles"] == ["-"] else (
                "all" if len(self.labels) > 1 and set(r["profiles"]) == set(self.labels)
                else ",".join(r["profiles"]))
            table.append([str(i), r["check"], r["subject"], profiles, r["status"], r["detail"]])
        widths = [max(len(row[c]) for row in table) for c in range(len(header) - 1)]
        lines = []
        for n, row in enumerate(table):
            cells = [row[c].ljust(widths[c]) for c in range(len(widths))] + [row[-1]]
            lines.append("  ".join(cells).rstrip())
            if n == 0:
                lines.append("  ".join("-" * w for w in widths) + "  " + "-" * 6)
        return "\n".join(lines)


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def http_get(url: str, timeout: int = 60, retries: int = 3) -> bytes:
    """GET with a hard overall deadline per attempt (a stalled transfer must not hang the run)."""
    curl = shutil.which("curl")
    last = ""
    for attempt in range(retries):
        if curl:
            proc = subprocess.run([curl, "-fsSL", "--max-time", str(timeout), "-A",
                                   "agentic-infra-lab-virtual-test", url], capture_output=True)
            if proc.returncode == 0:
                return proc.stdout
            last = proc.stderr.decode(errors="replace").strip() or f"curl exit {proc.returncode}"
            if "error: 404" in last:
                break
        else:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "agentic-infra-lab-virtual-test"})
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    return resp.read()
            except Exception as exc:
                last = str(exc)
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET {url}: {last}")


# --------------------------------------------------------------------------- versions

def parse_version(text: str) -> tuple[int, int, int]:
    m = re.match(r"v?(\d+)\.(\d+)(?:\.(\d+))?", text.strip())
    if not m:
        raise ValueError(f"not a version: {text!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)


def constraint_ok(constraint: str, version: str) -> bool:
    """Evaluate a Helm kubeVersion constraint (Masterminds semver subset).

    Supports ||, comma/space AND, and the operators = != > >= < <= ^ ~ on x.y.z versions.
    Raises ValueError for anything else, so an unknown form is reported, not guessed.
    """
    ver = parse_version(version)
    for alternative in constraint.split("||"):
        terms = re.findall(r"(>=|<=|!=|>|<|=|\^|~)?\s*v?(\d+(?:\.\d+){0,2})(?:-[0-9A-Za-z.-]+)?",
                           alternative)
        leftover = re.sub(r"(>=|<=|!=|>|<|=|\^|~)?\s*v?\d+(?:\.\d+){0,2}(?:-[0-9A-Za-z.-]+)?", "",
                          alternative).replace(",", "").strip()
        if not terms or leftover:
            raise ValueError(f"unsupported constraint: {constraint!r}")
        ok = True
        for op, num in terms:
            want = parse_version(num)
            if op in ("", "="):
                ok &= ver == want
            elif op == "!=":
                ok &= ver != want
            elif op == ">":
                ok &= ver > want
            elif op == ">=":
                ok &= ver >= want
            elif op == "<":
                ok &= ver < want
            elif op == "<=":
                ok &= ver <= want
            elif op == "^":
                upper = (want[0] + 1, 0, 0) if want[0] > 0 else (0, want[1] + 1, 0)
                ok &= want <= ver < upper
            elif op == "~":
                ok &= want <= ver < (want[0], want[1] + 1, 0)
        if ok:
            return True
    return False


# --------------------------------------------------------------------------- fetching

class Fetcher:
    def __init__(self, cache: Path) -> None:
        self.cache = cache
        (cache / "charts").mkdir(parents=True, exist_ok=True)
        (cache / "manifests").mkdir(parents=True, exist_ok=True)

    def chart(self, spec: dict) -> Path:
        """Return the directory of the unpacked chart described by a versions.yaml chart spec."""
        version = str(spec["version"])
        if "oci" in spec:
            name = spec["oci"].rstrip("/").rsplit("/", 1)[-1]
            dest = self.cache / "charts" / f"{name}-{version}"
            if not (dest / name / "Chart.yaml").exists():
                self._pull(["helm", "pull", spec["oci"], "--version", version], dest)
            return dest / name
        if "repo" in spec:
            name = spec["name"]
            dest = self.cache / "charts" / f"{name}-{version}"
            if not (dest / name / "Chart.yaml").exists():
                self._pull(["helm", "pull", name, "--repo", spec["repo"], "--version", version], dest)
            return dest / name
        if "git" in spec:
            owner_repo = urllib.parse.urlparse(spec["git"]).path.strip("/")
            key = hashlib.sha1(f"{spec['git']}@{spec['ref']}:{spec['path']}".encode()).hexdigest()[:10]
            dest = self.cache / "charts" / f"git-{owner_repo.replace('/', '-')}-{key}"
            chart_dir = dest / spec["path"]
            if not (chart_dir / "Chart.yaml").exists():
                shutil.rmtree(dest, ignore_errors=True)
                dest.mkdir(parents=True)
                url = f"https://codeload.github.com/{owner_repo}/tar.gz/refs/tags/{spec['ref']}"
                data = http_get(url, timeout=300)
                # Only the parent of the chart directory is needed (file:// sibling dependencies).
                wanted = str(Path(spec["path"]).parent) + "/"
                with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
                    for member in tar.getmembers():
                        rel = member.name.split("/", 1)[1] if "/" in member.name else ""
                        if not rel.startswith(wanted) or not (member.isfile() or member.isdir()):
                            continue
                        member.name = rel
                        tar.extract(member, dest, filter="data")
                found = yaml.safe_load((chart_dir / "Chart.yaml").read_text())["version"]
                if str(found) != version:
                    raise RuntimeError(f"chart at {spec['ref']}:{spec['path']} is {found}, pinned {version}")
                if yaml.safe_load((chart_dir / "Chart.yaml").read_text()).get("dependencies"):
                    proc = run(["helm", "dependency", "build", str(chart_dir)])
                    if proc.returncode != 0:
                        raise RuntimeError("helm dependency build: " + proc.stderr.strip()[-300:])
            return chart_dir
        raise RuntimeError(f"unknown chart spec: {spec}")

    @staticmethod
    def _pull(cmd: list[str], dest: Path) -> None:
        shutil.rmtree(dest, ignore_errors=True)
        dest.mkdir(parents=True)
        last = ""
        for attempt in range(3):
            try:
                proc = run(cmd + ["--untar", "--untardir", str(dest)], timeout=300)
            except subprocess.TimeoutExpired:
                last = "helm pull timed out after 300s"
                continue
            if proc.returncode == 0:
                return
            last = proc.stderr.strip()
            time.sleep(3 * (attempt + 1))
        shutil.rmtree(dest, ignore_errors=True)
        raise RuntimeError(last[-300:] or "helm pull failed")

    def manifest(self, url: str) -> Path:
        name = hashlib.sha1(url.encode()).hexdigest()[:10] + "-" + url.rsplit("/", 1)[-1]
        dest = self.cache / "manifests" / name
        if not dest.exists():
            dest.write_bytes(http_get(url, timeout=120))
        return dest


def chart_kube_versions(chart_dir: Path) -> list[tuple[str, str]]:
    """(chart name, kubeVersion) for the chart and every unpacked or packaged subchart."""
    found: list[tuple[str, str]] = []

    def visit_meta(meta: dict) -> None:
        if meta and meta.get("kubeVersion"):
            found.append((str(meta.get("name")), str(meta["kubeVersion"])))

    visit_meta(yaml.safe_load((chart_dir / "Chart.yaml").read_text()))
    sub = chart_dir / "charts"
    if sub.is_dir():
        for entry in sorted(sub.iterdir()):
            if entry.is_dir() and (entry / "Chart.yaml").exists():
                found.extend(chart_kube_versions(entry))
            elif entry.suffix == ".tgz":
                with tarfile.open(entry) as tar:
                    for member in tar.getmembers():
                        if member.name.endswith("/Chart.yaml"):
                            visit_meta(yaml.safe_load(tar.extractfile(member).read()))
    return found


# --------------------------------------------------------------------------- CRDs

def load_docs(text: str) -> list[dict]:
    docs = []
    for doc in yaml.load_all(text, Loader=_Loader):
        if isinstance(doc, dict) and doc.get("kind") and doc.get("apiVersion"):
            docs.append(doc)
    return docs


def strictify(schema):
    """Make a CRD openAPIV3Schema usable by kubeconform in strict mode."""
    if isinstance(schema, list):
        return [strictify(s) for s in schema]
    if not isinstance(schema, dict):
        return schema
    out = {k: strictify(v) for k, v in schema.items()}
    if out.pop("x-kubernetes-int-or-string", False):
        out.pop("type", None)
        out.setdefault("oneOf", [{"type": "string"}, {"type": "integer"}])
    if (out.get("type") == "object" and "properties" in out
            and "additionalProperties" not in out
            and not out.get("x-kubernetes-preserve-unknown-fields")):
        out["additionalProperties"] = False
    return out


class CRDIndex:
    """CRDs made available by the steps processed so far."""

    def __init__(self, schema_dir: Path) -> None:
        self.schema_dir = schema_dir
        shutil.rmtree(schema_dir, ignore_errors=True)
        schema_dir.mkdir(parents=True)
        self.served: dict[tuple[str, str], set[str]] = {}   # (group, kind) -> versions
        self.origin: dict[tuple[str, str], str] = {}

    def add(self, docs: list[dict], origin: str) -> int:
        n = 0
        for doc in docs:
            if doc.get("kind") != "CustomResourceDefinition":
                continue
            spec = doc.get("spec", {})
            group, kind = spec.get("group"), spec.get("names", {}).get("kind")
            for ver in spec.get("versions", []):
                if not ver.get("served", True):
                    continue
                self.served.setdefault((group, kind), set()).add(ver["name"])
                self.origin[(group, kind)] = origin
                schema = strictify((ver.get("schema") or {}).get("openAPIV3Schema") or {"type": "object"})
                # Top-level apiVersion/kind/metadata are implicit in CRD schemas.
                props = schema.setdefault("properties", {})
                props.setdefault("apiVersion", {"type": "string"})
                props.setdefault("kind", {"type": "string"})
                props["metadata"] = {"type": "object"}
                # kubeconform's {{.ResourceKind}} is the lowercased kind; match it exactly so the
                # lookup also works on case-sensitive filesystems.
                target = self.schema_dir / group / f"{kind.lower()}_{ver['name']}.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(schema))
                n += 1
        return n

    def api_versions(self) -> list[str]:
        out = set()
        for (group, kind), versions in self.served.items():
            for v in versions:
                out.add(f"{group}/{v}")
                out.add(f"{group}/{v}/{kind}")
        return sorted(out)


def is_builtin_group(group: str) -> bool:
    if group in CRD_K8S_IO_GROUPS:
        return False
    return group in BUILTIN_GROUPS or group.endswith(BUILTIN_GROUP_SUFFIXES)


# --------------------------------------------------------------------------- images

def collect_images(node, out: set[str]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "image" and isinstance(value, str) and value.strip():
                out.add(value.strip())
            else:
                collect_images(value, out)
    elif isinstance(node, list):
        for item in node:
            collect_images(item, out)


def split_image(ref: str) -> tuple[str, str, str]:
    digest = None
    if "@" in ref:
        ref, digest = ref.split("@", 1)
    first, _, rest = ref.partition("/")
    if rest and ("." in first or ":" in first or first == "localhost"):
        registry, path = first, rest
    else:
        registry, path = "docker.io", ref
    tag = "latest"
    if ":" in path.rsplit("/", 1)[-1]:
        path, tag = path.rsplit(":", 1)
    if registry == "docker.io" and "/" not in path:
        path = "library/" + path
    return registry, path, digest or tag


MANIFEST_TYPES = ", ".join([
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
    "application/vnd.oci.image.manifest.v1+json",
    "application/vnd.docker.distribution.manifest.v2+json",
])


class RegistryAuthRequired(Exception):
    pass


def registry_request(ref: str, kind: str, reference: str | None = None, method: str = "GET"):
    """Anonymous request for a manifest or blob of an image. Returns (status, headers, body)."""
    registry, repo, default_reference = split_image(ref)
    host = "registry-1.docker.io" if registry == "docker.io" else registry
    url = f"https://{host}/v2/{repo}/{kind}/{reference or default_reference}"

    def send(token: str | None):
        headers = {"Accept": MANIFEST_TYPES, "User-Agent": "agentic-infra-lab-virtual-test"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(url, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, resp.headers, resp.read() if method == "GET" else b""
        except urllib.error.HTTPError as err:
            return err.code, err.headers, b""

    status, headers, body = send(None)
    if status == 401:
        challenge = headers.get("WWW-Authenticate", "")
        params = dict(re.findall(r'(\w+)="([^"]*)"', challenge))
        if not challenge.lower().startswith("bearer") or "realm" not in params:
            raise RegistryAuthRequired()
        query = {k: params[k] for k in ("service", "scope") if k in params}
        query.setdefault("scope", f"repository:{repo}:pull")
        token_doc = json.loads(http_get(params["realm"] + "?" + urllib.parse.urlencode(query), timeout=30))
        status, headers, body = send(token_doc.get("token") or token_doc.get("access_token"))
    return status, headers, body


def image_platforms(ref: str, _attempt: int = 1) -> tuple[set[str] | None, str]:
    """Platforms (os/architecture) an image reference is published for, or (None, reason)."""
    try:
        status, _, body = registry_request(ref, "manifests")
        if status != 200:
            return None, f"manifest not readable (HTTP {status})"
        doc = json.loads(body)
        if "manifests" in doc:
            found = {f"{m['platform']['os']}/{m['platform']['architecture']}"
                     for m in doc["manifests"] if m.get("platform")}
            found.discard("unknown/unknown")   # attestation manifests
            return found, ""
        status, _, body = registry_request(ref, "blobs", doc["config"]["digest"])
        if status != 200:
            return None, f"image config not readable (HTTP {status})"
        config = json.loads(body)
        return {f"{config['os']}/{config['architecture']}"}, ""
    except RegistryAuthRequired:
        return None, "registry requires authentication (no anonymous bearer flow)"
    except Exception as exc:
        if _attempt < 3:
            time.sleep(3 * _attempt)
            return image_platforms(ref, _attempt + 1)
        return None, f"registry not reachable: {exc}"[:110]


def image_exists(ref: str, _attempt: int = 1) -> tuple[str, str]:
    registry = split_image(ref)[0]
    try:
        status, _, _ = registry_request(ref, "manifests", method="HEAD")
    except RegistryAuthRequired:
        return SKIP, "registry requires authentication (no anonymous bearer flow)"
    except Exception as exc:
        if _attempt < 3:
            time.sleep(3 * _attempt)
            return image_exists(ref, _attempt + 1)
        return SKIP, f"registry not reachable: {exc}"[:110]
    if status == 200:
        return PASS, f"found in {registry}"
    if status == 404:
        return FAIL, f"not found in {registry} (HTTP 404)"
    if status in (401, 403):
        return SKIP, f"not readable anonymously (HTTP {status})"
    return SKIP, f"unexpected HTTP {status} from {registry}"


# --------------------------------------------------------------------------- main checks

def crd_problems(doc: dict) -> list[str]:
    """Structural checks for a CustomResourceDefinition.

    kubeconform cannot validate these: the kubernetes-json-schema project it reads from
    ships no schema for the CustomResourceDefinition kind itself.
    """
    name = doc.get("metadata", {}).get("name", "?")
    spec = doc.get("spec") or {}
    names = spec.get("names") or {}
    problems = []
    if doc.get("apiVersion") != "apiextensions.k8s.io/v1":
        problems.append(f"{name}: apiVersion {doc.get('apiVersion')} (only apiextensions.k8s.io/v1 is served)")
    if not spec.get("group") or not names.get("kind") or not names.get("plural"):
        problems.append(f"{name}: missing spec.group or spec.names.kind/plural")
    elif name != f"{names['plural']}.{spec['group']}":
        problems.append(f"{name}: metadata.name is not <plural>.<group>")
    if spec.get("scope") not in ("Namespaced", "Cluster"):
        problems.append(f"{name}: spec.scope is {spec.get('scope')!r}")
    versions = spec.get("versions") or []
    if sum(1 for v in versions if v.get("storage")) != 1:
        problems.append(f"{name}: needs exactly one storage version")
    for ver in versions:
        if ver.get("served") and not (ver.get("schema") or {}).get("openAPIV3Schema"):
            problems.append(f"{name}: served version {ver.get('name')} has no openAPIV3Schema")
    return problems


def kubeconform(binary: str, manifest: Path, docs: list[dict], kube_version: str, schema_dir: Path,
                cache: Path) -> tuple[str, str]:
    cache.mkdir(parents=True, exist_ok=True)
    cmd = [binary, "-strict", "-output", "json", "-summary",
           "-kubernetes-version", kube_version.lstrip("v"),
           "-cache", str(cache),
           "-skip", "CustomResourceDefinition",
           "-schema-location", "default",
           "-schema-location", str(schema_dir) + "/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json",
           str(manifest)]
    proc = run(cmd)
    try:
        doc = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return FAIL, (proc.stderr or proc.stdout).strip()[:160] or "kubeconform produced no output"
    summary = doc.get("summary", {})
    crd_docs = [d for d in docs if d["kind"] == "CustomResourceDefinition"]
    problems = sorted(p for d in crd_docs for p in crd_problems(d))
    bad = sorted((r for r in doc.get("resources", []) if r.get("status") in ("statusInvalid", "statusError")),
                 key=lambda r: (r.get("kind", ""), r.get("name", "")))
    if bad or summary.get("invalid") or summary.get("errors"):
        first = "; ".join(f"{r.get('kind')}/{r.get('name')}: {' '.join(r.get('msg', '').split())}" for r in bad[:2])
        return FAIL, f"{len(bad)} of {summary.get('valid', 0) + len(bad)} resources rejected: {first}"[:300]
    if problems:
        return FAIL, f"{len(problems)} CRD problem(s): " + "; ".join(problems[:2])[:260]
    if summary.get("skipped", 0) != len(crd_docs):
        return FAIL, f"{summary.get('skipped')} resources skipped by kubeconform, expected only {len(crd_docs)} CRDs"
    parts = []
    if summary.get("valid"):
        parts.append(f"{summary['valid']} resources valid against Kubernetes {kube_version} + CRD schemas")
    if crd_docs:
        parts.append(f"{len(crd_docs)} CRDs structurally checked")
    return PASS, "; ".join(parts) or "nothing to validate"


# What each sandbox runtime means for the OpenSandbox server config: (type, RuntimeClass).
SANDBOX_RUNTIMES = {
    "kata": ("kata", "kata-qemu-runtime-rs"),
    "gvisor": ("gvisor", "gvisor"),
    "runc": ("", None),
}


TRACING_NAMESPACE = "tracing"
# Where sandbox pods run, and the gateway listener that is their only way out.
SANDBOX_NAMESPACE = "opensandbox"
EGRESS_LISTENER = "egress"


def profile_variants(profile: str) -> list[tuple[str, str | None, str]]:
    """(label, runtime, tracing) for the default, every other runtime, and the other tracing setting.

    Tracing is a second switch, independent of the runtime. It is `on` unless the profile
    lists `tracing: [<default>, <other>]`; the non-default setting is walked once, with the
    default runtime.
    """
    definition = yaml.safe_load((ROOT / "profiles" / profile / "profile.yaml").read_text())
    runtimes = definition.get("sandbox_runtimes") or [None]
    tracing = definition.get("tracing") or ["on"]
    out = [(profile if i == 0 else f"{profile}+{rt}", rt, tracing[0]) for i, rt in enumerate(runtimes)]
    for other in tracing[1:]:
        out.append((f"{profile}+{'notracing' if other == 'off' else 'tracing'}", runtimes[0], other))
    return out


def steps_for(definition: dict, runtime: str | None, tracing: str = "on") -> list[dict]:
    """The steps that apply to a sandbox runtime and a tracing setting.

    `<runtime>` is substituted in paths; a step marked `tracing: ["on"]` is left out when
    tracing is off; `tracing_values` are values files layered on only when tracing is on.
    """
    out = []
    for step in definition["steps"]:
        if "runtime" in step and runtime not in step["runtime"]:
            continue
        if "tracing" in step and tracing not in step["tracing"]:
            continue
        step = dict(step)
        if tracing == "on" and step.get("tracing_values"):
            step["values"] = list(step.get("values", [])) + list(step["tracing_values"])
        for key in ("values", "manifests"):
            if key in step:
                step[key] = [v.replace("<runtime>", runtime or "") for v in step[key]]
        out.append(step)
    return out


def sandbox_server_configs(docs: list[dict]) -> list[dict]:
    """Parsed OpenSandbox server config files found in rendered ConfigMaps."""
    found = []
    for doc in docs:
        if doc["kind"] != "ConfigMap":
            continue
        for value in (doc.get("data") or {}).values():
            if isinstance(value, str) and "execd_image" in value and "[kubernetes]" in value:
                found.append(tomllib.loads(value))
    return found


def check_sandbox_runtime(runtime: str | None, docs: list[dict], runtime_classes: dict[str, str],
                          results: Results, subject: str, profile: str) -> None:
    configs = sandbox_server_configs(docs)
    if not configs:
        return
    if runtime not in SANDBOX_RUNTIMES:
        results.add("sandbox-runtime", subject, FAIL, f"profile selects unknown sandbox runtime {runtime!r}", profile)
        return
    want_type, want_class = SANDBOX_RUNTIMES[runtime]
    for config in configs:
        secure = config.get("secure_runtime") or {}
        got_type, got_class = secure.get("type", ""), secure.get("k8s_runtime_class")
        if got_type != want_type or got_class != want_class:
            results.add("sandbox-runtime", subject, FAIL,
                        f"runtime '{runtime}' selected, but the server config has type={got_type!r}, "
                        f"k8s_runtime_class={got_class!r}", profile)
        elif want_class and want_class not in runtime_classes:
            results.add("sandbox-runtime", subject, FAIL,
                        f"server config names RuntimeClass '{want_class}', which no step up to this one creates",
                        profile)
        elif want_class:
            results.add("sandbox-runtime", subject, PASS,
                        f"{runtime}: sandbox pods get RuntimeClass {want_class} <- {runtime_classes[want_class]}", profile)
        else:
            results.add("sandbox-runtime", subject, PASS, "runc: no [secure_runtime], sandbox pods get no RuntimeClass",
                        profile)


def check_runtime_variants(results: Results) -> None:
    """The per-runtime OpenSandbox config files must differ only in [secure_runtime]."""
    base, problems, seen = None, [], []
    for path in sorted((ROOT / "components" / "opensandbox").glob("runtime-*.yaml")):
        name = path.stem.removeprefix("runtime-")
        config = tomllib.loads(yaml.safe_load(path.read_text())["opensandbox-server"]["configToml"])
        secure = config.pop("secure_runtime", {})
        seen.append(name)
        if name not in SANDBOX_RUNTIMES:
            problems.append(f"{path.name}: unknown runtime")
        elif (secure.get("type", ""), secure.get("k8s_runtime_class")) != SANDBOX_RUNTIMES[name]:
            problems.append(f"{path.name}: [secure_runtime] does not describe '{name}'")
        if base is None:
            base = config
        elif config != base:
            problems.append(f"{path.name}: differs from the others outside [secure_runtime]")
    if problems or set(seen) != set(SANDBOX_RUNTIMES):
        problems = problems or [f"expected variants {sorted(SANDBOX_RUNTIMES)}, found {seen}"]
        results.add("sandbox-runtime", "components/opensandbox/runtime-*.yaml", FAIL, "; ".join(problems)[:260])
    else:
        results.add("sandbox-runtime", "components/opensandbox/runtime-*.yaml", PASS,
                    f"{len(seen)} variants ({', '.join(seen)}) identical except for [secure_runtime]")


def walk_strings(node):
    if isinstance(node, dict):
        for value in node.values():
            yield from walk_strings(value)
    elif isinstance(node, list):
        for item in node:
            yield from walk_strings(item)
    elif isinstance(node, str):
        yield node


CLUSTER_HOST = re.compile(r"\b([a-z0-9-]+)\.([a-z0-9-]+)\.svc(?:\.cluster\.local)?(?::(\d+))?")


def check_tracing(tracing: str, docs: list[dict], results: Results, profile: str) -> None:
    """OTLP endpoints must point at what the tracing step renders, or at nothing when it is off."""
    services = {d["metadata"]["name"]: {p.get("port") for p in d.get("spec", {}).get("ports", [])}
                for d in docs if d["kind"] == "Service"
                and (d["metadata"].get("namespace") == TRACING_NAMESPACE)}
    in_namespace = [d for d in docs if (d.get("metadata") or {}).get("namespace") == TRACING_NAMESPACE]
    refs: dict[tuple[str, int | None], str] = {}
    for doc in docs:
        if doc["kind"] in ("CustomResourceDefinition", "Namespace"):
            continue
        if (doc.get("metadata") or {}).get("namespace") == TRACING_NAMESPACE:
            continue
        for text in walk_strings({k: v for k, v in doc.items() if k != "metadata"}):
            for name, namespace, port in CLUSTER_HOST.findall(text):
                if namespace == TRACING_NAMESPACE:
                    refs[(name, int(port) if port else None)] = f"{doc['kind']}/{doc['metadata']['name']}"
    subject = "tracing endpoints"
    if tracing == "off":
        problems = [f"{len(in_namespace)} object(s) rendered into namespace '{TRACING_NAMESPACE}'"] if in_namespace else []
        problems += [f"{who} names {name}.{TRACING_NAMESPACE}" for (name, _), who in sorted(refs.items(), key=str)]
        if problems:
            results.add("tracing", subject, FAIL, "tracing is off, but " + "; ".join(problems)[:260], profile)
        else:
            results.add("tracing", subject, PASS, "tracing off: no tracing backend rendered and no manifest names one",
                        profile)
        return
    if not services:
        results.add("tracing", subject, FAIL, f"tracing is on, but no Service is rendered in '{TRACING_NAMESPACE}'",
                    profile)
        return
    problems = []
    for (name, port), who in sorted(refs.items(), key=str):
        if name not in services:
            problems.append(f"{who} names Service {name}.{TRACING_NAMESPACE}, which is not rendered")
        elif port is not None and port not in services[name]:
            problems.append(f"{who} names {name}.{TRACING_NAMESPACE}:{port}, not a port of that Service")
    if problems:
        results.add("tracing", subject, FAIL, "; ".join(problems)[:260], profile)
    else:
        shown = ", ".join(sorted({f"{n}:{p}" if p else n for n, p in refs})) or "none"
        results.add("tracing", subject, PASS,
                    f"tracing on: {len(refs)} endpoint reference(s) ({shown}) resolve to the rendered Service", profile)


def check_gateway_refs(docs: list[dict], unbuilt: set[str], results: Results, profile: str) -> None:
    """Routes, policies and MCP targets must reference objects the profile renders.

    A dangling reference is not a schema error: the object is accepted and does nothing.
    `unbuilt` lists Services (`<name>.<namespace>`) that first-party code will create later.
    """
    index = {(d["kind"], (d.get("metadata") or {}).get("namespace"), d["metadata"]["name"]): d
             for d in docs if d.get("metadata", {}).get("name")}
    problems, counted, pending = [], 0, set()

    def service(name: str, namespace: str, who: str) -> None:
        if ("Service", namespace, name) in index:
            return
        if f"{name}.{namespace}" in unbuilt:
            pending.add(f"{name}.{namespace}")
        else:
            problems.append(f"{who}: Service {name}.{namespace} is not rendered and not declared `unbuilt`")

    for (kind, namespace, name), doc in index.items():
        who = f"{kind}/{name}"
        spec = doc.get("spec") or {}
        if kind == "HTTPRoute":
            for ref in spec.get("parentRefs", []):
                if ref.get("kind", "Gateway") != "Gateway":
                    continue
                counted += 1
                gw_ns = ref.get("namespace", namespace)
                gateway = index.get(("Gateway", gw_ns, ref["name"]))
                if gateway is None:
                    problems.append(f"{who}: parent Gateway {ref['name']}.{gw_ns} is not rendered")
                    continue
                listeners = gateway["spec"].get("listeners", [])
                if ref.get("sectionName"):
                    listeners = [l for l in listeners if l["name"] == ref["sectionName"]]
                    if not listeners:
                        problems.append(f"{who}: Gateway {ref['name']} has no listener '{ref['sectionName']}'")
                        continue
                admitted = False
                for listener in listeners:
                    allowed = (listener.get("allowedRoutes") or {}).get("namespaces") or {}
                    source = allowed.get("from", "Same")
                    labels = (allowed.get("selector") or {}).get("matchLabels") or {}
                    if source == "All" or (source == "Same" and namespace == gw_ns) or (
                            source == "Selector" and labels.get("kubernetes.io/metadata.name") == namespace):
                        admitted = True
                if not admitted:
                    problems.append(f"{who}: no selected listener of Gateway {ref['name']} admits namespace {namespace}")
            for rule in spec.get("rules", []):
                for ref in rule.get("backendRefs", []):
                    counted += 1
                    ref_kind, ref_ns = ref.get("kind", "Service"), ref.get("namespace", namespace)
                    if ref_kind == "Service":
                        service(ref["name"], ref_ns, who)
                    elif (ref_kind, ref_ns, ref["name"]) not in index:
                        problems.append(f"{who}: backend {ref_kind} {ref['name']}.{ref_ns} is not rendered")
        elif kind == "AgentgatewayPolicy":
            for ref in spec.get("targetRefs", []):
                counted += 1
                if ref["kind"] == "Service":
                    service(ref["name"], namespace, who)
                elif (ref["kind"], namespace, ref["name"]) not in index:
                    problems.append(f"{who}: target {ref['kind']} {ref['name']}.{namespace} is not rendered")
        elif kind == "AgentgatewayBackend":
            for target in (spec.get("mcp") or {}).get("targets", []):
                static = target.get("static") or {}
                if static.get("backendRef"):
                    counted += 1
                    service(static["backendRef"]["name"], namespace, who)
                match = CLUSTER_HOST.fullmatch(static.get("host", ""))
                if match:
                    counted += 1
                    service(match.group(1), match.group(2), f"{who} target {target['name']}")
    if not counted:
        return
    if problems:
        results.add("gateway-refs", "routes, policies, MCP targets", FAIL, "; ".join(problems)[:300], profile)
    else:
        note = f"; not built yet, declared: {', '.join(sorted(pending))}" if pending else ""
        results.add("gateway-refs", "routes, policies, MCP targets", PASS,
                    f"{counted} reference(s) resolve to rendered objects{note}", profile)


TOOL_RULE = re.compile(r'mcp\.tool\.target\s*==\s*"([^"]+)"\s*&&\s*mcp\.tool\.name\s*==\s*"([^"]+)"')
ROLE_RULE = re.compile(r'apiKey\.role\s*==\s*"([^"]+)"')
AGENT_SOURCE = ROOT / "apps" / "demo" / "ail_demo" / "agent.py"


def agent_tools(source: str) -> set[str]:
    """The gateway-side names of the tools the demo application's agent is told to call."""
    return set(re.findall(r'^[A-Z_]+_TOOL\s*=\s*f"mcp__\{SERVER\}__(\w+)"', source, re.M))


def mcp_tool_problems(docs: list[dict], expected: set[str]) -> tuple[list[str], set[str]] | None:
    """What is wrong between MCP targets, the per-tool rule and the tools the agent calls.

    Returns None when no MCP backend is rendered, else the problems and the names the role
    `agent` is allowed, as the gateway shows them (`<target>_<tool>`).
    """
    backends = [d for d in docs if d["kind"] == "AgentgatewayBackend" and (d.get("spec") or {}).get("mcp")]
    if not backends:
        return None
    problems, visible = [], set()
    for backend in backends:
        name, namespace = backend["metadata"]["name"], backend["metadata"].get("namespace")
        targets = [t["name"] for t in backend["spec"]["mcp"].get("targets", [])]
        expressions = []
        for doc in docs:
            spec = doc.get("spec") or {}
            if doc["kind"] != "AgentgatewayPolicy" or doc["metadata"].get("namespace") != namespace:
                continue
            if not any(r["kind"] == "AgentgatewayBackend" and r["name"] == name for r in spec.get("targetRefs", [])):
                continue
            policy = (((spec.get("backend") or {}).get("mcp") or {}).get("authorization") or {}).get("policy") or {}
            expressions += policy.get("matchExpressions", [])
        if not expressions:
            problems.append(f"backend {name}: no authorisation rule, every tool of {targets} would be offered")
            continue
        allowed: dict[str, set[tuple[str, str]]] = {}
        for expression in expressions:
            # One clause per role: the text from one `apiKey.role == "..."` to the next.
            marks = list(ROLE_RULE.finditer(expression))
            for mark, following in zip(marks, marks[1:] + [None]):
                clause = expression[mark.end():following.start() if following else len(expression)]
                allowed.setdefault(mark.group(1), set()).update(TOOL_RULE.findall(clause))
            if not marks:
                problems.append(f"backend {name}: a rule without `apiKey.role` cannot be read by this check")
        for role, pairs in sorted(allowed.items()):
            for target, tool in sorted(pairs):
                if target not in targets:
                    problems.append(f"rule for role {role} names target '{target}', which backend {name} does not declare")
        agent = allowed.get("agent", set())
        for target in targets:
            if not any(t == target for t, _ in agent):
                problems.append(f"target '{target}' of backend {name} has no rule for role agent")
        visible |= {f"{target}_{tool}" for target, tool in agent if target in targets}
    if visible != expected:
        problems.append(f"role agent is allowed {sorted(visible)}, the demo application's agent calls {sorted(expected)}")
    return problems, visible


def check_mcp_tools(docs: list[dict], results: Results, profile: str) -> None:
    found = mcp_tool_problems(docs, agent_tools(AGENT_SOURCE.read_text()))
    if found is None:
        return
    problems, visible = found
    subject = "MCP targets, per-tool rule, the agent's tools"
    if problems:
        results.add("mcp-tools", subject, FAIL, "; ".join(problems)[:300], profile)
    else:
        results.add("mcp-tools", subject, PASS,
                    f"role agent sees exactly {', '.join(sorted(visible))}; every target and rule entry match", profile)


def check_sandbox_egress(docs: list[dict], results: Results, profile: str) -> None:
    """Sandbox HTTP egress goes through the gateway, and nowhere else.

    The NetworkPolicy is the enforcement and the gateway listener is where a refusal becomes
    visible; the two manifests are in different components and must agree on the port and
    on which pods are the gateway.
    """
    policies = [d for d in docs if d["kind"] == "NetworkPolicy" and d["metadata"].get("namespace") == SANDBOX_NAMESPACE]
    if not policies:
        return
    subject, problems = "sandbox NetworkPolicy and the gateway's egress listener", []
    found = [(g, l) for g in docs if g["kind"] == "Gateway" for l in g["spec"].get("listeners", [])
             if l["name"] == EGRESS_LISTENER]
    if len(found) != 1:
        results.add("sandbox-egress", subject, FAIL,
                    f"expected one Gateway listener '{EGRESS_LISTENER}', found {len(found)}", profile)
        return
    gateway, listener = found[0]
    gw_name, gw_ns, port = gateway["metadata"]["name"], gateway["metadata"]["namespace"], listener["port"]
    for policy in policies:
        spec = policy["spec"]
        if spec.get("podSelector") or "Egress" not in spec.get("policyTypes", []):
            problems.append(f"NetworkPolicy/{policy['metadata']['name']} does not restrict egress of every pod")
        for rule in spec.get("egress", []):
            ports = [(p.get("protocol", "TCP"), p.get("port")) for p in rule.get("ports", [])]
            peers = rule.get("to", [])
            ok = ports == [("TCP", port)] and len(peers) == 1 and (
                (peers[0].get("namespaceSelector") or {}).get("matchLabels") == {"kubernetes.io/metadata.name": gw_ns}
                and (peers[0].get("podSelector") or {}).get("matchLabels")
                == {"gateway.networking.k8s.io/gateway-name": gw_name})
            if not ok:
                problems.append(f"NetworkPolicy/{policy['metadata']['name']} allows egress other than to "
                                f"{gw_name}.{gw_ns} pods on TCP {port}")
    if not any(p["spec"].get("egress") for p in policies):
        problems.append(f"no sandbox NetworkPolicy lets sandboxes reach the listener on TCP {port}")
    routes = [d for d in docs if d["kind"] == "HTTPRoute" and any(
        r.get("name") == gw_name and r.get("namespace", d["metadata"].get("namespace")) == gw_ns
        and r.get("sectionName") == EGRESS_LISTENER for r in d["spec"].get("parentRefs", []))]
    direct = {}
    for doc in docs:
        if doc["kind"] != "AgentgatewayPolicy":
            continue
        status = ((doc["spec"].get("traffic") or {}).get("directResponse") or {}).get("status")
        for ref in doc["spec"].get("targetRefs", []):
            if ref["kind"] == "HTTPRoute" and status:
                direct[(doc["metadata"].get("namespace"), ref["name"])] = status
    catch_all, forwarding = [], []
    for route in routes:
        key = (route["metadata"].get("namespace"), route["metadata"]["name"])
        backends = [b for rule in route["spec"].get("rules", []) for b in rule.get("backendRefs", [])]
        if backends:
            forwarding.append(route["metadata"]["name"])
            if not route["spec"].get("hostnames"):
                problems.append(f"HTTPRoute/{key[1]} forwards sandbox traffic without naming a host")
        elif key not in direct:
            problems.append(f"HTTPRoute/{key[1]} has no backend and no direct response")
        elif not route["spec"].get("hostnames"):
            catch_all.append(direct[key])
    if len(catch_all) != 1 or not 400 <= catch_all[0] < 500:
        problems.append(f"the listener needs exactly one catch-all route refused with a 4xx direct response, "
                        f"found {catch_all}")
    if problems:
        results.add("sandbox-egress", subject, FAIL, "; ".join(problems)[:300], profile)
    else:
        results.add("sandbox-egress", subject, PASS,
                    f"sandboxes may reach only {gw_name}.{gw_ns} on TCP {port}; {len(routes)} route(s) on the listener, "
                    f"{len(forwarding)} forwarding; everything else is refused with {catch_all[0]}", profile)


def pod_spec(doc: dict) -> dict | None:
    if doc["kind"] in ("Deployment", "StatefulSet", "DaemonSet", "Job", "ReplicaSet"):
        return ((doc.get("spec") or {}).get("template") or {}).get("spec") or {}
    if doc["kind"] == "Pod":
        return doc.get("spec") or {}
    return None


def tolerates(spec: dict, taint: dict) -> bool:
    """Whether a pod spec tolerates a taint, by the rules of the Kubernetes scheduler."""
    for tol in spec.get("tolerations") or []:
        if tol.get("effect") and tol["effect"] != taint["effect"]:
            continue
        if tol.get("operator", "Equal") == "Exists":
            if not tol.get("key") or tol["key"] == taint["key"]:
                return True
        elif tol.get("key") == taint["key"] and tol.get("value", "") == taint.get("value", ""):
            return True
    return False


def check_demo_limits(definition: dict, docs: list[dict], results: Results, profile: str) -> None:
    want = definition.get("demo_concurrency")
    if want is None:
        return
    found = [d for d in docs if d["kind"] == "ConfigMap" and d["metadata"]["name"] == "demo-limits"]
    subject = "ConfigMap demo-limits"
    if len(found) != 1:
        results.add("demo-limits", subject, FAIL, f"expected one ConfigMap demo-limits, found {len(found)}", profile)
        return
    got = (found[0].get("data") or {}).get("max_concurrent_jobs")
    if got != str(want):
        results.add("demo-limits", subject, FAIL,
                    f"max_concurrent_jobs is {got!r}, the profile declares demo_concurrency {want}", profile)
    else:
        results.add("demo-limits", subject, PASS, f"max_concurrent_jobs = {want}, as the profile declares", profile)


def check_gpu_node(definition: dict, docs: list[dict], results: Results, profile: str) -> None:
    """A taint keeps workloads off the GPU node that a chart gives no node selector for."""
    node = definition.get("gpu_node")
    if not node:
        return
    selector, taint = node["selector"], node["taint"]
    problems, on_node, everywhere = [], [], []
    index = {}
    for doc in docs:
        spec = pod_spec(doc)
        if spec is None:
            continue
        name = f"{doc['kind']}/{doc['metadata'].get('namespace')}/{doc['metadata']['name']}"
        index[name] = spec
        selects = all((spec.get("nodeSelector") or {}).get(k) == v for k, v in selector.items())
        if selects:
            on_node.append(name)
            if not tolerates(spec, taint):
                problems.append(f"{name} selects the GPU node but does not tolerate its taint")
        elif doc["kind"] == "DaemonSet" and tolerates(spec, taint):
            everywhere.append(doc["metadata"]["name"])
    for name in node.get("must_not_run", []):
        spec = index.get(name)
        if spec is None:
            problems.append(f"{name} is not rendered")
        elif tolerates(spec, taint):
            problems.append(f"{name} tolerates the GPU node's taint")
        elif all((spec.get("nodeSelector") or {}).get(k) == v for k, v in selector.items()):
            problems.append(f"{name} selects the GPU node")
    subject = f"taint {taint['key']}={taint.get('value', '')}:{taint['effect']} on the GPU node"
    if problems:
        results.add("gpu-node", subject, FAIL, "; ".join(problems)[:300], profile)
    else:
        results.add("gpu-node", subject, PASS,
                    f"{len(on_node)} workload(s) select the node and tolerate it; kept off: "
                    f"{', '.join(n.split('/')[-1] for n in node.get('must_not_run', []))}; "
                    f"other DaemonSets that tolerate it and may run there: {', '.join(sorted(everywhere)) or 'none'}", profile)


def deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for key, value in over.items():
        out[key] = deep_merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def deep_diff(a, b, path: str = "") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for key in sorted(set(a) | set(b)):
            if key not in a:
                out.append(f"{path}{key} only in the CLI's values")
            elif key not in b:
                out.append(f"{path}{key} only in the repository's values")
            else:
                out += deep_diff(a[key], b[key], f"{path}{key}.")
        return out
    return [] if a == b else [f"{path.rstrip('.')} differs"]


HELM_COMMAND = re.compile(r"^helm upgrade --install (\S+) (\S+) --version (\S+) --namespace (\S+) ")


def check_kagent_install(definition: dict, steps: list[dict], versions: dict, tools: dict, out_dir: Path,
                         results: Results, profile: str) -> None:
    """What `kagent install` would apply is what the profile's chart steps render."""
    spec = definition.get("kagent_install")
    if not spec:
        return
    config_path = ROOT / spec["config"]
    install = (yaml.safe_load(config_path.read_text()) or {}).get("install") or {}
    by_id = {s["id"]: s for s in steps}
    problems = []

    def chart_spec(step: dict) -> dict:
        comp = versions["components"][step["component"]]
        return comp["extra_charts"][step["chart"]] if step.get("chart") else comp["chart"]

    def files(section: str) -> list[str]:
        return [os.path.relpath((config_path.parent / f).resolve(), ROOT)
                for f in (install.get(section) or {}).get("valuesFiles", [])]

    # The CLI gives each CRD chart the values files of its main chart, and the node agent's
    # chart the substrate values files, then its own.
    given = {"kagent": files("kagent"), "substrate": files("substrate"),
             "kagent-crds": files("kagent"), "substrate-crds": files("substrate"),
             "substrate-podcert": files("podCertificate"),
             "substrate-atelet": files("substrate") + files("atelet")}
    for release in spec["releases"]:
        if release not in by_id:
            problems.append(f"no profile step '{release}'")
        elif release in given and given[release] != by_id[release].get("values", []):
            problems.append(f"{release}: the CLI is given {given[release]}, the step renders {by_id[release].get('values', [])}")
    for section, release in (("kagent", "kagent"), ("substrate", "substrate")):
        want = chart_spec(by_id[release]) if release in by_id else {}
        got = install.get(section) or {}
        if want and (got.get("repository", "").rstrip("/") + "/" + release != want["oci"] or str(got.get("version")) != want["version"]):
            problems.append(f"{section}: the configuration names {got.get('repository')} {got.get('version')}, pinned {want['oci']} {want['version']}")
    subject = f"{spec['config']} against the profile's steps"
    if problems:
        results.add("kagent-install", subject, FAIL, "; ".join(problems)[:300], profile)
    else:
        results.add("kagent-install", subject, PASS,
                    f"{len(spec['releases'])} releases; values files and chart pins agree", profile)

    subject = "kagent install --dry-run against the rendered steps"
    cli = tools.get("kagent")
    if not cli:
        results.add("kagent-install", subject, SKIP, "kagent CLI not available (hack/fetch-kagent.sh failed)", profile)
        return
    export = out_dir / "kagent-install" / profile
    shutil.rmtree(export, ignore_errors=True)
    export.parent.mkdir(parents=True, exist_ok=True)
    proc = None
    for attempt in range(3):
        shutil.rmtree(export, ignore_errors=True)
        try:
            proc = run([cli, "install", "--dry-run", "--output-dir", str(export), "--config", str(config_path)],
                       env={**os.environ, "OPENAI_API_KEY": "placeholder"}, timeout=300)
        except subprocess.TimeoutExpired:
            proc = None
            continue
        if proc.returncode == 0:
            break
        time.sleep(3 * (attempt + 1))
    if proc is None or proc.returncode != 0:
        detail = (proc.stderr.strip().splitlines() or ["failed"])[-1] if proc else "timed out"
        results.add("kagent-install", subject, FAIL, detail[:240], profile)
        return
    commands = [m.groups() for m in map(HELM_COMMAND.match, (export / "install.sh").read_text().splitlines()) if m]
    if [c[0] for c in commands] != spec["releases"]:
        problems.append(f"the CLI installs {[c[0] for c in commands]}, the profile lists {spec['releases']}")
    for release, chart, version, namespace in commands:
        step = by_id.get(release)
        if not step:
            continue
        want = chart_spec(step)
        if (chart, version, namespace) != (want["oci"], want["version"], step["namespace"]):
            problems.append(f"{release}: the CLI applies {chart} {version} in {namespace}, the step "
                            f"{want['oci']} {want['version']} in {step['namespace']}")
        merged: dict = {}
        for values in step.get("values", []):
            merged = deep_merge(merged, yaml.safe_load((ROOT / values).read_text()) or {})
        theirs = yaml.safe_load((export / "values" / f"{release}.yaml").read_text()) or {}
        diff = [d for d in deep_diff(merged, theirs) if d != "providers.openAI.apiKey only in the CLI's values"]
        if diff:
            problems.append(f"{release} values: " + ", ".join(diff[:4]))
    if problems:
        results.add("kagent-install", subject, FAIL, "; ".join(problems)[:300], profile)
    else:
        results.add("kagent-install", subject, PASS,
                    f"the CLI would apply the same {len(commands)} charts, versions and namespaces in the same order, "
                    "with the values the steps render (the API key placeholder aside)", profile)


def process_profile(profile: str, runtime: str | None, tracing: str, label: str, versions: dict, fetcher: Fetcher,
                    out_dir: Path, tools: dict, results: Results, images: dict[str, set[str]]) -> None:
    """Walk one profile for one sandbox runtime and tracing setting. `label` is what the table shows."""
    kube_version = versions["kubernetes_version"]
    definition = yaml.safe_load((ROOT / "profiles" / profile / "profile.yaml").read_text())
    rendered_dir = out_dir / "rendered" / label
    shutil.rmtree(rendered_dir, ignore_errors=True)
    rendered_dir.mkdir(parents=True)
    crds = CRDIndex(out_dir / "crd-schemas" / label)
    namespaces: dict[str, str] = {}        # namespace -> id of the step that creates it
    runtime_classes: dict[str, str] = {}   # RuntimeClass -> id of the step that creates it
    profile = label                        # result rows are attributed to the variant
    all_docs: list[dict] = []
    unbuilt: set[str] = set()

    for step in steps_for(definition, runtime, tracing):
        unbuilt.update(step.get("unbuilt", []))
        sid = step["id"]
        rendered: str | None = None
        subject = sid

        if "crds" in step:
            entry = versions["crds"][step["crds"]]
            subject = f"{sid} ({step['crds']} {entry['version']})"
            try:
                rendered = "\n---\n".join(fetcher.manifest(u).read_text() for u in entry["manifests"])
                results.add("fetch", subject, PASS, f"{len(entry['manifests'])} official manifest(s) downloaded", profile)
            except Exception as exc:
                results.add("fetch", subject, FAIL, str(exc)[:200], profile)
                continue

        elif "manifests" in step:
            subject = f"{sid} (repo manifests)"
            rendered = "\n---\n".join((ROOT / m).read_text() for m in step["manifests"])

        else:
            comp = versions["components"][step["component"]]
            # Images the component uses that no chart renders (see versions.yaml).
            images.setdefault(f"profile:{profile}", set()).update(comp.get("images", []))
            spec = comp["extra_charts"][step["chart"]] if step.get("chart") else comp["chart"]
            chart_ref = spec.get("oci") or spec.get("name") or spec.get("path")
            subject = f"{sid} ({chart_ref.rsplit('/', 1)[-1]} {spec['version']})"
            try:
                chart_dir = fetcher.chart(spec)
                results.add("fetch", subject, PASS, "chart fetched at the pinned version", profile)
            except Exception as exc:
                results.add("fetch", subject, FAIL, str(exc)[:200], profile)
                continue

            constraints = chart_kube_versions(chart_dir)
            if not constraints:
                results.add("kube-version", subject, SKIP, "chart declares no kubeVersion constraint", profile)
            else:
                problems, shown = [], []
                for name, constraint in constraints:
                    shown.append(f"{name} '{constraint}'")
                    try:
                        if not constraint_ok(constraint, kube_version):
                            problems.append(f"{name} '{constraint}' rejects {kube_version}")
                    except ValueError as exc:
                        problems.append(str(exc))
                if problems:
                    results.add("kube-version", subject, FAIL, "; ".join(problems)[:240], profile)
                else:
                    results.add("kube-version", subject, PASS,
                                f"{kube_version} satisfies " + ", ".join(dict.fromkeys(shown)), profile)

            cmd = ["helm", "template", step["release"], str(chart_dir), "--namespace", step["namespace"],
                   "--kube-version", kube_version, "--include-crds"]
            for api in crds.api_versions():
                cmd += ["--api-versions", api]
            for values in step.get("values", []):
                cmd += ["-f", str(ROOT / values)]
            proc = run(cmd)
            if proc.returncode != 0:
                results.add("render", subject, FAIL, proc.stderr.strip().splitlines()[-1][:240], profile)
                continue
            rendered = proc.stdout
            results.add("render", subject, PASS,
                        "helm template ok with " + (", ".join(step.get("values", [])) or "chart defaults"), profile)

        docs = load_docs(rendered)
        for doc in docs:
            # A chart may leave metadata.namespace to `helm install --namespace`. The
            # per-variant checks need it; cluster-scoped kinds just carry an unused value.
            scoped = dict(doc)
            if "component" in step and not (doc.get("metadata") or {}).get("namespace"):
                scoped["metadata"] = {**(doc.get("metadata") or {}), "namespace": step["namespace"]}
            all_docs.append(scoped)
        target = rendered_dir / f"{sid}.yaml"
        target.write_text(rendered)
        crds.add(docs, sid)
        collect_images(docs, images.setdefault("rendered", set()))
        collect_images(docs, images.setdefault(f"profile:{profile}", set()))

        status, detail = kubeconform(tools["kubeconform"], target, docs, kube_version, crds.schema_dir,
                                     out_dir / "cache" / "schemas")
        results.add("schema", subject, status, detail, profile)

        check_namespaces(step, docs, namespaces, results, subject, profile)
        check_sandbox_runtime(runtime, docs, runtime_classes, results, subject, profile)
        for doc in docs:
            if doc["kind"] == "RuntimeClass":
                runtime_classes.setdefault(doc["metadata"]["name"], step["id"])

        used, missing = {}, []
        for doc in docs:
            group, _, version = doc["apiVersion"].rpartition("/")
            if is_builtin_group(group) or doc["kind"] == "CustomResourceDefinition":
                continue
            key = (group, doc["kind"])
            used[f"{doc['kind']}.{group}/{version}"] = crds.origin.get(key, "?")
            served = crds.served.get(key)
            if served is None:
                missing.append(f"{doc['kind']}.{group}: no CRD installed by this or an earlier step")
            elif version not in served:
                missing.append(f"{doc['kind']}.{group}/{version}: CRD from step '{crds.origin[key]}' "
                               f"serves {sorted(served)}")
        if missing:
            results.add("crd-versions", subject, FAIL, "; ".join(dict.fromkeys(missing))[:260], profile)
        elif used:
            results.add("crd-versions", subject, PASS,
                        ", ".join(f"{k} <- {v}" for k, v in sorted(used.items()))[:260], profile)

    check_gateway_refs(all_docs, unbuilt, results, profile)
    check_mcp_tools(all_docs, results, profile)
    check_tracing(tracing, all_docs, results, profile)
    check_sandbox_egress(all_docs, results, profile)
    check_demo_limits(definition, all_docs, results, profile)
    check_gpu_node(definition, all_docs, results, profile)
    check_kagent_install(definition, steps_for(definition, runtime, tracing), versions, tools, out_dir, results, profile)


def check_namespaces(step: dict, docs: list[dict], known: dict[str, str], results: Results,
                     subject: str, profile: str) -> None:
    """Namespaces must exist before they are used, and a chart must not re-create one.

    A namespace that only a running component uses (OpenSandbox creates sandbox pods in the
    namespace named in its config file) is invisible in rendered manifests; the profile step
    declares it as `runtime_namespaces` and it is checked like the others.

    Limits: a resource without metadata.namespace in a hand-written manifest is not checked
    (the test cannot tell a cluster-scoped kind from one that would land in `default`);
    objects created at deploy time outside the profile (Secrets) are not seen at all; and an
    undeclared runtime namespace cannot be discovered.
    """
    is_chart = "component" in step
    created_here = {d["metadata"]["name"] for d in docs if d["kind"] == "Namespace" and d["apiVersion"] == "v1"}
    problems = []
    if is_chart:
        for name in sorted(created_here & set(known)):
            problems.append(f"chart renders Namespace '{name}', which step '{known[name]}' already created; "
                            "Helm cannot adopt a namespace it did not create")
    for name in created_here:
        known.setdefault(name, step["id"])
    needed: dict[str, int] = {}
    if is_chart:
        needed[step["namespace"]] = 0
    for doc in docs:
        ns = (doc.get("metadata") or {}).get("namespace") or (step["namespace"] if is_chart else None)
        if ns and doc["kind"] not in ("Namespace", "CustomResourceDefinition"):
            needed[ns] = needed.get(ns, 0) + 1
    runtime = set(step.get("runtime_namespaces", []))
    for ns in runtime:
        needed.setdefault(ns, 0)
    for ns in sorted(needed):
        if ns not in known and ns not in BUILTIN_NAMESPACES:
            what = (f"{needed[ns]} resource(s) in namespace" if needed[ns]
                    else "runtime namespace" if ns in runtime else "release namespace")
            problems.append(f"{what} '{ns}', which no step up to this one creates")
    if problems:
        results.add("namespace", subject, FAIL, "; ".join(problems)[:300], profile)
    elif needed or created_here:
        parts = [f"{ns} <- {known.get(ns, 'built in')}" for ns in sorted(needed)]
        if created_here:
            parts.append("creates " + ", ".join(sorted(created_here)))
        results.add("namespace", subject, PASS, "; ".join(parts)[:260], profile)


def check_declared_ranges(versions: dict, results: Results) -> None:
    kube = parse_version(versions["kubernetes_version"])[:2]
    for item in versions.get("declared_kubernetes_support", []):
        lo = parse_version(item["min"])[:2] if item.get("min") else None
        hi = parse_version(item["max"])[:2] if item.get("max") else None
        declared = f"{item.get('min', '*')} - {item.get('max', '*')}"
        subject = f"{item['component']} documents Kubernetes {declared}"
        inside = (lo is None or kube >= lo) and (hi is None or kube <= hi)
        if inside:
            results.add("k8s-range", subject, PASS, f"{kube[0]}.{kube[1]} is inside the documented range")
        elif item.get("accepted_gap"):
            results.add("k8s-range", subject, SKIP,
                        f"{kube[0]}.{kube[1]} is OUTSIDE the documented range; accepted gap, not proven: "
                        + " ".join(str(item["accepted_gap"]).split())[:170])
        else:
            results.add("k8s-range", subject, FAIL, f"{kube[0]}.{kube[1]} is outside the documented range")


def check_sources(versions: dict, results: Results) -> None:
    for item in versions.get("source_checks", []):
        subject = item["id"]
        try:
            text = http_get(item["url"]).decode()
        except Exception as exc:
            results.add("source", subject, FAIL, f"cannot read {item['url']}: {exc}"[:220])
            continue
        if "go_module" in item:
            m = re.search(rf"^\s*{re.escape(item['go_module'])}\s+(\S+)", text, re.M)
        else:
            m = re.search(item["regex"], text, re.M)
        found = m.group(1).strip('"') if m else None
        if found == item["expect"]:
            results.add("source", subject, PASS, f"{item['describe']}: {found}")
        else:
            results.add("source", subject, FAIL, f"{item['describe']}: expected {item['expect']}, found {found}")


def check_images(versions: dict, images: dict[str, set[str]], results: Results, offline: bool) -> None:
    listed, unpublished = set(), set()
    for comp in versions["components"].values():
        listed.update(comp.get("images", []))
        unpublished.update(comp.get("images_unpublished", []))
    for ref in sorted(listed | images.get("rendered", set())):
        if ref in unpublished:
            results.add("image", ref, SKIP, "not published upstream; built at bootstrap (see versions.yaml)")
        elif offline:
            results.add("image", ref, SKIP, "--skip-images given")
        else:
            status, detail = image_exists(ref)
            results.add("image", ref, status, detail)


_PLATFORM_CACHE: dict[str, tuple[set[str] | None, str]] = {}


def check_image_platforms(variants: list[tuple[str, str]], versions: dict, images: dict[str, set[str]],
                          results: Results, offline: bool) -> None:
    """For profiles that declare a platform, every image they render must be published for it."""
    unpublished = {ref for comp in versions["components"].values() for ref in comp.get("images_unpublished", [])}
    for base, profile in variants:
        definition = yaml.safe_load((ROOT / "profiles" / base / "profile.yaml").read_text())
        platform = definition.get("platform")
        if not platform:
            continue
        for ref in sorted(images.get(f"profile:{profile}", set())):
            subject = f"{ref} for {platform}"
            if ref in unpublished:
                results.add("image-arch", subject, SKIP, "not published upstream; built at bootstrap on the node", profile)
            elif offline:
                results.add("image-arch", subject, SKIP, "--skip-images given", profile)
            else:
                # One registry lookup per image, however many profile variants use it.
                if ref not in _PLATFORM_CACHE:
                    _PLATFORM_CACHE[ref] = image_platforms(ref)
                found, reason = _PLATFORM_CACHE[ref]
                if found is None:
                    results.add("image-arch", subject, SKIP, reason, profile)
                elif platform in found:
                    results.add("image-arch", subject, PASS, f"published for {platform}", profile)
                else:
                    results.add("image-arch", subject, FAIL,
                                f"not published for {platform}; found {', '.join(sorted(found)) or 'none'}", profile)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--profile", choices=PROFILES + ["all"], default="all")
    parser.add_argument("--out", default=str(ROOT / ".out" / "virtual-test"))
    parser.add_argument("--kubeconform", default=shutil.which("kubeconform") or "kubeconform")
    parser.add_argument("--kagent", default="", help="path of the kagent CLI (hack/fetch-kagent.sh)")
    parser.add_argument("--skip-images", action="store_true", help="do not query container registries")
    parser.add_argument("--report", help="also write the result table to this file")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    versions = yaml.safe_load((ROOT / "versions.yaml").read_text())
    for tool in ("helm", args.kubeconform):
        if not shutil.which(tool):
            print(f"error: required tool not found: {tool}", file=sys.stderr)
            return 2
    helm_version = run(["helm", "version", "--short"]).stdout.strip()
    kc_version = run([args.kubeconform, "-v"]).stdout.strip()

    results = Results()
    images: dict[str, set[str]] = {}
    fetcher = Fetcher(out_dir / "cache")
    profiles = PROFILES if args.profile == "all" else [args.profile]
    variants = [(profile, label, runtime, tracing) for profile in profiles
                for label, runtime, tracing in profile_variants(profile)]
    results.labels = [label for _, label, _, _ in variants]
    for profile, label, runtime, tracing in variants:
        process_profile(profile, runtime, tracing, label, versions, fetcher, out_dir,
                        {"kubeconform": args.kubeconform, "kagent": args.kagent}, results, images)
    check_runtime_variants(results)
    check_declared_ranges(versions, results)
    check_sources(versions, results)
    check_images(versions, images, results, args.skip_images)
    check_image_platforms([(profile, label) for profile, label, _, _ in variants], versions, images, results,
                          args.skip_images)

    counts = results.counts()
    lines = [
        "Agentic Infra Lab - virtual test (no cluster, no credentials; network only to fetch charts, schemas, registry metadata)",
        f"Kubernetes {versions['kubernetes_version']} (K3s {versions['infrastructure']['k3s']['version']}); "
        f"helm {helm_version}; kubeconform {kc_version}; profiles: {', '.join(profiles)}",
        "Each profile is checked once per sandbox runtime it offers; '<profile>+<runtime>' is a non-default runtime, "
        "'<profile>+tracing' the default runtime with tracing switched on where it is off by default.",
        "",
        results.render(),
        "",
        f"Summary: {counts[PASS]} passed, {counts[FAIL]} failed, {counts[SKIP]} skipped "
        f"({len(results.rows)} checks)",
        "Not covered by this test: GPU, NVIDIA driver, KVM, Kata boot, real scheduling, "
        "runtime behaviour, performance, and anything that runs outside the cluster (the local profile's "
        "native model server, external APIs).",
    ]
    text = "\n".join(lines)
    print(text)
    if args.report:
        Path(args.report).write_text(text + "\n")
    return 1 if counts[FAIL] else 0


if __name__ == "__main__":
    sys.exit(main())
