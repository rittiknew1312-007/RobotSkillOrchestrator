# AWS AgentCore Gateway MCP Integration

**Project**: RobotSkillOrchestrator
**Phase**: MCP Server Migration to AWS AgentCore Gateway
**Date**: 2026-05-25
**Status**: Implementation Ready
**Author**: Claude Sonnet 4.5

---

## 📋 Table of Contents

1. [Executive Summary](#executive-summary)
2. [Current State](#current-state)
3. [Target Architecture](#target-architecture)
4. [Migration Strategy](#migration-strategy)
5. [Critical Files](#critical-files)
6. [Dependencies](#dependencies)
7. [Verification Plan](#verification-plan)
8. [Cost Analysis](#cost-analysis)
9. [Timeline](#timeline)
10. [Risk Mitigation](#risk-mitigation)
11. [Success Criteria](#success-criteria)

---

## Executive Summary

This document outlines the comprehensive plan to migrate the RobotSkillOrchestrator's local MCP (Model Context Protocol) implementation to a production-grade AWS AgentCore Gateway architecture.

### Key Objectives

1. **Custom MCP Servers**: Convert 6 local robot skills into standalone, network-accessible MCP servers
2. **AWS AgentCore Hosting**: Deploy custom MCP servers to AWS AgentCore Runtime (containerized)
3. **Unified Gateway Access**: Route all MCP tool calls through AWS AgentCore Gateway
4. **Remote MCP Integration**: Connect to provider MCP servers (Google, OpenAI, AWS, Anthropic, Tavily)
5. **Skill Discovery**: Query AWS Agent Registry for available skills/tools
6. **Authentication**: Implement AWS IAM authentication for secure gateway access
7. **Production Deployment**: CI/CD pipeline, monitoring, cost optimization

### Why This Migration?

**Current Limitation**: Local MCP server runs in-process with no network access, preventing remote invocation and cloud deployment.

**Target State**: Cloud-hosted MCP servers accessible via unified AWS AgentCore Gateway, enabling:
- Scalable, distributed robot skill execution
- Integration with remote provider tools (Gemini, GPT-4, Claude, etc.)
- Production-grade observability and cost management
- Multi-region deployment capability

---

## Current State

### Local MCP Implementation ✅

**Files Created (Phase 2 Completion)**:
- `neuraflow/mcp/tools.py` - 6 tool definitions (374 lines)
- `neuraflow/mcp/server.py` - RobotSkillsMCPServer (417 lines)
- `neuraflow/mcp/client.py` - MCPSkillClient (275 lines)
- `neuraflow/agents/executor.py` - Updated to use MCP (403 lines)
- `docs/MCP_INTEGRATION_GUIDE.md` - Documentation (647 lines)

**Architecture Characteristics**:
- **Server Type**: Local in-process (NOT network-exposed)
- **Client Type**: Direct Python object communication
- **Tools**: 6 robot skills with full JSON Schema validation
  1. `navigate` - Mobile robot navigation
  2. `pick` - Object grasping
  3. `place` - Object placement
  4. `inspect` - Quality inspection
  5. `load_machine` - CNC machine loading
  6. `unload_machine` - Workpiece unloading
- **Execution**: Routes to RobotSimulator for skill execution
- **Limitation**: ❌ NO remote access, ❌ NO AWS integration, ❌ NO gateway

### Foundation (Completed ✅)

- **Database**: 28 PostgreSQL tables with pgvector for embeddings
- **API**: 11 FastAPI REST endpoints
- **Agents**: 7 LangGraph agents (orchestrator, perception, planner, skill_discovery, safety, executor, feedback)
- **Simulator**: RobotSimulator with IDEAL/REALISTIC/CHAOS modes
- **Repositories**: SkillRepository, TaskRepository, RobotRepository, etc.

---

## Target Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    ExecutionAgent                            │
│  (Calls MCP tools through unified gateway)                  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌──────────────────────────────────────────────────────────────┐
│              AWS AgentCore Gateway (Unified Entry Point)      │
│  - IAM Authentication (SigV4)                                 │
│  - Request routing to custom/remote MCP servers               │
│  - Rate limiting & throttling                                 │
│  - Observability (CloudWatch, X-Ray)                          │
└───────────┬──────────────────────────────────────────────────┘
            │
            ├─────────────────┐
            │                 │
            ▼                 ▼
┌───────────────────┐  ┌──────────────────────────────────┐
│ Custom MCP Servers│  │  Remote MCP Servers              │
│ (AWS AgentCore    │  │  (Provider-hosted)               │
│  Runtime)         │  │                                  │
├───────────────────┤  ├──────────────────────────────────┤
│ • navigate        │  │ • Google MCP:                    │
│ • pick            │  │   - Gemini tools                 │
│ • place           │  │   - Google Search                │
│ • inspect         │  │   - Google Drive                 │
│ • load_machine    │  │                                  │
│ • unload_machine  │  │ • OpenAI MCP:                    │
│                   │  │   - GPT tools                    │
│ ↓ Calls ↓         │  │   - DALL-E                       │
│ RobotSimulator    │  │   - Code Interpreter             │
│ or Real Robots    │  │                                  │
└───────────────────┘  │ • Anthropic MCP:                 │
                       │   - Claude tools                 │
                       │   - Document analysis            │
                       │                                  │
                       │ • AWS MCP:                       │
                       │   - Bedrock models               │
                       │   - S3 operations                │
                       │   - DynamoDB queries             │
                       │                                  │
                       │ • Tavily MCP:                    │
                       │   - Search API                   │
                       │   - Knowledge retrieval          │
                       └──────────────────────────────────┘
```

### Key Components

#### 1. Custom MCP Servers (Robot Skills)

**Purpose**: Expose 6 robot manipulation skills as network-accessible HTTP MCP servers

**Deployment**: AWS AgentCore Runtime (Docker containers)

**Features per server**:
- Implements MCP protocol:
  - `GET /mcp/v1/list_tools` - Returns tool definitions
  - `POST /mcp/v1/call_tool` - Executes tool with validation
  - `GET /mcp/v1/health` - Health check
- JSON Schema input validation
- Routes to RobotSimulator (dev) or real robots (prod)
- Execution metrics tracking
- Runs on dedicated port (8001-8006)

#### 2. AWS AgentCore Gateway

**Purpose**: Unified entry point for all MCP tool calls (custom + remote)

**Features**:
- **Endpoint**: `https://agentcore.amazonaws.com/gateway/tools/{tool_name}`
- **Authentication**: AWS IAM SigV4 signing
- **Routing**: Intelligent dispatch to custom or remote MCP servers
- **Job Management**: Async job creation, polling, webhook callbacks
- **Rate Limiting**: Provider-specific quotas (Google 1500 RPM, etc.)
- **Observability**: CloudWatch metrics, X-Ray distributed tracing
- **Cost Tracking**: Per-invocation billing with budget alerts

**Request Flow**:
```
Client → IAM Auth → Gateway → Route Decision → Target MCP Server → Response
```

#### 3. AWS Agent Registry

**Purpose**: Centralized catalog of all available skills/tools

**Schema Example** (Custom Tool):
```json
{
  "agent_id": "robot-skills/navigate",
  "agent_type": "mcp_server",
  "mcp_endpoint": "https://custom-mcp-navigate.agentcore.aws.com",
  "provider": "custom",
  "tools": [{
    "name": "navigate",
    "description": "Navigate robot to warehouse location",
    "input_schema": {...},
    "output_schema": {...}
  }],
  "rate_limits": {"rpm": 100, "burst": 10},
  "cost_per_invocation": 0.001,
  "status": "active"
}
```

**Schema Example** (Remote MCP Server):
```json
{
  "agent_id": "google/gemini-mcp",
  "agent_type": "remote_mcp_server",
  "mcp_endpoint": "https://gemini-mcp.googleapis.com",
  "provider": "google",
  "tools": ["gemini_generate", "gemini_embed", "google_search"],
  "rate_limits": {"rpm": 1500},
  "auth_type": "api_key",
  "status": "active"
}
```

#### 4. Remote MCP Server Integration

**Providers to Integrate**:

| Provider | MCP Servers | Key Tools |
|----------|------------|-----------|
| **Google** | gemini-mcp, google-search-mcp, google-workspace-mcp | Text generation, Vision analysis, Web search, Drive/Sheets access |
| **OpenAI** | gpt-mcp, dalle-mcp, code-interpreter-mcp | GPT-4 completion, Image generation, Python sandbox |
| **Anthropic** | claude-mcp, claude-vision-mcp, document-mcp | Claude API, Image analysis, PDF processing |
| **AWS** | bedrock-mcp, s3-mcp, dynamodb-mcp | Bedrock models, S3 ops, NoSQL queries |
| **Tavily** | tavily-search-mcp, tavily-extract-mcp | AI search, Content extraction |

**Integration Method**:
- Register in AWS Agent Registry with endpoint, auth, rate limits
- Gateway routes based on tool name prefix (e.g., `gemini_*` → Google MCP)
- Provider credentials stored in AWS Secrets Manager

---

## Migration Strategy

### Phase 1: Custom MCP Server Extraction (Days 1-2)

**Goal**: Convert local MCP tools into standalone HTTP-based MCP servers

#### Day 1: MCP Server Framework

**Create Base Class** (`/neuraflow/agentcore/mcp_server_base.py`):
```python
from fastapi import FastAPI
from typing import Dict, Any, List

class MCPServerBase:
    def __init__(self, tool_definitions: List[Dict]):
        self.tools = tool_definitions
        self.app = FastAPI()
        self._setup_routes()

    def _setup_routes(self):
        @self.app.get("/mcp/v1/list_tools")
        async def list_tools():
            return {"tools": self.tools}

        @self.app.post("/mcp/v1/call_tool")
        async def call_tool(request: ToolCallRequest):
            return await self._execute_tool(
                request.tool_name,
                request.arguments
            )

    async def _execute_tool(self, tool_name: str, args: Dict) -> Dict:
        # Override in subclasses
        raise NotImplementedError
```

**Create Individual Servers** (6 files):
- `/neuraflow/agentcore/navigate_mcp_server.py`
- `/neuraflow/agentcore/pick_mcp_server.py`
- `/neuraflow/agentcore/place_mcp_server.py`
- `/neuraflow/agentcore/inspect_mcp_server.py`
- `/neuraflow/agentcore/load_machine_mcp_server.py`
- `/neuraflow/agentcore/unload_machine_mcp_server.py`

Each server:
- Inherits from `MCPServerBase`
- Defines single tool from `neuraflow/mcp/tools.py`
- Implements `_execute_tool()` calling RobotSimulator
- Runs on dedicated port (8001-8006)

**Dockerize Servers** (6 Dockerfiles + docker-compose.mcp.yml)

#### Day 2: Local Testing with Gateway Simulation

**Create Gateway Simulator** (`/neuraflow/agentcore/gateway_simulator.py`):
- Mock AWS AgentCore Gateway locally
- Route tool calls to correct MCP server
- Mock AWS SigV4 authentication

**Update ExecutionAgent** (`/neuraflow/agents/executor.py`):
- Add `use_agentcore_gateway=True` mode
- Create `AgentCoreGatewayClient` class
- Maintain backward compatibility

**Testing**:
```bash
docker-compose -f docker-compose.mcp.yml up -d
python -m neuraflow.agentcore.gateway_simulator
pytest tests/agents/test_executor_with_gateway.py -v
```

---

### Phase 2: AWS AgentCore Deployment (Days 3-4)

**Goal**: Deploy custom MCP servers to AWS AgentCore Runtime

#### Day 3: AWS Infrastructure Setup

**Terraform Configuration** (`/infrastructure/agentcore/main.tf`):
```hcl
resource "aws_agentcore_runtime" "navigate_mcp" {
  name = "robot-skills-navigate-mcp"

  container_config {
    image  = "ecr.amazonaws.com/robot-skills/navigate-mcp:latest"
    port   = 8001
    memory = 512
    cpu    = 256
  }

  environment {
    DATABASE_URL = var.database_url
    ROBOT_SIMULATOR_MODE = "REALISTIC"
  }

  scaling {
    min_instances = 1
    max_instances = 10
    target_cpu_utilization = 70
  }
}

# Repeat for all 6 servers...

resource "aws_agentcore_gateway" "main" {
  name = "robot-orchestrator-gateway"

  routes {
    tool_name = "navigate"
    target_runtime = aws_agentcore_runtime.navigate_mcp.id
  }
  # ... routes for all 6 tools

  auth {
    type = "AWS_IAM"
    policy_arn = aws_iam_policy.gateway_access.arn
  }

  rate_limits {
    requests_per_minute = 1000
    burst = 100
  }

  observability {
    cloudwatch_log_group = aws_cloudwatch_log_group.gateway.name
    xray_tracing = true
  }
}
```

**Deployment Steps**:
```bash
# Build Docker images
docker build -f docker/mcp_servers/navigate.Dockerfile -t navigate-mcp:latest .
# ... for all 6

# Push to ECR
aws ecr get-login-password | docker login --username AWS --password-stdin ECR_URL
docker push ECR_URL/robot-skills/navigate-mcp:latest
# ... for all 6

# Deploy infrastructure
cd infrastructure/agentcore
terraform init
terraform apply
```

#### Day 4: AWS Agent Registry Integration

**Create Registry Client** (`/neuraflow/agentcore/registry_client.py`):
```python
import boto3

class AgentRegistryClient:
    def __init__(self):
        self.client = boto3.client('agentcore')

    def register_tool(self, tool_def: Dict):
        return self.client.register_agent(
            AgentId=tool_def["agent_id"],
            AgentType="mcp_server",
            MCPEndpoint=tool_def["mcp_endpoint"],
            Provider="custom",
            Tools=tool_def["tools"],
            RateLimits=tool_def["rate_limits"]
        )

    def list_tools(self, provider: str = None) -> List[Dict]:
        response = self.client.list_agents(
            Provider=provider,
            AgentType="mcp_server"
        )
        return response["Agents"]
```

**Register All 6 Tools**:
```python
registry = AgentRegistryClient()
tools = [
    {"agent_id": "robot-skills/navigate", "mcp_endpoint": "...", ...},
    # ... for all 6
]
for tool in tools:
    registry.register_tool(tool)
```

**Update Skill Discovery Agent**:
- Add AWS registry querying
- Cache locally (TTL: 6 hours)
- Fallback to local DB

---

### Phase 3: Remote MCP Server Integration (Days 5-6)

**Goal**: Connect to provider-hosted MCP servers through AWS Gateway

#### Day 5: Provider Registration

**Register Remote Servers** (One per provider):
```python
# Google MCP
registry.register_tool({
    "agent_id": "google/gemini-mcp",
    "mcp_endpoint": "https://gemini-mcp.googleapis.com",
    "provider": "google",
    "tools": ["gemini_generate", "gemini_vision", "google_search"],
    "auth_type": "api_key",
    "rate_limits": {"rpm": 1500}
})

# OpenAI, Anthropic, AWS, Tavily...
```

**Configure Gateway Routing** (Terraform):
```hcl
remote_routes {
  tool_pattern = "gemini_*"
  target_endpoint = "https://gemini-mcp.googleapis.com"
  auth_secret_arn = aws_secretsmanager_secret.google_api_key.arn
}
# ... for all providers
```

#### Day 6: Gateway Client Integration

**Create Gateway Client** (`/neuraflow/agentcore/gateway_client.py`):
```python
import boto3
from botocore.auth import SigV4Auth

class AgentCoreGatewayClient:
    def __init__(self, gateway_url: str):
        self.gateway_url = gateway_url
        self.credentials = boto3.Session().get_credentials()

    async def call_tool(self, tool_name: str, arguments: Dict) -> Dict:
        url = f"{self.gateway_url}/tools/{tool_name}/call"
        request = AWSRequest(method='POST', url=url, data=json.dumps(arguments))
        SigV4Auth(self.credentials, 'agentcore', 'us-east-1').add_auth(request)

        response = await self._send_request(request)
        if response.status_code == 202:
            job_id = response.json()["job_id"]
            return await self._poll_job(job_id)
        return response.json()
```

**Update ExecutionAgent**:
```python
if use_agentcore_gateway:
    self.gateway_client = AgentCoreGatewayClient(os.getenv("AGENTCORE_GATEWAY_URL"))
```

**Integration Tests**:
- Test custom tools (navigate, pick, etc.)
- Test remote tools (gemini_generate, tavily_search, etc.)
- Verify rate limiting
- Test error handling

---

### Phase 4: Production Deployment (Day 7)

**GitHub Actions CI/CD** (`.github/workflows/deploy-mcp-servers.yml`):
```yaml
name: Deploy MCP Servers to AWS AgentCore

on:
  push:
    branches: [main]
    paths: ['neuraflow/agentcore/**', 'docker/mcp_servers/**']

jobs:
  build-and-deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Configure AWS Credentials
        uses: aws-actions/configure-aws-credentials@v2
      - name: Build and push Docker images
        run: |
          docker build -f docker/mcp_servers/navigate.Dockerfile -t $ECR_REGISTRY/navigate-mcp:$GITHUB_SHA .
          docker push $ECR_REGISTRY/navigate-mcp:$GITHUB_SHA
      - name: Deploy to AWS AgentCore
        run: |
          cd infrastructure/agentcore
          terraform apply -auto-approve
```

**Monitoring Setup**:
- CloudWatch Dashboard for gateway metrics (invocations, errors, latency)
- CloudWatch Alarms for high error rate (>5%) and high latency (>5s)
- X-Ray distributed tracing for end-to-end visibility

---

### Phase 5: Cost Optimization (Day 8)

**Cost Tracker** (`/neuraflow/agentcore/cost_tracker.py`):
```python
class CostTracker:
    def record_invocation_cost(self, tool_name: str, provider: str, cost: Decimal):
        self.cloudwatch.put_metric_data(
            Namespace='AgentCore/Costs',
            MetricData=[{
                'MetricName': 'InvocationCost',
                'Value': float(cost),
                'Dimensions': [
                    {'Name': 'ToolName', 'Value': tool_name},
                    {'Name': 'Provider', 'Value': provider}
                ]
            }]
        )
```

**Budget Alerts** (Terraform):
```hcl
resource "aws_budgets_budget" "mcp_monthly" {
  name         = "mcp-servers-monthly-budget"
  budget_type  = "COST"
  limit_amount = "100"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    threshold = 80
    notification_type = "ACTUAL"
    subscriber_email_addresses = ["devops@example.com"]
  }
}
```

**Auto-Scaling Configuration**:
- Target CPU utilization: 70%
- Scale out cooldown: 60s
- Scale in cooldown: 300s

---

### Phase 6: Testing & Validation (Days 9-10)

**Integration Tests** (`/tests/agentcore/test_gateway_integration.py`):
```python
@pytest.mark.asyncio
async def test_custom_navigate_tool(gateway_client):
    result = await gateway_client.call_tool("navigate", {
        "robot_id": "MAV-01",
        "target_location": "B3",
        "path_strategy": "safest"
    })
    assert result["success"] == True
    assert result["target_location"] == "B3"

@pytest.mark.asyncio
async def test_remote_gemini_tool(gateway_client):
    result = await gateway_client.call_tool("gemini_generate", {
        "prompt": "Summarize warehouse safety protocols",
        "max_tokens": 500
    })
    assert "safety" in result["text"].lower()

@pytest.mark.asyncio
async def test_tool_discovery(gateway_client):
    tools = await gateway_client.list_tools()
    custom_tools = [t for t in tools if t["provider"] == "custom"]
    assert len(custom_tools) == 6
```

**End-to-End Test** (`/tests/integration/test_e2e_with_agentcore.py`):
```python
@pytest.mark.asyncio
async def test_complete_warehouse_workflow():
    # Submit task
    response = await client.post("/api/v1/orchestrate", json={
        "user_instruction": "Pick red actuators from B3, inspect for damage..."
    })

    # Wait for completion
    task_id = response.json()["task_id"]
    while not state["workflow_complete"]:
        state = await client.get(f"/api/v1/tasks/{task_id}/state").json()
        await asyncio.sleep(1)

    # Verify success
    assert state["workflow_complete"] == True
    tool_calls = [r["data"]["tool_name"] for r in state["execution_results"]]
    assert "navigate" in tool_calls
    assert "pick" in tool_calls
```

---

## Critical Files

### New Files (25 total)

**MCP Server Framework (8 files)**:
1. `/neuraflow/agentcore/__init__.py`
2. `/neuraflow/agentcore/mcp_server_base.py`
3. `/neuraflow/agentcore/navigate_mcp_server.py`
4. `/neuraflow/agentcore/pick_mcp_server.py`
5. `/neuraflow/agentcore/place_mcp_server.py`
6. `/neuraflow/agentcore/inspect_mcp_server.py`
7. `/neuraflow/agentcore/load_machine_mcp_server.py`
8. `/neuraflow/agentcore/unload_machine_mcp_server.py`

**AWS Integration (4 files)**:
9. `/neuraflow/agentcore/gateway_client.py`
10. `/neuraflow/agentcore/registry_client.py`
11. `/neuraflow/agentcore/cost_tracker.py`
12. `/neuraflow/agentcore/gateway_simulator.py`

**Docker & Infrastructure (10 files)**:
13-18. `/docker/mcp_servers/{tool}.Dockerfile` (6 files)
19. `/docker-compose.mcp.yml`
20. `/infrastructure/agentcore/main.tf`
21. `/infrastructure/agentcore/monitoring.tf`
22. `/infrastructure/agentcore/scaling.tf`
23. `/infrastructure/agentcore/budget.tf`

**CI/CD & Scripts (2 files)**:
24. `/.github/workflows/deploy-mcp-servers.yml`
25. `/scripts/register_tools.py`

### Files to Modify (5 total)

1. `/neuraflow/agents/executor.py` - Add AWS gateway client option
2. `/neuraflow/agents/skill_discovery.py` - Add AWS registry querying
3. `/neuraflow/agents/state.py` - Add AWS-specific state fields
4. `/pyproject.toml` - Add boto3, httpx dependencies
5. `/.env` - Add AWS credentials

---

## Dependencies

**pyproject.toml**:
```toml
[tool.poetry.dependencies]
# AWS SDK
boto3 = "^1.28.0"
botocore = "^1.31.0"

# AWS X-Ray tracing
aws-xray-sdk = "^2.12.0"

# HTTP client
httpx = "^0.24.0"

# Async utilities
asyncio-throttle = "^1.0.2"
```

**Environment Variables (.env)**:
```bash
# AWS AgentCore
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AGENTCORE_GATEWAY_URL=https://robot-orchestrator-gateway.agentcore.amazonaws.com

# Remote MCP API Keys
GOOGLE_API_KEY=AIzaSy...
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
TAVILY_API_KEY=tvly-...

# Cost Tracking
AWS_COST_ALLOCATION_TAG=robot-orchestrator
MONTHLY_BUDGET_USD=100
```

---

## Verification Plan

### Phase 1 (Days 1-2): Local MCP Servers
```bash
# 1. Check MCP server framework
ls -la neuraflow/agentcore/*.py | grep mcp_server

# 2. Start all 6 servers
docker-compose -f docker-compose.mcp.yml up -d

# 3. Test endpoints
curl http://localhost:8001/mcp/v1/list_tools  # navigate
curl http://localhost:8002/mcp/v1/list_tools  # pick

# 4. Test gateway simulator
pytest tests/agentcore/test_gateway_simulator.py -v
```

### Phase 2 (Days 3-4): AWS Deployment
```bash
# 1. Deploy infrastructure
cd infrastructure/agentcore && terraform apply

# 2. Check runtimes
aws agentcore list-runtimes --query "Runtimes[?contains(Name, 'robot-skills')]"

# 3. Test gateway
aws agentcore invoke-tool --gateway-id robot-orchestrator-gateway --tool-name navigate --arguments '{"robot_id": "MAV-01", "target_location": "B3"}'

# 4. Verify registry
python -m neuraflow.agentcore.registry_client --list-tools
```

### Phase 3 (Days 5-6): Remote MCP Integration
```bash
# 1. Verify remote servers registered
aws agentcore list-agents --filter "agent_type=remote_mcp_server"

# 2. Test providers
pytest tests/agentcore/test_remote_mcp_google.py -v
pytest tests/agentcore/test_remote_mcp_openai.py -v
```

### Phase 4 (Day 7): CI/CD
```bash
# 1. Trigger pipeline
git push origin main && gh run watch

# 2. Check CloudWatch dashboard
# AWS Console → CloudWatch → Dashboards → robot-skills-mcp-dashboard

# 3. Verify X-Ray traces
# AWS Console → X-Ray → Traces
```

### Phase 5 (Day 8): Cost Optimization
```bash
# 1. Check cost metrics
aws cloudwatch get-metric-statistics --namespace AgentCore/Costs --metric-name InvocationCost --period 3600 --statistics Sum

# 2. Verify auto-scaling
aws agentcore describe-runtime-autoscaling --runtime-id navigate-mcp

# 3. Load test
python scripts/load_test.py --rps 50 --duration 300
```

### Phase 6 (Days 9-10): Testing
```bash
# 1. Integration tests
pytest tests/agentcore/ -v

# 2. End-to-end workflow
pytest tests/integration/test_e2e_with_agentcore.py -v

# 3. Verify tool count
python -c "
from neuraflow.agentcore.gateway_client import AgentCoreGatewayClient
tools = await AgentCoreGatewayClient(gateway_url).list_tools()
print(f'Custom: {len([t for t in tools if t[\"provider\"] == \"custom\"])}')
print(f'Google: {len([t for t in tools if t[\"provider\"] == \"google\"])}')
"
```

---

## Cost Analysis

### Monthly Cost Estimate

| Component | Details | Cost |
|-----------|---------|------|
| **Custom MCP Servers** | 6 servers × 512MB × 256 vCPU, ~200 sec/hour | $5-10/month |
| **Data Transfer** | Internal AWS (minimal) | < $1/month |
| **AgentCore Gateway** | 300K invocations/month (free tier) | $0 |
| **Google Gemini MCP** | ~100 req/day (free tier 1500 RPM) | $0 |
| **OpenAI GPT MCP** | ~50 req/day × 500 tokens | $3-5/month |
| **Anthropic Claude MCP** | ~30 req/day × 1000 tokens | $4-6/month |
| **Tavily Search MCP** | ~20 searches/day (free tier 1000/month) | $0 |
| **Total** | | **$12-22/month** |

### Cost Optimization Strategies

1. **Caching**: Cache LLM responses for common queries
2. **Batching**: Batch multiple tool calls where possible
3. **Free Tiers**: Maximize use of provider free tiers
4. **Auto-Scaling**: Scale down during off-peak hours
5. **Monitoring**: Budget alerts at $50/month

---

## Timeline

| Phase | Days | Focus | Deliverables |
|-------|------|-------|--------------|
| **Phase 1** | 1-2 | Custom MCP Server Extraction | 6 standalone servers, Docker containers |
| **Phase 2** | 3-4 | AWS AgentCore Deployment | Infrastructure, Gateway, Registry |
| **Phase 3** | 5-6 | Remote MCP Integration | Google, OpenAI, Anthropic, AWS, Tavily |
| **Phase 4** | 7 | Production Deployment | CI/CD, Monitoring, Observability |
| **Phase 5** | 8 | Cost Optimization | Cost tracking, Auto-scaling, Budgets |
| **Phase 6** | 9-10 | Testing & Validation | Integration tests, E2E workflow |

**Total Duration**: 10 days (2 weeks)

---

## Risk Mitigation

### Risk 1: AWS AgentCore Service Availability
- **Mitigation**: Multi-region deployment (us-east-1 + us-west-2)
- **Fallback**: Keep local MCP server mode as backup

### Risk 2: Remote MCP Server Rate Limits
- **Mitigation**: Client-side rate limiting before requests
- **Monitoring**: CloudWatch alarms for rate limit errors

### Risk 3: Cost Overruns
- **Mitigation**: Hard budget limits with automatic service pause
- **Monitoring**: Real-time cost dashboard

### Risk 4: Authentication & Authorization
- **Mitigation**: Temporary credentials (STS), regular key rotation
- **Monitoring**: AWS CloudTrail for suspicious access

### Risk 5: Latency from Gateway Routing
- **Mitigation**: Deploy MCP servers in same region as gateway
- **Monitoring**: P50/P95/P99 latency metrics

---

## Success Criteria

### Functional ✅

- [ ] All 6 custom MCP servers deployed to AWS AgentCore Runtime
- [ ] AWS AgentCore Gateway routing requests correctly
- [ ] Remote MCP servers from 5 providers integrated
- [ ] ExecutionAgent calls tools through unified gateway
- [ ] Tool discovery lists all custom + remote tools
- [ ] Authentication working with AWS IAM SigV4

### Non-Functional ✅

- [ ] End-to-end tool call latency < 3 seconds (P95)
- [ ] Gateway availability > 99.9%
- [ ] Monthly cost < $25
- [ ] Auto-scaling responds within 60 seconds
- [ ] All integration tests passing
- [ ] CI/CD pipeline deploys in < 10 minutes

---

## Post-Migration Enhancements (Future)

1. **WebSocket Support**: Real-time progress streaming
2. **GraphQL Gateway**: Alternative to REST
3. **Multi-Region Deployment**: Active-active setup
4. **Skill Versioning**: Multiple tool versions
5. **A/B Testing**: Route % traffic to experimental versions
6. **Federated Learning**: Share execution traces for fleet optimization

---

## Conclusion

This migration transforms the RobotSkillOrchestrator from a local, in-process MCP implementation to a production-grade, cloud-native architecture enabling:

1. ✅ **Scalable custom MCP servers** for 6 robot skills
2. ✅ **Unified gateway access** for all tool calls
3. ✅ **Provider integration** with Google, OpenAI, Anthropic, AWS, Tavily
4. ✅ **Cost-effective deployment** within $25/month budget
5. ✅ **Production observability** with CloudWatch and X-Ray
6. ✅ **Automated CI/CD** for continuous delivery

**Confidence Level**: ⭐⭐⭐⭐ (4/5)
- Custom MCP extraction is straightforward
- AWS AgentCore is emerging service (limited docs)
- Remote MCP endpoints depend on provider availability
- Integration testing will validate assumptions

**Status**: ✅ Ready for implementation with user approval

---

**Document Version**: 1.0
**Last Updated**: 2026-05-25
**Next Review**: Upon Phase 1 completion
