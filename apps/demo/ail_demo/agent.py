"""The agent loop: the DeepSeek Harness, through its SDK (docs/demo.md, section 2).

One runtime process per job. It is started with a generated patch that
  - points the model provider and the one MCP server at Agentgateway, each with the job's
    `traceparent`, so that every model and tool call of the job lands in the job's trace;
  - removes the harness's own tools (shell, files, web, subagents, ...): the agent has
    only what the gateway's /mcp endpoint offers;
  - switches off the upload of session logs and telemetry.
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from .config import Settings

SERVER = "tools"
SANDBOX_TOOL = f"mcp__{SERVER}__sandbox_command_run"
IMAGE_TOOL = f"mcp__{SERVER}__image_edit_image"

# Entries of the SDK profile that give the model a tool, or that send data out.
DISABLED = (
    "tool-plugin-manager", "tool-bash", "tool-jobs", "tool-fs", "tool-fs-search", "tool-skill", "tool-agent-team",
    "tool-subagent-control", "tool-subagent", "tool-subagent-fork", "tool-workflow", "tool-todo", "tool-goal",
    "tool-web", "tool-office", "tool-schedule", "tool-ask-user", "present", "tool-working-directory",
    "mcp-resources", "plan-mode", "skill-office", "time-context", "session-telemetry-otel", "session-log-deepseek",
)

# What the prompt for the image tool should be, by what the image step does with it.
PROMPT_HINT = {
    "edit": "one precise English sentence describing the edited picture, following the instruction and keeping the people recognisable",
    "reimagine": "one precise English sentence saying how the new picture should look, following the instruction",
}

PERSONA = """You are a photo-editing agent on a live stage. You cannot see the photo; an image model does the looking.
You have two tools and you use them in exactly this order, once each step:
1. {sandbox} with the given sandbox_id and the command: python3 /opt/ail/normalize.py
2. {image} with the given job_id and a prompt: {hint}.
3. {sandbox} with the same sandbox_id and the command: python3 /opt/ail/finish.py
Then answer with one short sentence. Run no other command. Never send the photo anywhere.
If a tool result has a "next" field, do what it says."""


def persona(settings: Settings) -> str:
    from .imaging import resolve_kind

    kind = resolve_kind(settings.image_backend, bool(settings.image_api_key))
    hint = PROMPT_HINT["reimagine" if kind == "zhipu" else "edit"]
    return PERSONA.format(sandbox=SANDBOX_TOOL, image=IMAGE_TOOL, hint=hint)


def build_patch(settings: Settings, traceparent: str) -> list[dict]:
    gateway = settings.gateway_url.rstrip("/")
    patch: list[dict] = [
        {"id": "agent-default-model", "config": {"provider": "gateway", "model": settings.model}},
        {"id": "llm-pi-ai", "config": {"providers": {"gateway": {
            "api": "openai-completions", "baseURL": f"{gateway}/v1", "apiKeyEnv": "AIL_MODEL_API_KEY",
            "headers": {"traceparent": traceparent},
            "models": [{"id": settings.model, "contextWindow": 8192, "maxTokens": 1024}]}}}},
        {"id": "system-prompt", "config": {"includeHarnessIdentity": False, "includeRuntimeContext": False,
                                           "personaPrefix": persona(settings)}},
        {"insert": [{"id": "mcp-tools", "name": "@deepseek-ai/dsh-mcp-client", "config": {
            "transport": "streamable-http", "serverName": SERVER, "url": f"{gateway}/mcp",
            "headers": {"Authorization": f"Bearer {settings.mcp_agent_key}", "traceparent": traceparent},
            "toolCallTimeoutMs": 150000, "closeTimeoutMs": 2000, "expandTemplates": False,
            "failOnStartupError": True}}]},
    ]
    patch += [{"id": entry, "disabled": True} for entry in DISABLED]
    return patch


def task(instruction: str, sandbox_id: str, job_id: str) -> str:
    # /no_think: Qwen3 answers without its reasoning block, which keeps a turn short.
    return (f"job_id: {job_id}\nsandbox_id: {sandbox_id}\nThe photo is at /work/in.jpg in that sandbox.\n"
            f"Instruction: {instruction} /no_think")


REMINDER = ("You are not finished. One step is left: call the sandbox tool with sandbox_id {sandbox_id} "
            "and the command: python3 /opt/ail/finish.py /no_think")


def needs_reminder(seen: list[str]) -> bool:
    """True when the agent made the edit and then stopped without running the last step."""
    edited = any(step.startswith("image_edit_image") for step in seen)
    return edited and not any("finish.py" in step for step in seen)


def tool_step(event: dict) -> dict | None:
    """A harness session event as one step of the job, when it is a tool call."""
    if event.get("type") != "tool/call":
        return None
    data = event.get("data") or {}
    try:
        arguments = json.loads(data.get("arguments") or "{}")
    except ValueError:
        arguments = {}
    return {"tool": str(data.get("name", "?")).removeprefix(f"mcp__{SERVER}__"),
            "detail": str(arguments.get("command") or arguments.get("prompt") or "")[:200]}


def run(settings: Settings, job_id: str, traceparent: str, instruction: str, sandbox_id: str, on_step=None,
        handle: dict | None = None) -> str:
    """Blocking: start a runtime, run one instruction, close it. Returns the agent's last text.

    `on_step` is called, from the SDK's thread, with each tool call as it happens.
    `handle`, when given, receives the running harness under "harness", so that another
    thread can close it: closing ends the runtime process and makes this call raise.
    """
    from deepseek_harness import DeepSeekHarness

    home = settings.data_dir / "dsh"
    work = settings.data_dir / "work" / job_id
    work.mkdir(parents=True, exist_ok=True)
    patch_file = work / "patch.yml"
    patch_file.write_text(yaml.safe_dump(build_patch(settings, traceparent)))
    patch_file.chmod(0o600)  # it holds the agent's MCP key

    seen: list[str] = []   # what the agent ran, in order: commands and tool names

    def observe(notification) -> None:
        if notification.method == "session.event":
            step = tool_step(notification.payload.get("event") or {})
            if step:
                seen.append(f"{step['tool']} {step['detail']}")
                if on_step:
                    on_step(step)

    try:
        harness = DeepSeekHarness(
            provider="gateway", model=settings.model, profile="sdk", patches=(str(patch_file),),
            dsh_home=str(home), cwd=str(work), initialize_timeout_seconds=60,
            env={"AIL_MODEL_API_KEY": "unused", "DSH_TELEMETRY_MODE": "OFF"})
        if handle is not None:
            handle["harness"] = harness
        with harness:
            session = harness.start_session()
            reply = session.run(task(instruction, sandbox_id, job_id), on_notification=observe).final_response
            # Qwen3-4B often stops after the edit and skips the last step. It is told once,
            # in the same session, so that the step is still the agent's own tool call.
            if needs_reminder(seen):
                if on_step:
                    on_step({"tool": "reminder", "detail": "the agent stopped before the last step and was reminded"})
                reply = session.run(REMINDER.format(sandbox_id=sandbox_id), on_notification=observe).final_response
            return reply
    finally:
        patch_file.unlink(missing_ok=True)
