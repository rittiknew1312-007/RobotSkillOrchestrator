# AWS Bedrock AgentCore: Comprehensive Research Report

**Research Date**: 2026-05-27
**Research Scope**: AWS Bedrock AgentCore capabilities, architecture, MCP integration, pricing
**Purpose**: Inform Phase 3 implementation for RobotSkillOrchestrator
**Status**: ✅ Complete

---

## Executive Summary

**AWS Bedrock AgentCore** is a fully managed service launched by AWS for deploying and operating AI agents at scale. It provides purpose-built infrastructure for multi-agent systems with native Model Context Protocol (MCP) support, making it an ideal deployment target for the RobotSkillOrchestrator project.

**Key Findings**:
1. ✅ **Framework Agnostic**: Works with LangGraph, Strands Agents, CrewAI, and custom frameworks
2. ✅ **Model Flexible**: Supports ANY LLM (Bedrock, Claude, Gemini, Groq, OpenAI)
3. ✅ **MCP Native**: Built-in Model Context Protocol support for tool/skill management
4. ✅ **Cost Optimized**: Consumption-based pricing (only pay for active CPU, I/O wait is free)
5. ✅ **Production Ready**: Session isolation, persistent storage, 8-hour execution, bidirectional streaming

**Recommendation**: AgentCore is the **ideal platform** for deploying RobotSkillOrchestrator Phase 3.

---

## 1. What is AWS Bedrock AgentCore?

### Official Definition
> "Amazon Bedrock AgentCore is a fully managed service that enables you to deploy and operate highly capable agents securely, at scale using **any framework and any model**."

### Design Philosophy
AgentCore is designed to eliminate the undifferentiated heavy lifting of building agent infrastructure:
- No container orchestration complexity (ECS/EKS)
- No API gateway configuration
- No authentication/authorization boilerplate
- No observability setup
- No scaling configuration

### Target Use Cases
- **Multi-agent orchestration systems** (like RobotSkillOrchestrator)
- **Long-running agent workflows** (up to 8 hours)
- **Tool-heavy applications** (agents calling many external tools/APIs)
- **Stateful agents** (maintaining context across sessions)
- **Real-time interactive agents** (bidirectional streaming)

---

## 2. Core Components

### 2.1 AgentCore Runtime

**Purpose**: Serverless, secure hosting environment for AI agents and MCP servers

#### Key Features

**Framework Agnostic**
```python
# Your LangGraph code works as-is
from langgraph.graph import StateGraph
from bedrock_agentcore.runtime import BedrockAgentCoreApp

# Just add this wrapper
app = BedrockAgentCoreApp()

@app.entrypoint
def handler(event, context):
    # Your existing agent logic
    workflow = StateGraph(...)
    result = workflow.invoke(event)
    return result

if __name__ == "__main__":
    app.run()
```

**Model Flexibility**
- Works with ANY LLM:
  - AWS Bedrock (Claude, Llama, Mistral, etc.)
  - Anthropic Claude API
  - Google Gemini API
  - OpenAI GPT API
  - **Groq API** (our choice for speed + free tier)
  - Custom models

**Protocol Support**
- **MCP (Model Context Protocol)**: For tool/skill invocation
- **A2A (Agent-to-Agent)**: For multi-agent communication
- **HTTP/WebSocket**: Standard protocols

**Session Isolation**
- Each user session runs in **dedicated microVM**
- Isolated CPU, memory, filesystem
- Complete separation between sessions
- Prevents cross-session data contamination
- MicroVM terminated after session (deterministic security)

**Extended Execution**
- Up to **8 hours** for long-running workflows
- Perfect for complex multi-robot coordination tasks
- Supports asynchronous workloads
- Multi-agent collaboration sessions

**Persistent Filesystems**
- State survives session stop/resume
- Installed packages persist
- Build artifacts cached
- No external storage needed for session data

