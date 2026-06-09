# Free-Tier Multi-Agent System Visualization

This document maps the current RobotSkillOrchestrator codebase to a deployable
multi-agent architecture that can start on free-tier services.

Verified service assumptions: 2026-05-30. Free tiers change often; re-check the
linked pricing pages before production use.

## Current Codebase Shape

```mermaid
flowchart TB
    operator["Operator / UI"] --> api["FastAPI app\nneuraflow/orchestrator/main.py"]
    api --> tasks["TaskRepository\ncreate task state"]
    api --> robots["RobotRepository\nrobot status"]

    subgraph workflow["LangGraph workflow\nneuraflow/agents/workflow.py"]
        orch["OrchestratorAgent\nparse intent + route"]
        perception["PerceptionAgent\ncontext + telemetry + vision"]
        planner["PlanningAgent\ntask decomposition"]
        skill["SkillDiscoveryAgent\nmatch steps to skills"]
        safety["SafetyAgent\nconstraints + approval gate"]
        approval["Human approval node"]
        exec["ExecutionAgent\nMCP tool dispatch"]
        feedback["FeedbackAgent\noperator feedback + learning"]

        orch --> perception
        orch --> planner
        perception --> planner
        planner --> skill
        skill --> safety
        safety -->|safe| exec
        safety -->|approval needed| approval
        approval -->|approved| exec
        approval -->|denied| feedback
        exec --> feedback
    end

    subgraph llm["Model providers"]
        groq["Groq\nintent + planning"]
        gemini["Gemini\nvision / multimodal"]
    end

    subgraph data["Persistence"]
        pg["Postgres + pgvector\nrobots, skills, tasks, traces"]
        trace["TraceRepository\nfleet learning data"]
    end

    subgraph mcp["Skill execution layer"]
        localMcp["Local MCP server\nneuraflow/mcp/server.py"]
        gateway["Optional MCP Gateway\nneuraflow/agentcore/*"]
        tools["Robot skill tools\nnavigate, pick, place,\ninspect, load, unload"]
        sim["Robot simulator\nneuraflow/simulator"]
    end

    workflow --> groq
    workflow --> gemini
    tasks --> pg
    robots --> pg
    workflow --> pg
    feedback --> trace
    trace --> pg
    exec --> localMcp
    exec --> gateway
    localMcp --> tools
    gateway --> tools
    tools --> sim
```

## Runtime Request Flow

```mermaid
sequenceDiagram
    participant U as Operator
    participant API as FastAPI / API Gateway
    participant LG as LangGraph Workflow
    participant LLM as Groq / Gemini
    participant DB as Postgres / pgvector
    participant MCP as MCP Skill Services
    participant R as Robot Simulator / Fleet

    U->>API: Natural language task
    API->>DB: Persist task
    API->>LG: Start workflow state
    LG->>LLM: Parse intent and generate plan
    LG->>DB: Read robot, skill, constraint context
    LG->>LG: Perception -> Planning -> Skill Discovery
    LG->>LG: Safety validation and approval routing
    LG->>MCP: Dispatch approved skill calls
    MCP->>R: Execute navigate / pick / place / inspect
    R-->>MCP: Skill result
    MCP-->>LG: Execution result
    LG->>DB: Store trace and learning insight
    LG-->>API: Final state
    API-->>U: Status, progress, result
```

## Free-Tier Target Architecture

```mermaid
flowchart TB
    user["Operator browser"] --> web["Frontend\nVercel Hobby or Cloudflare Pages"]
    web --> edge["Thin edge API\nCloudflare Worker or API Gateway"]

    edge --> core["Python orchestration service\nFastAPI + LangGraph\nAWS Lambda container or small free-tier host"]

    subgraph agents["Multi-agent core"]
        a1["Orchestrator"]
        a2["Perception"]
        a3["Planner"]
        a4["Skill Discovery"]
        a5["Safety"]
        a6["Execution"]
        a7["Feedback / Learning"]
        a1 --> a2 --> a3 --> a4 --> a5 --> a6 --> a7
    end

    core --> agents

    subgraph freeModels["Free / low-cost model layer"]
        groqFree["Groq API\nprimary text reasoning"]
        geminiFree["Gemini Developer API\nvision + fallback reasoning"]
    end

    subgraph freeData["Free-tier data layer"]
        neon["Neon Postgres Free\nSQLAlchemy + pgvector"]
        upstash["Upstash Redis Free\ncache, locks, rate state"]
        s3["S3 Free Tier or local trace export\nexecution artifacts"]
    end

    subgraph skillServices["Robot skill services"]
        nav["navigate service"]
        pick["pick service"]
        place["place service"]
        inspect["inspect service"]
        machine["load / unload service"]
        sim["Robot simulator now\nreal robot adapters later"]
    end

    subgraph obs["Free observability"]
        langfuse["Langfuse Hobby\nLLM traces"]
        sentry["Sentry Developer\nerrors + traces"]
    end

    agents --> groqFree
    agents --> geminiFree
    core --> neon
    core --> upstash
    a7 --> s3
    a6 --> nav
    a6 --> pick
    a6 --> place
    a6 --> inspect
    a6 --> machine
    nav --> sim
    pick --> sim
    place --> sim
    inspect --> sim
    machine --> sim
    core --> langfuse
    core --> sentry
```

