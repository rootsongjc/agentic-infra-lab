#!/usr/bin/env python3
"""Is the Mac that hosts the Local demo fit to run it? Run on that Mac. Read-only.

    hack/host_check.py [--machine ail-local] [--kubeconfig .out/local/kubeconfig]

One line per check (PASS, WARN, FAIL) and exit status 1 when any is FAIL: then the show
does not start (docs/runbook.md, "A Mac with nothing else on it"). What it looks at is
what stalled the demo on 2026-11-30, when the cluster died beside two other stacks in
the same OrbStack while the Mac was short of memory:

  mac memory     `memory_pressure`: the system-wide free percentage, and the swap in use
                 (a warning only)
  mac load       the one-minute load average against the number of processors
  orbstack       machines other than the demo's that are running
  containers     containers running in OrbStack's Docker (other projects' stacks)
  vm memory      MemAvailable and the load inside the demo's machine: the primary signal
  cluster api    the Kubernetes API's /readyz, answered within 5 s

What decides is the demo's own machine, not the Mac (owner decision, 2026-11-30, after
the rehearsal of that evening). The Mac's free percentage did not tell a healthy evening
from the morning of the stall: 19 to 28 % all evening with every job normal, 17 to 19 %
when the cluster died. The machine's available memory did: 6160 to 6470 MB all evening,
about 5000 on the healthy morning, about 580 when it died.

Thresholds, from the environment:
  AIL_MIN_VM_AVAILABLE_MB    default 1500: below it `vm memory` is FAIL. Nothing between
                             580 (dead) and 5000 (healthy) was ever observed, so this
                             line is a choice inside that gap, not a measured limit.
  AIL_WARN_VM_AVAILABLE_MB   default 3000: below it `vm memory` is WARN. Half of what the
                             machine had on a healthy evening: a state not yet seen.
  AIL_MIN_MAC_FREE_PERCENT   default 15: below it `mac memory` is WARN, never FAIL. Under
                             the lowest figure of a working evening (19 %).
  AIL_ALLOW_NEIGHBOURS=1     other machines and containers are a warning, not a failure
                             (for development; never for the show).

`--state <file>` is for a check that repeats (`make demo`, once a minute): it prints only
when the verdict changes. NO-GO is said at once, with the names of the checks that fail,
and again only when those names change, not when their figures do; "fit again" is said
after CLEAN_ROUNDS rounds without a failure in a row. So a figure that hovers at a
threshold gives one line, not one a minute.
It starts, stops and changes nothing.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

Result = tuple[str, str, str]   # level, name, text


def run(*command: str, timeout: float = 10.0) -> str | None:
    """The command's output, or None when it is missing, fails or takes too long."""
    if not shutil.which(command[0]):
        return None
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except (subprocess.SubprocessError, OSError):
        return None
    return done.stdout if done.returncode == 0 else None


