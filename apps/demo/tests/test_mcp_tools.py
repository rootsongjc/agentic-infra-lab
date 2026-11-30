"""hack/virtual_test.py, `mcp-tools`: the gateway offers the agent exactly the tools it calls."""
import copy
import importlib.util
import pathlib

import yaml

ROOT = pathlib.Path(__file__).parents[3]
spec = importlib.util.spec_from_file_location("virtual_test", ROOT / "hack" / "virtual_test.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)

DOCS = list(yaml.safe_load_all((ROOT / "components" / "agentgateway" / "manifests" / "mcp.yaml").read_text()))
EXPECTED = tool.agent_tools(tool.AGENT_SOURCE.read_text())


def changed(kind, name, edit):
    docs = copy.deepcopy(DOCS)
    edit(next(d for d in docs if d["kind"] == kind and d["metadata"]["name"] == name)["spec"])
    return docs


def test_the_manifest_offers_the_agent_its_two_tools_and_nothing_else():
    assert EXPECTED == {"sandbox_command_run", "image_edit_image"}
    assert tool.mcp_tool_problems(DOCS, EXPECTED) == ([], EXPECTED)
    assert [t["name"] for d in DOCS if d["kind"] == "AgentgatewayBackend" for t in d["spec"]["mcp"]["targets"]] == [
        "sandbox", "image"]


def test_a_rule_for_a_target_that_is_not_declared_fails():
    def edit(spec):
        policy = spec["backend"]["mcp"]["authorization"]["policy"]
        policy["matchExpressions"] = [policy["matchExpressions"][0].replace(
            '(mcp.tool.target == "sandbox"', '(mcp.tool.target == "camera" && mcp.tool.name == "capture_frame") || '
            '(mcp.tool.target == "sandbox"', 1)]
    problems, visible = tool.mcp_tool_problems(changed("AgentgatewayPolicy", "tools-authz", edit), EXPECTED)
    assert visible == EXPECTED and len(problems) == 1 and "'camera'" in problems[0]


def test_a_target_without_a_rule_or_a_third_tool_fails():
    def target(spec):
        spec["mcp"]["targets"].append({"name": "camera", "static": {"host": "stage-camera.invalid", "port": 443}})
    problems, _ = tool.mcp_tool_problems(changed("AgentgatewayBackend", "tools", target), EXPECTED)
    assert len(problems) == 1 and "no rule for role agent" in problems[0]

    def rule(spec):
        policy = spec["backend"]["mcp"]["authorization"]["policy"]
        policy["matchExpressions"] = [policy["matchExpressions"][0].replace('"edit_image")', '"edit_image") || '
                                      '(mcp.tool.target == "sandbox" && mcp.tool.name == "files_write")', 1)]
    problems, visible = tool.mcp_tool_problems(changed("AgentgatewayPolicy", "tools-authz", rule), EXPECTED)
    assert "sandbox_files_write" in visible and len(problems) == 1


def test_no_mcp_backend_is_not_a_finding():
    assert tool.mcp_tool_problems([d for d in DOCS if d["kind"] != "AgentgatewayBackend"], EXPECTED) is None
