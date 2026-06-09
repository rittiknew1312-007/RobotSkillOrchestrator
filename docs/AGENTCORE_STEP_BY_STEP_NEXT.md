# AgentCore Step-by-Step Next Process

Use this sequence to move from local validation to an AWS AgentCore deployment
without spending money before the local path is proven.

## 1. Validate Local Gateway Mode

Start deterministic local MCP gateway servers:

```bash
./scripts/start_mcp_servers.sh
```

Run the gateway contract tests:

```bash
venv/bin/python -m pytest --no-cov tests/agentcore/test_mcp_gateway.py
```

Run the workflow and safety focused tests:

```bash
venv/bin/python -m pytest --no-cov tests/agents/test_workflow.py tests/agents/test_safety_agent.py
```

Stop local servers:

```bash
./scripts/stop_mcp_servers.sh
```

## 2. Validate ExecutionAgent Gateway Mode

Set gateway mode only for deployed or gateway smoke-test runs:

```bash
export USE_MCP_GATEWAY=true
export MCP_GATEWAY_URL=http://localhost
```

Then run a three-step execution smoke test: `navigate -> pick -> place`.
This confirms `ExecutionAgent` can dispatch tools through the gateway rather
than using the in-process MCP server.

## 3. Prepare AWS Only After Local Passes

Before deploying, confirm these are available:

```bash
aws sts get-caller-identity
agentcore --help
```

Do not run `scripts/deploy_to_agentcore.sh` until the local gateway tests pass.

## 4. First AWS Deployment Scope

Deploy only the low-risk path first:

1. `robot-orchestrator-workflow`
2. `robot-navigate-mcp`
3. `robot-pick-mcp`
4. `robot-place-mcp`
5. AgentCore Gateway registrations for `navigate`, `pick`, and `place`
6. AgentCore Registry metadata for those three tools

Do not deploy `load_machine` or `unload_machine` until AgentCore Policy rules
are added.

## 5. Add AgentCore Controls

After the first low-risk deployment works:

1. Add AgentCore Identity for runtime credentials.
2. Add AgentCore Policy checks for machine-interaction tools.
3. Add sampled observability only for workflow spans and failed tool calls.
4. Register additional tools in Registry.

Keep managed Memory, Browser Tool, Code Interpreter, and Evaluations out of the
first deployment unless there is a concrete reason to pay for them.
