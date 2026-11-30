"""hack/host_check.py: the show does not start on a Mac that is short of memory or shared with other stacks."""
import importlib.util
import pathlib

spec = importlib.util.spec_from_file_location("host_check", pathlib.Path(__file__).parents[3] / "hack" / "host_check.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

MEMINFO = "MemTotal: 10243072 kB\nMemAvailable: {kb} kB\n{load} 1.0 1.0 3/900 77\n10\n"


def host(free=31, orb="ail-local running ubuntu noble arm64\n", docker="", vm_kb=5_000_000, vm_load=1.2, ready="ok"):
    def run(*command, timeout=10.0):
        if command[0] == "memory_pressure":
            return f"System-wide memory free percentage: {free}%\n"
        if command[:2] == ("sysctl", "-n"):
            return "total = 27648.00M  used = 26340.62M  free = 1307.38M  (encrypted)"
        if command[:2] == ("orb", "list"):
            return orb
        if command[0] == "docker":
            return docker
        if command[:2] == ("orb", "-m"):
            return None if vm_kb is None else MEMINFO.format(kb=vm_kb, load=vm_load)
        if command[0] == "kubectl":
            return ready
    return {name: (level, text) for level, name, text in tool.check(run=run, kubeconfig="kc", env={}, load=3.0, cpus=10)}


def test_a_quiet_mac_passes_and_what_stalled_the_demo_fails():
    assert {level for level, _ in host().values()} == {"PASS"}
    # 2026-11-30: two other stacks in the same OrbStack, 580 MB left in the machine, load 165, the API silent.
    stalled = host(free=18, docker="supabase_db_x\nsupabase_studio_x\n", vm_kb=580 * 1024, vm_load=165.0, ready=None,
                   orb="ail-local running ubuntu noble arm64\nother stopped ubuntu noble arm64\n")
    assert [name for name, (level, _) in stalled.items() if level == "FAIL"] == ["containers", "vm memory", "cluster api"]
    assert stalled["mac memory"][0] == "PASS" and "2 container(s)" in stalled["containers"][1]   # 18 % is above the Mac's line
    assert "580 MB available" in stalled["vm memory"][1] and "thrashing" in stalled["vm memory"][1]
    assert stalled["orbstack"][0] == "PASS"            # a stopped machine is no neighbour
    assert host(orb="ail-local running u n a\nbuild running u n a\n")["orbstack"][0] == "FAIL"
    assert host(orb="ail-local stopping u n a\n")["orbstack"] == ("FAIL", "the demo's machine ail-local is stopping")
    assert host(vm_kb=None)["vm memory"][0] == "FAIL"   # the machine does not answer at all


def test_neighbours_can_be_allowed_for_development_only_as_a_warning():
    def run(*command, timeout=10.0):
        return {"docker": "other\n", "memory_pressure": "free percentage: 40%"}.get(command[0], "ail-local running\nbuild running\n" if command[:2] == ("orb", "list") else None)
    levels = {name: level for level, name, _ in tool.check(run=run, env={"AIL_ALLOW_NEIGHBOURS": "1"}, load=1.0, cpus=10)}
    assert levels["containers"] == "WARN" and levels["orbstack"] == "WARN"


def test_the_machine_decides_and_the_mac_only_warns():
    # The rehearsal of 2026-11-30: the Mac at 19 to 28 % free, the machine at 6160 to 6470 MB, every job normal.
    evening = host(free=19, vm_kb=6160 * 1024)
    assert {level for level, _ in evening.values()} == {"PASS"}
    low_mac = host(free=14)
    assert low_mac["mac memory"][0] == "WARN" and "below 15 %" in low_mac["mac memory"][1]
    assert not [name for name, (level, _) in low_mac.items() if level == "FAIL"]     # never NO-GO by itself
    assert host(vm_kb=2999 * 1024)["vm memory"][0] == "WARN" and host(vm_kb=3000 * 1024)["vm memory"][0] == "PASS"
    assert host(vm_kb=1499 * 1024)["vm memory"][0] == "FAIL" and host(vm_kb=1500 * 1024)["vm memory"][0] == "WARN"


def test_a_check_that_repeats_speaks_when_the_verdict_changes_and_does_not_flap():
    fine = [("PASS", "vm memory", "6200 MB"), ("WARN", "mac memory", "14 % free")]
    def short(megabytes):
        return [("FAIL", "vm memory", f"{megabytes} MB available"), ("PASS", "cluster api", "ok")]
    state, said = {}, []
    for results in (fine, fine, short(1400), short(1300), fine, short(1450), fine, fine, short(1200), fine, fine, fine, fine):
        state, lines = tool.transition(state, results)
        said.append(lines[0] if lines else "")
    # Nothing while it is fit (a warning is not said); NO-GO at once; silent while the figure
    # moves or dips back for a round or two; "fit again" only after three clean rounds.
    assert said == ["", "", "NO-GO: vm memory", "", "", "", "", "", "", "", "", said[11], ""]
    assert said[11].startswith("GO: fit again") and state == {"failing": [], "clean": 0}
    # While it is NO-GO, another check failing as well is said; the first line names them, the rest are their lines.
    state, lines = tool.transition({"failing": ["vm memory"], "clean": 2}, short(900) + [("FAIL", "cluster api", "silent")])
    assert lines[0] == "NO-GO: vm memory, cluster api" and len(lines) == 3 and state["clean"] == 0
