# OpenSandbox

Local uses OpenSandbox to create disposable sandboxes for photo processing and release evidence checks. The photo agent calls the sandbox MCP service through Agentgateway. The release console runs its validation script in a sandbox after gathering evidence through its own MCP route.

The [Local profile](../../profiles/local/profile.yaml) configures the OpenSandbox server, runtime and policies. The [sandbox NetworkPolicy](manifests/sandbox-network-policy.yaml) limits egress from the sandbox namespace. See [Local architecture](../../docs/architecture.md) for each request path.