def check(run=run, machine: str = "ail-local", kubeconfig: str = "", env: dict | None = None,
          load: float | None = None, cpus: int | None = None) -> list[Result]:
    env = os.environ if env is None else env
    min_free = int(env.get("AIL_MIN_MAC_FREE_PERCENT") or 15)
    min_vm = int(env.get("AIL_MIN_VM_AVAILABLE_MB") or 1500)
    warn_vm = max(min_vm, int(env.get("AIL_WARN_VM_AVAILABLE_MB") or 3000))
    neighbour = "WARN" if env.get("AIL_ALLOW_NEIGHBOURS") == "1" else "FAIL"
    out: list[Result] = []

    pressure = run("memory_pressure")
    found = re.search(r"free percentage:\s*(\d+)%", pressure or "")
    swap = re.search(r"used = ([\d.]+)M", run("sysctl", "-n", "vm.swapusage") or "")
    swap_text = f"; swap in use {float(swap.group(1)) / 1024:.1f} GB" if swap else ""
    if not found:
        out.append(("WARN", "mac memory", "memory_pressure gave no figure" + swap_text))
    else:
        free = int(found.group(1))
        # A warning, never a failure: this figure was 19 to 28 % on an evening when every
        # job ran, and 17 to 19 % when the cluster died. The machine's own memory decides.
        out.append(("WARN" if free < min_free else "PASS", "mac memory",
                    f"{free} % free" + (f", below {min_free} %: look at vm memory, which decides" if free < min_free
                                        else f" (a warning below {min_free} %)") + swap_text))

    load = os.getloadavg()[0] if load is None else load
    cpus = (os.cpu_count() or 1) if cpus is None else cpus
    out.append(("WARN" if load > cpus else "PASS", "mac load",
                f"load {load:.1f} on {cpus} processors" + (": something else is working this Mac hard" if load > cpus else "")))

    listed = run("orb", "list")
    if listed is None:
        out.append(("WARN", "orbstack", "orb list gave no answer"))
    else:
        rows = [line.split() for line in listed.splitlines() if line.split()]
        others = [row[0] for row in rows if row[0] != machine and len(row) > 1 and row[1] == "running"]
        mine = next((row[1] for row in rows if row[0] == machine), None)
        if mine != "running":
            out.append(("FAIL", "orbstack", f"the demo's machine {machine} is {mine or 'not there'}"))
        elif others:
            out.append((neighbour, "orbstack", f"{len(others)} other machine(s) running beside {machine}: {', '.join(others[:5])}. Stop them: orb stop <name>"))
        else:
            out.append(("PASS", "orbstack", f"{machine} is the only machine running"))

    containers = run("docker", "ps", "--format", "{{.Names}}")
    if containers is None:
        out.append(("WARN", "containers", "docker ps gave no answer: cannot tell what else runs in OrbStack"))
    else:
        names = containers.split()
        out.append((neighbour, "containers", f"{len(names)} container(s) running in OrbStack beside the demo ({', '.join(names[:4])}"
                    f"{', ...' if len(names) > 4 else ''}). Stop them: docker stop $(docker ps -q)") if names
                   else ("PASS", "containers", "no other container is running in OrbStack"))

    inside = run("orb", "-m", machine, "sh", "-c", "cat /proc/meminfo /proc/loadavg; nproc")
    available = re.search(r"MemAvailable:\s*(\d+) kB", inside or "")
    if not available:
        out.append(("FAIL", "vm memory", f"no answer from inside {machine} within 10 s"))
    else:
        megabytes = int(available.group(1)) // 1024
        tail = inside.strip().splitlines()
        vm_cpus, vm_load = int(tail[-1]), float(tail[-2].split()[0])
        bad = megabytes < min_vm or vm_load > 2 * vm_cpus
        low = megabytes < warn_vm
        why = (f", below the {min_vm} MB the show needs" if megabytes < min_vm
               else f", below {warn_vm} MB: less than on any evening it worked" if low else "") + \
              (f"; load {vm_load:.0f} on {vm_cpus} processors: the machine is thrashing" if vm_load > 2 * vm_cpus else f"; load {vm_load:.1f}")
        out.append(("FAIL" if bad else "WARN" if low else "PASS", "vm memory", f"{megabytes} MB available in {machine}{why}"))

    if kubeconfig:
        ready = run("kubectl", "--kubeconfig", kubeconfig, "get", "--raw", "/readyz", "--request-timeout=5s", timeout=8.0)
        out.append(("PASS", "cluster api", "the Kubernetes API answers") if (ready or "").strip() == "ok"
                   else ("FAIL", "cluster api", "the Kubernetes API did not answer /readyz within 5 s"))
    return out


CLEAN_ROUNDS = 3   # rounds without a failure before a repeating check says "fit again"


def transition(state: dict, results: list[Result]) -> tuple[dict, list[str]]:
    """One round of a repeating check: the new state, and the lines to print (mostly none).
    `state` is {"failing": [names], "clean": rounds without a failure since the last NO-GO}."""
    failing = [name for level, name, _ in results if level == "FAIL"]
    was = state.get("failing") or []
    if failing:
        lines = [] if failing == was else \
            ["NO-GO: " + ", ".join(failing)] + [f"{level:<5} {name:<22} {text}" for level, name, text in results if level == "FAIL"]
        return {"failing": failing, "clean": 0}, lines
    if not was:
        return {"failing": [], "clean": 0}, []
    clean = int(state.get("clean") or 0) + 1
    if clean < CLEAN_ROUNDS:
        return {"failing": was, "clean": clean}, []
    return {"failing": [], "clean": 0}, [f"GO: fit again ({CLEAN_ROUNDS} checks in a row without a failure)"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--machine", default="ail-local")
    parser.add_argument("--kubeconfig", default="")
    parser.add_argument("--failures-only", action="store_true", help="print only what is FAIL")
    parser.add_argument("--state", default="", help="a file that remembers the last verdict: print only when it changes")
    args = parser.parse_args()
    results = check(machine=args.machine, kubeconfig=args.kubeconfig)
    if args.state:
        try:
            with open(args.state) as kept:
                state = json.load(kept)
        except (OSError, ValueError):
            state = {}
        state, lines = transition(state if isinstance(state, dict) else {}, results)
        with open(args.state, "w") as kept:
            json.dump(state, kept)
        print("\n".join(lines), end="\n" if lines else "")
        return 1 if state["failing"] else 0
    for level, name, text in results:
        if level == "FAIL" or not args.failures_only:
            print(f"{level:<5} {name:<22} {text}")
    return 1 if any(level == "FAIL" for level, _, _ in results) else 0


if __name__ == "__main__":
    sys.exit(main())
