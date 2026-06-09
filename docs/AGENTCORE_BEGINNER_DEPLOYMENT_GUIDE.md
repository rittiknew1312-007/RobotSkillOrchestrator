# Beginner AgentCore Deployment Guide

This is the deployment path for RobotSkillOrchestrator. Follow it in order.

## Phase 0: What You Need

Accounts and keys:

1. AWS account with permission to create AgentCore runtimes/gateways, IAM roles,
   S3 buckets, DynamoDB tables, and CloudWatch logs.
2. Groq API key.
3. Gemini API key from Google AI Studio.

Local tools:

1. Python virtualenv activated.
2. AWS CLI v2.
3. Node.js 20+ and npm for the current AgentCore CLI.
4. AgentCore CLI.

## Phase 1: Fix AWS Credentials

Your current error:

```text
ExpiredToken: The security token included in the request is expired
```

Choose the path that matches how your AWS was configured.

### If You Use AWS SSO / IAM Identity Center

Check configured profiles:

```bash
aws configure list-profiles
```

Login again:

```bash
aws sso login --profile <your-profile>
```

Verify:

```bash
AWS_PROFILE=<your-profile> aws sts get-caller-identity
```

Use that profile for all deploy commands:

```bash
export AWS_PROFILE=<your-profile>
export AWS_REGION=us-east-1
```

### If You Use Access Keys

Create or refresh access keys in AWS IAM, then run:

```bash
aws configure
```

Verify:

```bash
aws sts get-caller-identity
```

If your organization gives you temporary credentials, make sure you set all
three values:

```bash
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_SESSION_TOKEN=...
```

Then verify again:

```bash
aws sts get-caller-identity
```

## Phase 2: Install AgentCore CLI

AWS currently documents the AgentCore CLI as an npm package.

Check Node:

```bash
node --version
npm --version
```

Install CLI:

```bash
npm install -g @aws/agentcore
```

Verify:

```bash
agentcore --help
```

If global install fails with `EACCES`, install it locally in this project:

```bash
npm install --prefix .agentcore-cli @aws/agentcore
.agentcore-cli/node_modules/.bin/agentcore --help
```

Note: this repo also has the Python `bedrock-agentcore` SDK installed. That SDK
is useful at runtime, but the deploy CLI must be available as `agentcore`.

## Phase 3: Create Provider API Keys

### Groq

1. Open https://console.groq.com/keys
2. Create an API key.
3. Store it locally:

```bash
export GROQ_API_KEY=<your-groq-key>
```

### Gemini

1. Open https://aistudio.google.com/app/apikey
2. Create a Gemini API key.
3. Store it locally:

```bash
export GEMINI_API_KEY=<your-gemini-key>
```

Google Gemini client libraries can also pick up `GOOGLE_API_KEY`, but this code
uses `GEMINI_API_KEY`.

## Phase 4: Create Local Env File

Create a private local env file from the example:

```bash
cp .env.agentcore.example .env.agentcore.local
```

Edit `.env.agentcore.local` and set:

```bash
GROQ_API_KEY=...
GEMINI_API_KEY=...
AWS_REGION=us-east-1
AWS_PROFILE=<your-profile-if-any>
```

Load it before testing:

```bash
set -a
source .env.agentcore.local
set +a
```

## Phase 5: Test Locally Before AWS

Start deterministic local MCP gateway servers:

```bash
./scripts/start_mcp_servers.sh
```

Run gateway tests:

```bash
venv/bin/python -m pytest --no-cov tests/agentcore/test_mcp_gateway.py
```

Run workflow tests:

```bash
venv/bin/python -m pytest --no-cov tests/agents/test_workflow.py tests/agents/test_safety_agent.py
```

Stop local servers:

```bash
./scripts/stop_mcp_servers.sh
```

Only continue when these tests pass.

## Phase 6: Decide First AWS Deployment Scope

Deploy the low-risk path first:

1. Main workflow runtime: `robot-orchestrator-workflow`
2. Tool runtime: `robot-navigate-mcp`
3. Tool runtime: `robot-pick-mcp`
4. Tool runtime: `robot-place-mcp`
5. AgentCore Gateway registrations for `navigate`, `pick`, `place`
6. AgentCore Registry entries for those tools

Do not deploy `load_machine` or `unload_machine` first. Add AgentCore Policy
rules before those machine-interaction tools are exposed in AWS.

## Phase 7: Deploy To AgentCore

After `agentcore --help` works and `aws sts get-caller-identity` succeeds,
you have two options:

1. Use the official `agentcore` CLI flow from AWS docs.
2. Update this repo's `scripts/deploy_to_agentcore.sh` to match the currently
   installed CLI syntax, then run it.

Before running the script, inspect:

```bash
agentcore runtime --help
agentcore gateway --help
```

Then deploy the low-risk pieces only.

## Phase 8: Test Deployed Runtime

After deployment:

1. Invoke the deployed workflow with a simple task:

```json
{
  "user_instruction": "Move a box from A1 to pallet-1",
  "context": {
    "robot_fleet": {"total_available": 1}
  }
}
```

2. Expected path:

```text
orchestrator -> perception -> planning -> skill_discovery -> safety -> execution -> feedback
```

3. Expected tools:

```text
navigate -> pick -> place
```

4. Check logs/traces:

```bash
agentcore logs --help
```

or use CloudWatch logs for the deployed runtimes.

## Phase 9: Add Controls

After the first deployment works:

1. Add AgentCore Identity for runtime AWS access.
2. Add AgentCore Policy for `load_machine` and `unload_machine`.
3. Add sampled Observability.
4. Add Registry search as a fallback in `SkillDiscoveryAgent`.
5. Add `inspect`.
6. Add machine tools last.

## Required Setup Summary

Required before deployment:

- AWS credentials refreshed.
- AgentCore CLI installed.
- `GROQ_API_KEY`.
- `GEMINI_API_KEY`.
- AWS region selected, preferably `us-east-1` for first AgentCore testing.
- Local gateway tests passing.

Optional later:

- Sentry DSN.
- Langfuse keys.
- Neon Postgres URL.
- Upstash Redis URL.
- AgentCore Policy configuration.
- AgentCore Registry sync job.