## AgentCore Integration Using Free-Tier-Friendly Features

AgentCore should be integrated as a deployment and tool-routing layer, not as a
replacement for the current LangGraph workflow. The current codebase already has
the right seams:

- `neuraflow/agents/workflow.py`: keep the seven-agent LangGraph workflow.
- `neuraflow/agentcore/workflow_app.py`: deploy the workflow to AgentCore
  Runtime through the `AgentFactory` construction path.
- `neuraflow/agentcore/*_mcp_server.py`: deploy robot skills as AgentCore MCP
  runtimes.
- `neuraflow/agentcore/mcp_gateway_client.py`: route execution calls through
  AgentCore Gateway when `USE_MCP_GATEWAY=true`.

```mermaid
flowchart TB
    user["Operator / frontend"] --> runtime["AgentCore Runtime\nrobot-orchestrator-workflow"]

    subgraph workflow2["Existing LangGraph workflow"]
        orch2["Orchestrator"]
        perceive2["Perception"]
        plan2["Planner"]
        discover2["Skill Discovery"]
        validate2["Safety"]
        execute2["Execution"]
        learn2["Feedback / Learning"]
        orch2 --> perceive2 --> plan2 --> discover2 --> validate2 --> execute2 --> learn2
    end

    runtime --> workflow2

    execute2 --> gateway2["AgentCore Gateway\nMCP tool router"]

    subgraph mcpRuntimes["AgentCore Runtime MCP servers"]
        nav2["robot-navigate-mcp"]
        pick2["robot-pick-mcp"]
        place2["robot-place-mcp"]
        inspect2["robot-inspect-mcp"]
        load2["robot-load-machine-mcp"]
        unload2["robot-unload-machine-mcp"]
        awstools2["aws-tools-mcp\ntrace + robot state tools"]
    end

    gateway2 --> nav2
    gateway2 --> pick2
    gateway2 --> place2
    gateway2 --> inspect2
    gateway2 --> load2
    gateway2 --> unload2
    gateway2 --> awstools2

    subgraph registry2["AgentCore Registry"]
        skillCatalog["Robot skill catalog\nMCP servers, tools, metadata"]
    end

    discover2 --> skillCatalog
    gateway2 --> skillCatalog

    subgraph guardrails2["AgentCore controls"]
        identity2["Identity\nno extra AgentCore charge when used through Runtime/Gateway"]
        policy2["Policy\nallow/deny tool actions"]
        observe2["Observability\nCloudWatch-backed traces/logs"]
    end

    runtime --> identity2
    gateway2 --> policy2
    runtime --> observe2
    gateway2 --> observe2
```

### What To Use First

| AgentCore feature | Use in this project | Free-tier posture |
|---|---|---|
| Runtime | Host `robot-orchestrator-workflow` and optionally each MCP skill server | Consumption billed, but new AWS accounts may use Free Tier credits. Keep CPU/memory small and terminate idle sessions. |
| Gateway | Route `ExecutionAgent` calls to MCP tools | Consumption billed per MCP operation. Use only for deployed demos; local MCP remains cheaper for development. |
| Registry | Store/search robot skills, MCP servers, and agent metadata | Strong fit: first 5,000 records, 1,000,000 Search calls, and 2,000,000 Get/List calls per month are free. |
| Identity | Scoped access to AWS and third-party resources | No additional charge when used through AgentCore Runtime or Gateway. |
| Policy | Enforce tool allow/deny rules before execution | Charged per authorization request. Use for high-risk tools such as `load_machine` and `unload_machine`, not every low-risk simulator call at first. |
| Observability | Trace/debug agent workflow through CloudWatch | CloudWatch costs apply. Start with sampled traces and keep Langfuse/Sentry as the cheaper default until deployment is stable. |
| Memory | Managed short-term and long-term agent memory | Not free for regular use. Keep current `TraceRepository` + Postgres first. |
| Code Interpreter | Sandboxed code execution for optimization tasks | Consumption billed. Avoid unless a planner genuinely needs dynamic computation. |
| Browser Tool | Cloud browser automation | Consumption billed. Not relevant to robot orchestration MVP. |
| Evaluations | Continuous quality checks for agent behavior | Consumption billed. Use offline pytest/deepeval-style checks first. |
| Optimization | Prompt/tool-description recommendations | Recommendations are free during public preview; experiments consume underlying services. Use after traces exist. |

## AgentCore Integration Steps

1. Keep the workflow adapter aligned with the local workflow.
   `workflow_app.py` creates `AgentFactory(...)` and passes that into
   `MultiAgentWorkflow(agent_factory)`.

2. Keep local mode as the default.
   Run `ExecutionAgent(use_mcp=True, use_gateway=False)` for development so MCP
   skill calls stay in-process and cost-free.

3. Add deployed mode behind environment variables.
   Use `USE_MCP_GATEWAY=true` and `MCP_GATEWAY_URL=...` only in the AgentCore
   runtime environment.