**Consumption-Based Pricing**
- **Only pay for active CPU usage**
- **I/O wait time is FREE** (30-70% of typical workload)
- No pre-allocation needed
- Dynamic resource provisioning
- No right-sizing required

**Built-in Authentication**
- Integrates with corporate identity providers:
  - Okta
  - Microsoft Entra ID
  - Amazon Cognito
- Outbound OAuth for third-party services (Slack, GitHub, etc.)
- Both user-delegated and autonomous agent auth

**Agent-Specific Observability**
- Captures agent reasoning steps
- Tool invocation tracking
- Model interaction logs
- Critical for debugging AI decision-making

**Enhanced Payload Handling**
- **100MB payload support**
- Multi-modal content (text, images, audio, video)
- Large datasets
- Rich media processing

**Bidirectional Streaming**
- HTTP API calls
- Persistent WebSocket connections
- Real-time response feedback
- Maintained conversation context
- Perfect for interactive operator UI

#### Deployment Example

```bash
# Install AgentCore CLI
npm install -g @aws/agentcore
pip install bedrock-agentcore

# Deploy your LangGraph workflow
agentcore runtime deploy \
  --name robot-orchestrator \
  --file neuraflow/agentcore/workflow_app.py \
  --protocol a2a \
  --memory-config persistent \
  --region us-east-1

# Deploy individual MCP servers (robot skills)
agentcore runtime deploy \
  --name robot-navigate-mcp \
  --file neuraflow/agentcore/navigate_server.py \
  --protocol mcp \
  --region us-east-1
```

---

### 2.2 AgentCore Gateway

**Purpose**: Unified, secure endpoint for tool discovery and execution

#### Key Capabilities

**1. Security Guard**
- Manages OAuth authorization
- Validates user and agent identities
- IAM-based access control
- Credential injection per tool

**2. Translation Layer**
- Converts MCP requests → API calls
- Converts MCP requests → Lambda invocations
- No need to manage protocol versions
- Automatic request/response formatting

**3. Composition**
- Combines multiple APIs into single MCP endpoint
- Aggregates Lambda functions
- Unified tool catalog
- Single entry point for agents

**4. Secure Credential Exchange**
- Stores credentials in AWS Secrets Manager
- Handles token refresh (OAuth)
- Per-tool credential injection
- Agents don't handle secrets directly