4. Deploy the main workflow to AgentCore Runtime.
   Package `neuraflow/agentcore/workflow_app.py` as the single orchestrator
   runtime. Keep memory/CPU modest and rely on active-consumption billing.

5. Deploy MCP skill runtimes selectively.
   Start with `navigate`, `pick`, `place`, and `inspect`. Add `load_machine`
   and `unload_machine` after Policy rules are in place.

6. Register tools in AgentCore Gateway and Registry.
   Gateway handles invocation routing; Registry becomes the cloud skill catalog
   that can later back `SkillDiscoveryAgent`.

7. Wire `SkillDiscoveryAgent` to Registry as a fallback.
   Keep Postgres as source-of-truth for now. Add registry search when a skill is
   not found locally or when running in deployed demo mode.

8. Add Policy only to risky tools first.
   Example policy intent: allow `navigate`, `pick`, `place`, and `inspect` for
   simulator tasks; require deny/approval path for machine interaction unless
   safety validation has passed and operator approval is present.

9. Keep managed Memory out of the first deployment.
   Use existing traces in Postgres/S3. Move to AgentCore Memory only when there
   is a clear need for managed long-term personalization across sessions.

10. Enable Observability with sampling.
    Send only workflow-level spans and tool-call failures initially to control
    CloudWatch ingestion and retention costs.

## Service Mapping

| Concern | Current code | Free-tier target | Notes |
|---|---|---|---|
| API | FastAPI in `neuraflow/orchestrator/main.py` | AWS Lambda container, Render-style free host, or another small Python host | Cloudflare Workers are useful as an edge gateway, but the Python LangGraph service should stay in Python. |
| Agent orchestration | `MultiAgentWorkflow` with LangGraph | Same code, packaged as a service | Keep LangGraph in-process until workload requires external queues. |
| Model reasoning | `GroqClient` | Groq free start tier | Good primary model for low-latency intent/planning. |
| Vision / multimodal | `GeminiClient` | Gemini Developer API free tier | Use for image analysis and as a backup reasoning model. |
| SQL state | SQLAlchemy repositories | Neon Postgres Free with pgvector | Best fit for existing schema and vector fields. |
| Cache / rate limits | Not central yet | Upstash Redis Free | Add request dedupe, task locks, token budgets, and simple queues. |
| Skill dispatch | Local MCP client/server | MCP skill services as Lambda functions or small HTTP services | Start with one service per skill category only when deployment complexity is worth it. |
| Fleet state | Postgres simulator data | Postgres first, optional DynamoDB later | Avoid splitting state until the simulator or real telemetry needs faster writes. |
| Traces | `TraceRepository` | Postgres initially, S3 for large artifacts | Store compact traces in DB; export bulky traces/logs to object storage. |
| Observability | Sentry/Langfuse dependencies in `pyproject.toml` | Sentry Developer + Langfuse Hobby | Add instrumentation after API and workflow are stable. |

## Recommended Free-Tier Build Order

1. Stabilize the current local path: FastAPI -> LangGraph -> MCP -> simulator.
2. Package the Python orchestration service as one deployable unit.
3. Move Postgres to Neon Free and keep pgvector enabled.
4. Add Upstash Redis only for concrete needs: lock, cache, rate limit, or queue.
5. Split MCP skill services only after the monolith path works end to end.
6. Add Langfuse and Sentry once the request path is stable enough to observe.

## Implementation Notes From Code Reading

```mermaid
flowchart LR
    factory["AgentFactory\nexpected by MultiAgentWorkflow"] --> wf["MultiAgentWorkflow(agent_factory)"]
    repos["Repositories + LLM clients"] --> factory
    agentcore["AgentCore adapter\nneuraflow/agentcore/workflow_app.py"] -. currently passes repos directly .-> wf
    fix["Fix adapter by constructing AgentFactory first"] --> wf
```

The main local workflow expects an `AgentFactory`. The AgentCore adapter follows
that same construction path, which keeps local and deployed workflow wiring
consistent.

## Source Checks For Free-Tier Choices

- Vercel Hobby is for personal, non-commercial use: https://vercel.com/pricing
- Cloudflare Workers Free has a 100,000 requests/day account limit and 10 ms CPU
  time per HTTP request: https://developers.cloudflare.com/workers/platform/limits/
- Neon Free includes 100 CU-hours per project and scale-to-zero behavior:
  https://neon.com/pricing
- Upstash Redis has a Free plan and pay-as-you-go option:
  https://upstash.com/pricing
- Gemini Developer API has a Free tier for developers and small projects:
  https://ai.google.dev/gemini-api/docs/pricing
- Groq pricing page exposes "Try Groq for Free":
  https://groq.com/pricing
- Langfuse Hobby is free without a credit card:
  https://langfuse.com/pricing
- Sentry Developer is free for one user:
  https://sentry.io/pricing/
- AgentCore pricing is consumption-based; Registry includes monthly free
  allowances, Identity is no extra charge through Runtime/Gateway, and Runtime
  active billing excludes I/O wait when no background process is running:
  https://aws.amazon.com/bedrock/agentcore/pricing/