**5. Semantic Tool Selection**
- Agents search for tools semantically
- "move robot to location" → finds `navigate` tool
- Scales to 1000s of tools
- Reduces prompt size (don't need to list all tools)
- Reduces latency (focused tool set)

**6. Infrastructure Manager**
- Serverless (no servers to manage)
- Auto-scaling
- Built-in observability
- Audit logging

#### Gateway Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    AGENT REQUEST                         │
│  "I need to move robot MAV-01 to location B3"           │
└──────────────────────┬──────────────────────────────────┘
                       │
        ┌──────────────▼─────────────────┐
        │   AGENTCORE GATEWAY             │
        ├─────────────────────────────────┤
        │  1. Authenticate (IAM/OAuth)    │
        │  2. Semantic search: "move"     │
        │     → finds "navigate" tool     │
        │  3. Inject credentials          │
        │  4. Translate to MCP call       │
        │  5. Route to target server      │
        └──────────────┬──────────────────┘
                       │
        ┌──────────────▼──────────────────┐
        │  NAVIGATE MCP SERVER             │
        │  (AgentCore Runtime)             │
        │                                  │
        │  Receives MCP CallTool request   │
        │  Executes navigation logic       │
        │  Returns result via MCP protocol │
        └──────────────────────────────────┘
```

#### 1-Click Integrations

Pre-built integrations for popular services:
- **Salesforce**: CRM operations
- **Slack**: Messaging, notifications
- **Jira**: Issue tracking, project management
- **Asana**: Task management
- **Zendesk**: Customer support
- More being added

#### Supported Input Types

Gateway can convert these to MCP tools:
1. **OpenAPI specifications** (REST APIs)
2. **Smithy models** (AWS service APIs)
3. **AWS Lambda functions** (serverless functions)
4. **Existing MCP servers** (pass-through)

#### Gateway Creation Example

```bash
# Create gateway
agentcore gateway create \
  --name robot-skills-gateway \
  --region us-east-1

# Add Lambda function as MCP tool
agentcore gateway add-tool \
  --gateway robot-skills-gateway \
  --lambda-arn arn:aws:lambda:us-east-1:123456:function:navigate-robot \
  --tool-name navigate

# Add MCP server
agentcore gateway add-tool \
  --gateway robot-skills-gateway \
  --mcp-server robot-navigate-mcp \
  --tool-name navigate

# Enable semantic search
agentcore gateway enable-semantic-search \
  --gateway robot-skills-gateway
```

---

### 2.3 AgentCore Memory

**Purpose**: Short-term and long-term memory for agents

#### Features

**Short-Term Memory**
- Per-session context
- Conversation history
- Working state
- Cleared after session ends

**Long-Term Memory**
- Persistent across sessions
- User preferences
- Historical interactions
- Agent learning data

**Semantic Retrieval**
- Vector-based search
- Context-aware recall
- Relevance scoring

#### Pricing Components
1. **Short-term**: Per raw event created
2. **Long-term storage**: Per stored memory record (monthly average)
3. **Long-term retrieval**: Per retrieve request

#### Use Cases for RobotSkillOrchestrator
- Store operator preferences
- Remember past task patterns
- Cache robot capabilities
- Alternative to custom TraceRepository (but we'll keep both)

---

### 2.4 AgentCore Identity

**Purpose**: Authentication and authorization for agents

#### Features

**Inbound Authentication**
- Verify agent/user identity
- Corporate SSO integration (Okta, Entra ID, Cognito)
- Multi-tenancy support
- Role-based access control

**Outbound Authentication**
- OAuth flows to third-party services
- API key management
- Token refresh handling
- Secure credential storage (Secrets Manager)

**Identity Types**
1. **User-delegated**: Agent acts on behalf of user
2. **Autonomous**: Agent uses its own credentials

#### Security Model
```
User → Corporate IdP → AgentCore Identity → Agent
                                               ↓
                            [Agent uses credentials to call tools]
                                               ↓
                            Third-party API (Slack, GitHub, etc.)
```

---

### 2.5 AgentCore Observability

**Purpose**: Tracing, debugging, monitoring

#### Features

**Agent Reasoning Visualization**
- See agent decision-making process
- Step-by-step execution trace
- Tool invocation timeline
- Model interactions

**Built-in Dashboards**
- Pre-configured CloudWatch dashboards
- Agent performance metrics
- Tool usage statistics
- Error rates

**Integration with CloudWatch**
- Automatic log shipping
- Custom metrics
- Alarms and notifications
- Long-term retention

**Trace Visualization**
- Execution path
- Timing breakdown
- Resource consumption
- Error propagation

#### Observability Setup

```bash
# Enable observability (automatic)
agentcore observability enable \
  --runtime robot-orchestrator \
  --gateway robot-skills-gateway

# View dashboard
# AWS Console → AgentCore → Observability → robot-orchestrator
```

---

### 2.6 AgentCore Browser & Code Interpreter

**Additional Tools for Agents**

#### AgentCore Browser
- Agents can interact with websites
- Headless browser environment
- Web scraping, form filling, testing
- Works with Amazon Nova Act

```python
# Agent can browse websites
result = await agent.use_tool("browser", {
    "action": "navigate",
    "url": "https://warehouse-inventory.example.com",
    "extract": ["current_stock", "location_status"]
})
```

#### AgentCore Code Interpreter
- Secure Python sandbox
- File operations
- Data analysis
- Chart generation
- No risk to host system

```python
# Agent can execute Python code
result = await agent.use_tool("code_interpreter", {
    "code": "import pandas as pd; df = pd.read_csv('traces.csv'); df.describe()"
})
```

---

## 3. Model Context Protocol (MCP) Integration

### What is MCP?

**Model Context Protocol** is an open protocol for connecting AI agents to tools, data sources, and other agents.

**Key Concepts**:
- **Tools**: Functions agents can call (like robot skills)
- **Resources**: Data agents can access
- **Prompts**: Template prompts for agents
- **Servers**: Services that expose tools/resources via MCP

### MCP in AgentCore

AgentCore has **native MCP support**:
1. **MCP Servers**: Can be deployed to AgentCore Runtime
2. **MCP Gateway**: AgentCore Gateway speaks MCP protocol
3. **MCP Tools**: Automatic tool registration and discovery

### MCP Server Structure

```python
# MCP Server for Robot Navigation
from fastapi import FastAPI
from pydantic import BaseModel
from bedrock_agentcore.runtime import BedrockAgentCoreApp

app = BedrockAgentCoreApp()

# Define MCP tool
navigate_tool = {
    "name": "navigate",
    "description": "Navigate mobile robot to warehouse location",
    "input_schema": {
        "type": "object",
        "properties": {
            "robot_id": {"type": "string"},
            "target_location": {"type": "string"},
            "path_strategy": {"type": "string", "enum": ["safest", "fastest"]}
        },
        "required": ["robot_id", "target_location"]
    }
}

# MCP endpoints (auto-generated by AgentCore)
# GET  /mcp/v1/list_tools → Returns [navigate_tool]
# POST /mcp/v1/call_tool  → Executes tool

@app.mcp_tool
async def navigate(robot_id: str, target_location: str, path_strategy: str = "safest"):
    """Execute navigation via RobotSimulator or real robot"""
    result = await robot_simulator.navigate(
        robot_id=robot_id,
        target_location=target_location,
        path_strategy=path_strategy
    )
    return {
        "success": result["success"],
        "distance_meters": result["distance"],
        "duration_seconds": result["duration"]
    }

if __name__ == "__main__":
    app.run()
```

### MCP Protocol Flow

```
ExecutionAgent
    │
    ├─ Discovers tools via Gateway
    │  GET /gateway/tools?semantic_query="move robot"
    │  Response: [{"name": "navigate", "server": "robot-navigate-mcp"}]
    │
    └─ Calls tool via Gateway
       POST /gateway/tools/navigate/call
       {
           "robot_id": "MAV-01",
           "target_location": "B3",
           "path_strategy": "safest"
       }
           │
           ├─ Gateway translates to MCP
           │  POST /mcp/v1/call_tool
           │  {
           │      "tool_name": "navigate",
           │      "arguments": {...}
           │  }
           │
           └─ MCP Server executes
              navigate_mcp_server.navigate(...)
              Returns MCP-formatted response
```

---

## 4. Pricing Model

### AgentCore Runtime Pricing

**Consumption-Based Model**:
- Charge per second of **active CPU usage**
- Billing includes:
  1. CPU time (only when actively processing)
  2. Peak memory consumed
- **I/O wait time is FREE** (30-70% savings vs traditional compute)
- 1-second minimum billing

**Example Calculation**:
```
Task execution: 60 seconds total
  - Active CPU: 20 seconds
  - I/O wait (LLM response): 40 seconds

Traditional compute: Charged for 60 seconds
AgentCore Runtime: Charged for 20 seconds (67% savings!)
```

**Cost Estimation**:
- ~$0.0001-0.0005 per second of active CPU (varies by region)
- Memory: ~$0.000001 per MB-second
- For typical agent workload: **$15-30/month**

### AgentCore Gateway Pricing

**Pay-Per-Use Model**:
- Charged per MCP operation:
  - `ListTools` request
  - `CallTool` request
  - `Ping` request
- Charged per semantic search query
- Charged per tool indexed for semantic search

**Pricing**:
- ~$0.00001 per operation (very low)
- Semantic search: ~$0.0001 per query
- Tool indexing: One-time cost per tool

**Data Egress**:
- Internal AWS: Free
- To customer VPC: $0.006/GB
- To internet: Standard AWS egress rates

**Cost Estimation**:
- 10K tool calls/day = ~$3/month
- Semantic search 1K queries/day = ~$3/month
- **Total Gateway: $5-10/month**

### AgentCore Memory Pricing

**Three Components**:
1. **Short-term**: ~$0.0001 per event created
2. **Long-term storage**: ~$0.01 per record per month
3. **Long-term retrieval**: ~$0.0001 per request

**Cost Estimation**:
- 1000 short-term events/day = ~$3/month
- 10K long-term records = ~$100/month
- 1000 retrievals/day = ~$3/month
- **Total Memory (if used): $0-20/month** (depends on usage)

### Supporting Infrastructure

**Not included in AgentCore pricing**:
- **RDS PostgreSQL**: db.t4g.micro free tier (1st year), then ~$15/month
- **S3**: ~$2-5/month for execution traces
- **DynamoDB**: Free tier (1st year), then ~$3/month
- **CloudWatch**: Included via AgentCore Observability

### Free Tier

**New AWS Customers**:
- **$200 in AgentCore credits** (covers 3-6 months of moderate usage)
- No charge for **AWS Agent Registry** (during preview)
- AgentCore harness: No extra charge

### Total Monthly Cost Estimate (RobotSkillOrchestrator)

| Component | Monthly Cost |
|-----------|--------------|
| AgentCore Runtime | $15-30 |
| AgentCore Gateway | $5-10 |
| AgentCore Memory (optional) | $0-5 |
| RDS PostgreSQL | $0-15 (free 1st year) |
| S3 (traces) | $2-5 |
| DynamoDB | $0-3 (free 1st year) |
| CloudWatch | $0 (included) |
| **TOTAL** | **$22-68/month** |

**With $200 free credits**: First **3-6 months free**

---

## 5. Comparison: AgentCore vs Alternatives

### AgentCore vs AWS Lambda

| Feature | AgentCore Runtime | AWS Lambda |
|---------|------------------|------------|
| **Max execution time** | 8 hours | 15 minutes |
| **Session state** | Persistent filesystem | Ephemeral |
| **Streaming** | Bidirectional WebSocket | HTTP only |
| **Agent-specific observability** | Built-in | Manual setup |
| **MCP support** | Native | Manual implementation |
| **Pricing** | Active CPU only | All time |
| **Best for** | Long-running agents | Short functions |

**Verdict**: AgentCore Runtime is purpose-built for agents; Lambda for short functions.

### AgentCore vs AWS App Runner

| Feature | AgentCore Runtime | AWS App Runner |
|---------|------------------|----------------|
| **Pricing model** | Consumption-based | Always-on containers |
| **I/O wait** | FREE | Charged |
| **Agent features** | Built-in (MCP, observability) | Manual |
| **Session isolation** | MicroVM per session | Shared container |
| **Scaling** | Auto (per session) | Container-based |
| **Best for** | Agent workloads | General web apps |

**Verdict**: AgentCore is 30-70% cheaper for agent workloads with I/O wait.

### AgentCore vs ECS/EKS

| Feature | AgentCore Runtime | ECS/EKS |
|---------|------------------|---------|
| **Management** | Fully managed | Self-managed |
| **Setup complexity** | CLI/SDK | Complex (task definitions, services, load balancers) |
| **Observability** | Built-in | Manual (CloudWatch, X-Ray setup) |
| **Auth** | Built-in (Identity) | Manual (IAM, OAuth) |
| **MCP support** | Native | Manual |
| **Cost** | Consumption-based | Always-on instances |
| **Best for** | Rapid agent deployment | Full control, large scale |

**Verdict**: AgentCore eliminates weeks of infrastructure work.

### AgentCore Gateway vs API Gateway

| Feature | AgentCore Gateway | API Gateway |
|---------|------------------|-------------|
| **MCP translation** | Automatic | Manual |
| **Semantic search** | Built-in | Not available |
| **Tool composition** | Built-in | Manual routing |
| **OAuth handling** | Built-in | Manual (Lambda authorizers) |
| **Agent-specific** | Yes | General purpose |
| **Pricing** | Per operation | Per request |

**Verdict**: AgentCore Gateway is purpose-built for agents; API Gateway for general APIs.

---

## 6. Integration with Existing Code

### How AgentCore Works with LangGraph

**Minimal Changes Required**:

```python
# BEFORE (Phase 2 - Local)
from langgraph.graph import StateGraph

workflow = StateGraph(OrchestratorState)
workflow.add_node("orchestrator", orchestrator_agent)
workflow.add_node("perception", perception_agent)
# ... add all 7 nodes
workflow.add_edge(START, "orchestrator")
# ... add all edges
graph = workflow.compile()

# Run locally
result = graph.invoke({"user_instruction": "Pick red actuators..."})
```

```python
# AFTER (Phase 3 - AgentCore)
from langgraph.graph import StateGraph
from bedrock_agentcore.runtime import BedrockAgentCoreApp  # ADD THIS

app = BedrockAgentCoreApp()  # ADD THIS

workflow = StateGraph(OrchestratorState)
# ... same workflow construction
graph = workflow.compile()

@app.entrypoint  # ADD THIS DECORATOR
def handler(event, context):
    result = graph.invoke(event)
    return result

if __name__ == "__main__":
    app.run()  # ADD THIS (for local testing)
```

**That's it!** Just 3 additions:
1. Import `BedrockAgentCoreApp`
2. Wrap with `@app.entrypoint` decorator
3. Add `app.run()` for local testing

### How AgentCore Works with Groq

**No Changes Required**:

```python
# Your existing Groq integration works unchanged
from groq import Groq

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

response = client.chat.completions.create(
    model="mixtral-8x7b-32768",
    messages=[{"role": "user", "content": "Decompose this task..."}]
)
```

AgentCore doesn't care about your LLM choice. Use Groq, Claude, Gemini, or any other.

### How AgentCore Works with Existing MCP Implementation

**Your Phase 2 MCP code can be reused**:

```python
# Phase 2: Local MCP Server
from neuraflow.mcp.tools import navigate_tool, pick_tool
from neuraflow.mcp.server import RobotSkillsMCPServer

server = RobotSkillsMCPServer(tools=[navigate_tool, pick_tool, ...])
result = server.call_tool("navigate", {"robot_id": "MAV-01", ...})
```

**Phase 3: Split into individual AgentCore MCP servers**:

```python
# neuraflow/agentcore/navigate_server.py
from bedrock_agentcore.runtime import BedrockAgentCoreApp
from neuraflow.mcp.tools import navigate_tool
from neuraflow.simulator import RobotSimulator

app = BedrockAgentCoreApp()
simulator = RobotSimulator()

@app.mcp_tool(definition=navigate_tool)
async def navigate(robot_id: str, target_location: str, path_strategy: str = "safest"):
    # Reuse existing simulator logic
    result = await simulator.navigate(
        robot_id=robot_id,
        target_location=target_location,
        path_strategy=path_strategy
    )
    return result

if __name__ == "__main__":
    app.run()
```

**Deployment**:
```bash
agentcore runtime deploy \
  --name robot-navigate-mcp \
  --file neuraflow/agentcore/navigate_server.py \
  --protocol mcp
```

---

## 7. Benefits for RobotSkillOrchestrator

### ✅ Production-Grade Out of the Box
- **No infrastructure code**: No ECS, EKS, load balancers, auto-scaling groups
- **No auth code**: IAM, OAuth handled by AgentCore Identity
- **No observability setup**: Built-in tracing, dashboards, alarms
- **No scaling config**: Auto-scales per session

**Time Saved**: ~2-3 weeks of infrastructure work

### ✅ Native MCP Support
- **No custom HTTP wrappers**: MCP protocol built-in
- **Tool discovery**: Semantic search for tools
- **Tool composition**: Combine multiple tools in gateway
- **Standard contracts**: Input/output schemas enforced

**Time Saved**: ~1 week of MCP implementation

### ✅ Framework Agnostic
- **Your LangGraph code works as-is**: Minimal decorators
- **Your Groq LLM unchanged**: Model flexibility
- **Your database code unchanged**: Direct connections work

**Time Saved**: ~0 weeks (no rewrite needed!)

### ✅ Cost Optimized
- **I/O wait is free**: 30-70% savings vs traditional compute
- **No pre-allocation**: Only pay for what you use
- **$200 free credits**: 3-6 months free

**Cost Saved**: ~$30-50/month vs ECS/App Runner

### ✅ Interview-Ready Features
- **Production deployment**: "Deployed on AWS AgentCore Runtime"
- **Semantic tool discovery**: "Agents discover tools contextually"
- **MicroVM isolation**: "Session-level security with microVMs"
- **8-hour execution**: "Supports complex multi-robot workflows"
- **Consumption-based pricing**: "Cost-optimized with active CPU billing"

**Interview Impact**: Demonstrates knowledge of cutting-edge AWS services

---

## 8. Limitations and Considerations

### Current Limitations

**1. Service Maturity**
- AgentCore is relatively new (launched 2024-2025)
- Documentation still evolving
- Some features in preview

**Mitigation**: Use well-documented features (Runtime, Gateway, MCP)

**2. Vendor Lock-In**
- AgentCore is AWS-specific
- Migration to other clouds requires rewrite

**Mitigation**: Keep business logic separate from AgentCore wrappers

**3. Regional Availability**
- Not available in all AWS regions yet
- May have higher latency from some locations

**Mitigation**: Use us-east-1 (most features available)

**4. Cost Unpredictability**
- Consumption-based pricing can vary
- Need to monitor costs closely

**Mitigation**: Set up CloudWatch cost alarms, use $200 free credits

### When NOT to Use AgentCore

**1. Simple REST APIs**
- If you just need basic HTTP endpoints, use API Gateway + Lambda
- AgentCore is overkill for non-agent workloads

**2. Batch Processing**
- If you have batch jobs (not interactive agents), use AWS Batch
- AgentCore optimized for real-time agent interactions

**3. Multi-Cloud Strategy**
- If you need to deploy on GCP/Azure, AgentCore won't work
- Consider cloud-agnostic containers (Kubernetes)

**4. Extreme Cost Sensitivity**
- If every dollar matters, self-hosted may be cheaper (but more work)
- AgentCore convenience comes with managed service premium

---

## 9. Recommendations for Phase 3

### ✅ What to Deploy to AgentCore

**1. LangGraph Workflow** (7 agents)
- Deploy as single AgentCore Runtime instance
- Protocol: A2A (Agent-to-Agent)
- Memory: Persistent filesystem
- Streaming: WebSocket enabled

**2. Robot Skills** (6 MCP servers)
- Deploy each as separate AgentCore Runtime instance
- Protocol: MCP
- Tools: navigate, pick, place, inspect, load_machine, unload_machine
- Register in AgentCore Gateway

**3. AWS Tools** (1 MCP server)
- Deploy as AgentCore Runtime instance
- Tools: store_trace (S3), get_state (DynamoDB), update_state (DynamoDB)
- Register in AgentCore Gateway

### ✅ What to Keep Outside AgentCore

**1. PostgreSQL Database**
- Keep on RDS or Neon (free tier)
- AgentCore agents connect directly
- Reason: Managed database better than hosting in Runtime

**2. Frontend (React)**
- Keep on Vercel (free)
- Connects to AgentCore via WebSocket
- Reason: Vercel optimized for frontend

**3. S3 + DynamoDB**
- Standard AWS services (not AgentCore-specific)
- Used for traces and state
- Reason: Cost-effective storage

### ✅ Gateway Configuration

**Register all tools in single Gateway**:
1. 6 robot skills (MCP servers)
2. 3 AWS tools (S3, DynamoDB)
3. Enable semantic search
4. Configure IAM auth

**Gateway benefits**:
- ExecutionAgent has single endpoint
- Semantic tool discovery works
- Cost tracking per tool
- Rate limiting per tool

---

## 10. Next Steps

### Immediate Actions

**1. Create AWS Account** (if not exists)
- Sign up at aws.amazon.com
- Enable Bedrock services
- Get $200 AgentCore credits

**2. Install AgentCore CLI**
```bash
npm install -g @aws/agentcore
pip install bedrock-agentcore
```

**3. Transform Existing Code**
- Add `BedrockAgentCoreApp` wrapper to LangGraph workflow
- Split existing MCP server into 6 individual servers
- Test locally with `app.run()`

**4. Deploy to AgentCore**
- Deploy LangGraph workflow to Runtime
- Deploy 6 MCP servers to Runtime
- Create Gateway and register tools
- Test end-to-end

**5. Integrate in ExecutionAgent**
- Update ExecutionAgent to call Gateway
- Enable semantic tool discovery
- Add error handling for Gateway calls

### Timeline Estimate

- **Day 1**: Code transformation (6 hours)
- **Day 2**: Local testing (4 hours)
- **Day 3**: AgentCore deployment (4 hours)
- **Day 4**: Gateway integration (4 hours)
- **Day 5**: Testing + demo (6 hours)

**Total**: ~24 hours over 5 days

---

## 11. References

### Official Documentation
- **AgentCore Home**: https://docs.aws.amazon.com/bedrock-agentcore/
- **AgentCore Developer Guide**: https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/
- **AgentCore API Reference**: https://docs.aws.amazon.com/bedrock-agentcore/latest/APIReference/
- **AgentCore Samples**: https://github.com/awslabs/amazon-bedrock-agentcore-samples

### Getting Started Guides
- **AgentCore Runtime**: https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-get-started-cli.html
- **AgentCore Gateway**: https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/gateway-quick-start.html
- **MCP Integration**: https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/mcp-getting-started.html

### GitHub Resources
- **AgentCore CLI**: https://github.com/aws/agentcore-cli
- **AgentCore Python SDK**: https://github.com/aws/bedrock-agentcore-sdk-python
- **AgentCore Samples**: https://github.com/awslabs/amazon-bedrock-agentcore-samples

### Pricing
- **Pricing Page**: https://aws.amazon.com/bedrock/agentcore/pricing/
- **FAQ**: https://aws.amazon.com/bedrock/agentcore/faqs/

### Model Context Protocol
- **MCP Specification**: https://spec.modelcontextprotocol.io/
- **MCP Servers**: https://github.com/modelcontextprotocol/servers

---

## 12. Conclusion

**AWS Bedrock AgentCore is the ideal deployment platform for RobotSkillOrchestrator Phase 3.**

**Key Reasons**:
1. ✅ **Purpose-built for multi-agent systems** (our exact use case)
2. ✅ **Native MCP support** (our tool/skill protocol)
3. ✅ **Framework agnostic** (keeps our LangGraph code)
4. ✅ **Model flexible** (keeps our Groq + Gemini LLMs)
5. ✅ **Production-grade** (security, observability, scaling out of the box)
6. ✅ **Cost-effective** (consumption-based, $200 free credits)
7. ✅ **Minimal code changes** (just decorators)
8. ✅ **Interview-ready** (cutting-edge AWS service knowledge)

**Confidence Level**: ⭐⭐⭐⭐⭐ (5/5)

**Recommendation**: Proceed with AgentCore-based Phase 3 implementation.

---

**Document Status**: ✅ Complete
**Last Updated**: 2026-05-27
**Next Review**: After Phase 3 Day 1 (code transformation complete)
