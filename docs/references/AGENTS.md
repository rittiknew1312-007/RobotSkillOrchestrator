# AGENTS.md

This file provides guidance to Codex (Codex.ai/code) when working with code in this repository.

## Project Overview

**NeuraFlow**: A multi-agent cognitive orchestration prototype for NEURA-style warehouse and manufacturing workcells. The system translates natural-language and multimodal operator requests into safe, executable robot skill plans for logistics, machine-tending, and quality-inspection workflows.

**Core Challenge**: Decompose high-level human goals into multi-step robotic execution, coordinate specialized sub-agents and robot skills through explicit A2A handoffs, expose tools and operational context through MCP, validate safety constraints, handle failures, and provide real-time feedback—all while maintaining observability and capturing execution traces for continuous learning.

**Demo Scenario**: A warehouse operator says "Pick red actuator housings from shelf B3, inspect for label damage, move approved items to CNC Cell 3, load the machine if idle, and palletize rejected items. Aisle A2 may be blocked." The system understands intent, checks robot state, interprets visual context, plans the task, validates safety, executes through mocked robot APIs, and streams progress back to the operator.

---

## Planned Architecture

### 1. Multi-Agent System

The orchestration layer is decomposed into specialized agents, each with a clear responsibility:

- **Main Conversational Orchestrator**: Central agent receiving user instructions. Maintains task state, coordinates workflow, asks clarifying questions only when needed.
- **Perception & Context Agent**: Consumes multimodal inputs (camera image, object list, machine status, robot telemetry, inventory). Uses VLM or mocked perception JSON.
- **Task Planning Agent**: Converts user goals into structured execution plans with steps, constraints, and safety checks.
- **Skill Registry Agent**: Maps planned steps to available robot skills. Maintains a registry of skill metadata (inputs, outputs, robot types, safety requirements).
- **Safety & Feasibility Agent**: Validates plans before execution (human presence, aisle blockage, battery status, machine state, weight limits, approval requirements).
- **Execution Agent**: Dispatches approved actions through MCP tool adapters to mocked robot endpoints backed by FastAPI services.
- **Feedback & Recovery Agent**: Streams real-time updates to operator, handles exceptions, reroutes tasks, requests human approval when confidence is low.
- **Learning & Trace Agent**: Stores execution traces, failed plans, successful skills, object variations into vector database for fleet-wide learning.
- **Memory Agent**: Manages short-term task state, episodic execution memory, semantic retrieval memory, skill usage memory, safety memory, and cost/quality memory.
- **Agent Skill Library**: Reusable `SKILL.md` workflow packages for planning, safety validation, skill mapping, recovery, authorization review, cost optimization, and trace analysis.
- **Cost & Quality Governance Agent**: Tracks token spend, routes requests to the right model tier, enforces budgets, evaluates quality guardrails, and flags high-cost flows for optimization.
- **Authorization & Policy Agent**: Enforces operator, agent, MCP tool, robot skill, data, and approval permissions before sensitive actions execute.
- **A2A Protocol Layer**: Standardizes agent-to-agent messages, task delegation, state handoff, status updates, and failure escalation between specialized agents.
- **MCP Tool & Context Layer**: Exposes robot skills, warehouse state, machine status, inventory, trace retrieval, and approval tools to agents through MCP servers instead of ad hoc tool wiring.

### 2. Tech Stack

#### Reasoning Layer
- **LangGraph**: Multi-agent orchestration (open source, supports hierarchical and human-in-the-loop patterns)
- **Agent Skills (`SKILL.md`)**: Provider-neutral workflow instructions, examples, scripts, and reusable procedures for agents.
- **A2A (Agent-to-Agent)**: Protocol boundary for structured delegation and communication between specialized agents
- **MCP (Model Context Protocol)**: Tool and context interface for robot skills, databases, perception feeds, and operator approval actions
- **Groq**: Default hosted LLM provider for free-tier fast inference where rate limits are sufficient.
- **Google AI Studio / Gemini API**: Free-tier option for multimodal/VLM and perception experiments.
- **Hugging Face Inference Providers**: Free-credit/open-model fallback for hosted open-source model inference.
- **Local open-source models**: Ollama, llama.cpp, vLLM, or Hugging Face Transformers for demos that can run on available local hardware.
- **Jina AI**, **Cohere**, or local `sentence-transformers`: Embeddings selected by free-tier availability and quality tests.
- **Amazon Bedrock** or **Vertex AI Model Garden**: Upgrade path only when free-tier credits, governance, or model availability justify use.

#### Interface Layer
- **React** with **Vite**: Frontend for operator UI, task monitoring, approvals, and trace review
- **FastAPI**: Backend API layer, MCP host endpoints, and robot skill service simulation
- **WebSocket or SSE**: Real-time operator feedback stream from the orchestrator to the React UI

#### Data Layer
- **PostgreSQL + pgvector**: Preferred open-source database and vector search foundation for the project.
- **Supabase** or **Neon** free-tier Postgres: Default shared-demo database when cloud persistence is needed.
- **Local PostgreSQL + pgvector**: Default local development database when matching production behavior matters.
- **SQLite**: Acceptable only for the smallest local demos or tests where vector search is not required.
- **Qdrant Cloud free tier**: Optional dedicated vector store if pgvector is not enough for retrieval experiments.

#### Memory Layer
- **Short-term state**: LangGraph state and in-process memory for active workflow execution.
- **Task memory**: PostgreSQL tables for current tasks, plans, approvals, robot state snapshots, and execution status.
- **Episodic memory**: Execution traces stored in PostgreSQL and embedded into pgvector for similar-task retrieval.
- **Semantic memory**: Skill descriptions, warehouse layouts, failure patterns, standard procedures, and reusable lessons stored in pgvector.
- **Skill memory**: Usage statistics, success rates, failure modes, required approvals, and compatibility metadata for robot skills and agent skills.
- **Safety memory**: Safety incidents, denied actions, blocked zones, approval history, and recurring constraint violations.
- **Cost and quality memory**: Token/cost metrics, model routing outcomes, cache hit rates, quality scores, and rollback decisions.
- **Free-tier rule**: Use PostgreSQL + pgvector first; use Qdrant free tier or AgentCore Memory only when free allocation/credits cover the demo and there is a specific retrieval need.

#### Cloud Services
Default deployment profile: **free-tier cloud with local fallback**. The prototype should be deployable publicly using only free tiers, free credits, or open-source self-hosted components. Paid managed services require explicit approval and budget tracking.

Free-tier default:
- **LLM and embeddings**: Groq free tier for fast text inference, Gemini API free tier for VLM/perception experiments, Jina/Cohere free tiers or local `sentence-transformers` for embeddings, and local open-source models where practical.
- **Backend compute**: Fly.io, Render, Railway, or similar free/low-cost container hosting for FastAPI, LangGraph workers, MCP servers, A2A gateway, and mocked robot services. Keep Docker Compose as the local fallback.
- **Frontend hosting**: Vercel/Netlify/free static hosting for the React + Vite operator UI.
- **Database**: Supabase or Neon free-tier PostgreSQL with pgvector where available; local PostgreSQL + pgvector for development.
- **Vector memory**: pgvector first. Qdrant Cloud free tier only if a dedicated vector store is useful for the demo.
- **Events and background jobs**: In-process queues or free Redis provider first. Avoid paid SQS/EventBridge/Pub/Sub until durable cloud events are required.
- **Realtime feedback**: FastAPI SSE/WebSocket in the backend process.
- **Object storage**: Local filesystem or free-tier object storage. Avoid paid S3/Cloud Storage unless artifact sharing requires it.
- **Auth**: Local JWT/dev users or a free hosted auth tier. Use enterprise identity only when required.
- **Observability**: Free Langfuse/Opik, Sentry free tier, backend logs, and cost telemetry.
- **CI/CD**: GitHub Actions free tier with usage limits monitored.

AWS free-tier/credits path:
- **AgentCore Registry and Gateway**: Use only if the free tier/preview usage covers the demo and it materially improves the story around governed skills, MCP tools, discovery, and authorization.
- **Amazon Bedrock**: Use only within free credits or explicit budget approval; otherwise keep Groq/Gemini/local models as the default.
- **S3, Lambda, DynamoDB, SQS, CloudWatch**: Consider only if they remain inside free tier and replace a more complex self-hosted component.
- **IoT Greengrass / IoT Core / ECS Fargate / RDS / Aurora**: Treat as production upgrade services, not the default free-tier prototype.

Google Cloud free-tier/credits path:
- **Gemini API / Google AI Studio**: Use free tier for VLM/perception and selected text reasoning experiments.
- **Cloud Run**: Use only if scale-to-zero free allocation or credits cover the backend.
- **Pub/Sub, Cloud Storage, Cloud SQL, AlloyDB, Vertex AI**: Treat as upgrade services unless credits/free allocations cover the demo.

Provider decision rule:
- Start with free hosted services plus local Docker Compose, not enterprise managed services.
- Prefer open-source and provider-neutral components: LangGraph, FastAPI, MCP, A2A, `SKILL.md`, PostgreSQL/pgvector, Docker, OpenTofu.
- Use **AWS AgentCore** for product skills only when it stays inside free-tier/preview limits or when interview/demo value justifies the small cost.
- Use **Google Agents CLI/Gemini Skills** only as a coding accelerator, not as a production runtime dependency.
- Keep AWS and GCP adapters available, but avoid locking the core app to either provider.

#### Infrastructure
- **Docker**: Containerize all services (edge agent, cloud orchestrator, robot skill services)
- **Vercel**, **Netlify**, or static hosting: React frontend hosting
- **Fly.io** or **Render**: Free/cheap backend hosting
- **Docker Compose**: Default local runtime for the full prototype.
- **OpenTofu**: Infrastructure as code only when moving beyond local/free-tier deployment.
- **GitHub Actions**: CI/CD pipeline with usage limits monitored.

#### Tool Layer
- **Tavily**: Optional AI-native web search through free-tier calls.
- **Firecrawl**: Optional web crawling/scraping through free-tier calls.
- **FastMCP / MCP Python SDK**: Open-source way to expose robot skills, warehouse context, approvals, and trace tools.
- **AWS AgentCore Gateway**: Optional managed MCP-compatible gateway only if free-tier/credits cover the demo.

#### Observability & Quality
- **Langfuse** or **Opik**: LLM tracing and evaluation (free tier)
- **Arize Phoenix** or internal telemetry: Cost, token, retrieval, latency, and quality analytics
- **Sentry**: Error tracking (free tier)
- **Ruff**: Python linting
- **MyPy**: Type checking

#### Security & Authorization
- **Identity provider**: OIDC/OAuth2 for operator login, service identity, and machine-to-machine tokens.
- **Policy engine**: RBAC/ABAC policies for UI actions, backend routes, A2A delegation, MCP tools, robot skills, database rows, trace retrieval, and approval authority.
- **Secrets management**: Store API keys, robot credentials, signing keys, and database credentials outside source control.
- **Audit logging**: Record who requested, delegated, approved, denied, or executed each sensitive action with correlation IDs.

#### Cost Governance
- **Minimal-spend default**: Prefer local execution, free tiers, scale-to-zero services, and mocked integrations until real usage proves a paid managed service is necessary.
- **Cost measurement**: Track cost per request, cost per successful task, input/output tokens, prompt size, retrieved context size, tool calls, retry rate, latency, and cost by intent.
- **Quality guardrails**: Monitor task completion, answer accuracy, operator feedback, escalation rate, safety failure rate, latency, and drop-off rate before and after optimization.
- **Deterministic bypass**: Use APIs, templates, and rule-based handlers for simple status checks, known policies, navigation, account data, and other flows that do not need LLM reasoning.
- **Model routing**: Route simple FAQ, classification, and extraction to smaller models or cached responses; reserve frontier models for high-risk, ambiguous, sensitive, or complex reasoning.
- **Token optimization**: Shorten prompts, trim unused instructions, summarize history, improve RAG precision, cap outputs, reduce unnecessary retries/tool calls, and enforce token budgets per use case.
- **Caching**: Use prompt caching for stable system/tool/policy context and tightly scoped application or semantic caching for safe non-personal content. User-specific answers require permission, freshness, and TTL controls.
- **Batch processing**: Move offline work such as document processing, eval runs, embeddings, conversation summarization, and pre-computation to async or batch APIs where latency is not user-facing.
- **RAG lifecycle management**: Remove stale vectors, delete unused collections, tune chunk count, monitor retrieval quality versus cost, and consider smaller embeddings or quantization only when retrieval cost is meaningful.
- **Safe rollout**: Validate against golden datasets, shadow traffic, small A/B rollouts, quality/cost dashboards, and fast rollback.
- **Trade-off communication**: Document where savings come from and the quality risks of smaller models, caching, routing complexity, fine-tuning, and batch processing.

#### Optional Robotics Simulation
- **NVIDIA Isaac Sim** (optional, for visual task simulation)
- Simple 2D warehouse simulator (Python-based) for rapid prototyping

---

## Development Commands

### Setup
```bash
# Install dependencies
poetry install

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Set up environment variables
cp .env.example .env
# Fill in API keys: GROQ_API_KEY, ANTHROPIC_API_KEY, etc.
```

### Running the System Locally

#### Multi-Agent Orchestrator
```bash
# Run the main LangGraph orchestrator
python -m neuraflow.orchestrator.main

# Or with debug logging
LOGLEVEL=DEBUG python -m neuraflow.orchestrator.main
```

#### FastAPI Robot Skill Services
```bash
# Start simulated robot skill API services
uvicorn neuraflow.skills.api:app --reload --port 8000

# Start specific robot service (e.g., MAV)
python -m neuraflow.skills.mav_service --port 8001
```

#### Frontend
```bash
# Navigate to React frontend directory and start Vite dev server
cd frontend
npm run dev
# Visits http://localhost:3000
```

#### Full Stack (Docker)
```bash
# Build all services
docker-compose build

# Start entire system
docker-compose up

# View logs for a specific service
docker-compose logs -f orchestrator
docker-compose logs -f api
docker-compose logs -f frontend
```

### Testing

```bash
# Run all tests
pytest tests/

# Run tests for a specific module
pytest tests/agents/test_planner.py -v

# Run with coverage
pytest --cov=neuraflow tests/

# Run integration tests (requires docker-compose up)
pytest tests/integration/

# Test a single agent in isolation
python -m pytest tests/agents/test_orchestrator.py::test_conversation_flow -v
```

### Linting & Type Checking

```bash
# Lint with Ruff
ruff check neuraflow/

# Fix linting issues
ruff check --fix neuraflow/

# Type checking with MyPy
mypy neuraflow/

# Format with Black
black neuraflow/
```

### Database

```bash
# Run migrations
alembic upgrade head

# Create a new migration
alembic revision --autogenerate -m "Add skill_registry table"

# Reset database (development only)
python -m neuraflow.db.reset
```

### Tracing & Observability

```bash
# View LLM traces in Langfuse UI
# Navigate to https://cloud.langfuse.com and log in

# Tail Sentry errors
# Navigate to https://sentry.io and select this project

# View local trace logs
tail -f logs/trace.log
```

---

## Directory Structure

```
neuraflow/
├── orchestrator/           # Main conversational agent & workflow coordinator
│   ├── main.py            # Entry point
│   ├── graph.py           # LangGraph workflow definition
│   ├── state.py           # Task state schema
│   └── tools.py           # Agent tools (task decomposition, planning)
│
├── protocols/             # Protocol adapters and message contracts
│   ├── a2a.py             # Agent-to-agent message envelopes and handoffs
│   └── mcp.py             # MCP client/server wiring for agent tools
│
├── agent_skills/          # Portable SKILL.md workflow packages for agents
│   ├── warehouse-task-planning/
│   │   └── SKILL.md
│   ├── robot-safety-validation/
│   │   └── SKILL.md
│   ├── failure-recovery/
│   │   └── SKILL.md
│   ├── authorization-policy-review/
│   │   └── SKILL.md
│   └── cost-optimization/
│       └── SKILL.md
│
├── agents/                # Specialized sub-agents
│   ├── perception.py      # Multimodal context understanding
│   ├── planner.py         # Task planning agent
│   ├── skill_registry.py  # Skill mapping & routing
│   ├── safety.py          # Safety & feasibility validation
│   ├── executor.py        # Action dispatch
│   ├── feedback.py        # Real-time updates & recovery
│   ├── learning.py        # Trace storage & fleet learning
│   ├── memory.py          # Short-term, episodic, semantic, skill, safety memory
│   ├── cost_governance.py # Cost telemetry, model routing, quality guardrails
│   └── authorization.py   # Authorization checks and policy decisions
│
├── skills/                # Simulated robot skill APIs
│   ├── api.py             # FastAPI service
│   ├── mav_service.py     # MAV robot skills
│   ├── maira_service.py   # MAiRA robot skills
│   ├── 4ne1_service.py    # 4NE1 robot skills
│   └── schemas.py         # Skill input/output contracts
│
├── mcp_servers/           # MCP servers exposing tools/context to agents
│   ├── robot_tools.py     # Robot action tools backed by skill APIs
│   ├── warehouse_context.py # Layout, inventory, machine state, telemetry
│   └── approval_tools.py  # Human approval and escalation tools
│
├── auth/                  # Identity, authorization, and audit controls
│   ├── identity.py        # OIDC/JWT validation and service identities
│   ├── policies.py        # RBAC/ABAC policy definitions and checks
│   ├── scopes.py          # Permission scopes for UI, MCP, A2A, robots, data
│   └── audit.py           # Authorization and execution audit events
│
├── models/                # Data models & schemas
│   ├── skill.py           # Skill registry schema
│   ├── task.py            # Task & execution plan
│   ├── robot.py           # Robot state & telemetry
│   ├── trace.py           # Execution trace & logging
│   └── memory.py          # Memory records, summaries, embeddings, retention rules
│
├── db/                    # Database layer
│   ├── connection.py      # PostgreSQL connection & pgvector setup
│   ├── migrations/        # Alembic migrations
│   └── queries.py         # SQL queries & ORM operations
│
├── vector_store/          # Vector embeddings & similarity search
│   ├── embeddings.py      # Cohere/Jina embedding client
│   ├── store.py           # Qdrant or pgvector operations
│   └── trace_store.py     # Execution trace retrieval
│
├── memory/                # Durable memory stores and summarization
│   ├── short_term.py      # Active task memory adapters
│   ├── episodic.py        # Execution trace summaries and retrieval
│   ├── semantic.py        # Procedures, layouts, lessons, and knowledge retrieval
│   ├── skill_memory.py    # Skill success/failure statistics and compatibility
│   ├── safety_memory.py   # Safety incidents, denials, approvals, blocked zones
│   └── retention.py       # TTL, redaction, summarization, and deletion policies
│
├── optimization/          # Cost and quality optimization utilities
│   ├── model_router.py    # Cost-aware model selection and fallback rules
│   ├── prompt_budget.py   # Prompt, context, and output token budgets
│   ├── cache.py           # Prompt/application/semantic cache policies
│   └── evals.py           # Golden dataset, shadow, and A/B evaluation helpers
│
├── cloud/                 # Provider adapters and deployment profiles
│   ├── aws/               # Bedrock, ECS/Fargate, IoT, RDS, S3, SQS/EventBridge
│   ├── gcp/               # Vertex AI, Cloud Run, Pub/Sub, AlloyDB/Cloud SQL
│   └── providers.py       # Cloud-neutral provider interfaces
│
├── infra/                 # OpenTofu/Terraform infrastructure
│   ├── aws/
│   └── gcp/
│
├── frontend/              # React + Vite operator UI
│   ├── src/
│   ├── components/
│   ├── views/
│   ├── lib/               # API client, stream client, state management
│   └── public/
│
├── tests/
│   ├── agents/            # Unit tests for each agent
│   ├── skills/            # Skill API tests
│   ├── integration/       # End-to-end workflow tests
│   └── fixtures/          # Mock data, mocked robot responses
│
├── docker-compose.yml     # Local development environment
├── Dockerfile             # Main service container
├── pyproject.toml         # Python dependencies (Poetry)
├── .env.example           # Environment template
└── AGENTS.md              # This file
```

---

## Key Design Patterns

### 1. Agent Communication via LangGraph State and A2A
Each agent reads/writes to a shared task state graph, while cross-agent delegation uses A2A-style message envelopes. State includes:
- User instruction & clarifications
- Parsed intent & context
- Current plan & execution step
- Robot state & telemetry
- Safety checks & approvals
- Execution trace & feedback

A2A messages should include sender, receiver, task intent, required inputs, produced outputs, confidence, status, correlation ID, and failure or escalation metadata.

### 2. MCP as the Tool and Context Boundary
Agents access external capabilities through MCP servers wherever practical. MCP tools should cover:
- Robot skill discovery and action dispatch
- Warehouse layout, blocked aisles, machine state, inventory, and robot telemetry
- Human approval requests and operator decisions
- Trace lookup, similar-task retrieval, and learning feedback

The orchestrator can still call internal Python functions for pure planning logic, but robot actions and mutable operational context should be exposed through MCP adapters so the tool surface remains inspectable and replaceable.

### 3. Agent Skills vs Robot Skills
Use "skills" in two distinct ways:
- **Agent skills** are portable `SKILL.md` packages that teach an agent how to perform a repeatable workflow. They contain instructions, examples, checklists, prompts, and optional scripts. They should not directly control robots.
- **Robot skills** are executable domain capabilities such as `navigate`, `pick`, `inspect_label`, `load_machine`, and `palletize`. They are registered in the Skill Registry and exposed to agents through MCP tools.

Provider strategy:
- Keep the canonical agent skill format provider-neutral with `SKILL.md` so it can be used by Codex-style agents, Claude-style agents, or other agent runtimes with minimal adaptation.
- For the deployed product architecture, model robot capabilities as discoverable product skills. The zero-cost default is the local Skill Registry plus MCP server metadata; AWS AgentCore Registry/Gateway may be used as the managed skills layer only while it fits free-tier/preview limits or approved credits.
- Use AWS AgentCore skills to strengthen the production architecture story when available: the conversational agent searches a governed registry, selects a robot capability, validates safety and authorization, then invokes an MCP-compatible gateway.
- Use Google Agents CLI/Gemini Skills only as coding-assistant accelerators for development, scaffolding, evals, deployment guidance, and Gemini API experiments. They should not be runtime dependencies for the NeuraFlow product.
- Use MCP as the runtime execution boundary for tools, APIs, robot skills, data access, and approvals.
- Use A2A for capability discovery, delegation, and cross-agent status exchange.

Where agent skills should be used:
- **Planner Agent**: `warehouse-task-planning` for decomposing goals into steps and constraints.
- **Safety Agent**: `robot-safety-validation` for safety, feasibility, and approval checks.
- **Skill Registry Agent**: `skill-mapping` for matching planned steps to robot skills and MCP tools.
- **Execution Agent**: `failure-recovery` for retries, fallbacks, reroutes, and abort conditions.
- **Authorization Agent**: `authorization-policy-review` for permission and approval decisions.
- **Cost Governance Agent**: `cost-optimization` for routing, token budgeting, caching, and rollout checks.
- **Learning Agent**: `trace-analysis` for summarizing outcomes and extracting reusable lessons.

### 4. Layered Authorization
Authorization is enforced at every boundary, not only at the frontend. Each request should carry an authenticated principal, roles, scopes, tenant or site context, correlation ID, and approval authority where applicable.

Authorization layers:
- **React UI**: Shows only actions the operator can perform, but never relies on UI hiding as enforcement.
- **FastAPI backend**: Validates OIDC/JWT tokens, request scopes, tenant/site access, and route-level permissions.
- **A2A delegation**: Checks whether the sending agent may delegate that task type to the receiving agent and whether the receiving agent may access the requested context.
- **MCP tools**: Enforces per-tool and per-argument authorization before exposing context or executing actions.
- **Robot skills**: Requires capability-specific permission, safety clearance, robot/workcell access, and approval for hazardous or irreversible actions.
- **Data and vector store**: Applies row-level or metadata-level filtering for tenant, site, role, task, trace sensitivity, and retention policy.
- **Caching**: Keys cache entries by authorization context for user-specific data; avoids shared cache for sensitive personalized outputs.
- **Human approvals**: Verifies that the approver has the required authority for the action, robot, site, and risk level.
- **Observability**: Redacts secrets and sensitive data while preserving authorization decisions, denials, approvals, and execution audit trails.

Default stance: deny by default, least privilege for agents and tools, short-lived credentials, explicit escalation paths, and auditable policy decisions.

### 5. Skill Registry as a Schema
Robots expose skills as JSON contracts:
```json
{
  "skill": "inspect_label",
  "robot_types": ["MAiRA", "4NE1"],
  "inputs": ["image", "part_id", "inspection_standard"],
  "outputs": ["pass", "fail", "confidence", "defect_reason"],
  "required_scopes": ["robot.inspect", "quality.read"],
  "requires_human_approval_below_confidence": 0.85
}
```

The Skill Registry Agent matches planned steps to available skills, ensuring compatibility and safety.

### 6. Robot API Endpoints as Mock Services
Each simulated robot exposes FastAPI endpoints. MCP robot tools wrap these endpoints so agents call stable tool contracts rather than directly depending on HTTP details:
```
POST /robots/{robot_id}/actions/navigate
POST /robots/{robot_id}/actions/pick
POST /robots/{robot_id}/actions/inspect
POST /robots/{robot_id}/actions/load_machine
```

The Execution Agent dispatches actions through MCP tools and polls for status through the same tool layer.

### 7. Layered Memory Architecture
Memory is split by lifespan and risk so the system can learn without leaking sensitive or stale context into the wrong task.

Memory types:
- **Short-term memory**: Active LangGraph state for the current operator request, current plan, robot state, approvals, and transient context. It should be discarded or summarized after task completion.
- **Task memory**: Durable task records in PostgreSQL for active and recently completed workflows, including plan versions, execution step status, operator decisions, and robot telemetry snapshots.
- **Episodic memory**: Completed execution traces, failures, recoveries, reroutes, and human approvals. Summaries are embedded for similar-task retrieval.
- **Semantic memory**: Stable knowledge such as warehouse layout facts, robot capability descriptions, SOPs, inspection standards, known blocked routes, and recurring lessons.
- **Skill memory**: Per-skill usage history, success rate, failure reasons, compatible robot types, required approvals, latency, and cost.
- **Safety memory**: Safety denials, incidents, near misses, low-confidence inspections, blocked zones, and policy escalations.
- **Cost/quality memory**: Model routing decisions, token spend, cache behavior, answer quality, task completion, and rollback outcomes.

Storage defaults:
- Use PostgreSQL tables for structured memory.
- Use pgvector for semantic and episodic retrieval.
- Use summarization before embedding long traces.
- Use local/in-process memory only for active task state.
- Use Qdrant Cloud free tier only if pgvector is not sufficient for the demo.
- Use AWS AgentCore Memory only if free-tier/credits cover it and it adds clear product-story value.

Memory governance:
- Every memory record must include tenant/site/task metadata, sensitivity level, source, timestamp, retention policy, and authorization scope.
- User-specific or safety-sensitive memory must never be returned from a shared cache or cross-tenant retrieval.
- Stale robot state must not be treated as current context; live robot telemetry always wins over memory.
- Safety denials and human approvals should be auditable and retained longer than routine traces.
- Cost and quality memory should drive routing changes only after evaluation on a golden dataset.

The Learning Agent uses memory retrieval to:
- Surface past similar tasks
- Suggest improvements
- Flag recurring failure patterns
- Improve skill selection and recovery
- Support continuous learning across the fleet

### 8. Human-in-the-Loop Safety Approval
Low-confidence operations (e.g., defect detection < 85%) trigger a human approval request. The Feedback Agent streams a message to the operator UI. The orchestrator waits for approval before proceeding.

### 9. Cost-Aware Reasoning and Quality Guardrails
The system must measure cost and quality before optimizing. Every LLM or tool-mediated flow should emit telemetry for tokens, model, latency, retries, tool calls, retrieved context size, cache hit/miss, intent, task outcome, and estimated cost.

Cost optimization should follow this priority:
- First remove unnecessary LLM calls through deterministic APIs, rules, and templates.
- Then route by complexity, risk, and confidence so smaller models handle simple work and frontier models handle high-risk or ambiguous decisions.
- Then reduce token waste through prompt cleanup, context summarization, tighter RAG retrieval, output caps, and retry limits.
- Then apply prompt caching and carefully scoped application caching.
- Use batch processing only for offline workloads where user-facing latency is not affected.

Any cost reduction must be gated by quality metrics such as task completion, answer accuracy, operator feedback, escalation rate, safety failure rate, latency, and drop-off rate.

---

## API Contracts

### Main Orchestrator Endpoint
```
POST /orchestrate
{
  "user_instruction": "Pick red actuator housings from shelf B3, inspect for label damage...",
  "context": {
    "warehouse_layout": {...},
    "robot_fleet": [...],
    "blocked_aisles": ["A2"]
  }
}

Response (streaming):
{
  "status": "planning",
  "message": "Understanding your request...",
  "task_id": "task-123"
}
...
{
  "status": "executing",
  "current_step": "navigate_to_shelf_B3",
  "robot": "MAV-01",
  "message": "MAV-01 is rerouting because Aisle A2 is blocked."
}
...
{
  "status": "awaiting_approval",
  "message": "MAiRA-02 detected label damage with 78% confidence. Proceed?",
  "options": ["approve", "reject", "inspect_manually"]
}
...
{
  "status": "completed",
  "summary": "6/10 items approved for CNC loading. 4 palletized as rejected.",
  "execution_trace_id": "trace-456"
}
```

### Robot Skill Endpoint
```
POST /robots/{robot_id}/actions/{skill_name}
{
  "inputs": {
    "target_location": "B3",
    "object_filter": {"color": "red", "type": "actuator_housing"}
  },
  "priority": "urgent",
  "timeout_seconds": 30
}

Response:
{
  "action_id": "action-789",
  "status": "executing",
  "estimated_completion": "2025-05-23T14:32:00Z"
}

GET /robots/{robot_id}/actions/{action_id}
Response:
{
  "action_id": "action-789",
  "status": "completed",
  "outputs": {
    "items_picked": 8,
    "items_with_label_damage": 1,
    "confidence": 0.92
  },
  "telemetry": {
    "duration_seconds": 15,
    "battery_percent": 65
  }
}
```

---

## Development Workflow

1. **Understand Intent**: Read user instruction and extract goals, objects, constraints, priorities.
2. **Authenticate & Authorize**: Validate the operator or service identity, scopes, tenant/site access, and permission to initiate the requested workflow.
3. **Exchange Agent Context**: Use A2A message envelopes for delegation between perception, planning, safety, execution, feedback, and learning agents, preserving authorization context.
4. **Route Reasoning Cost**: Classify complexity and risk; bypass the LLM, use a smaller model, use cache, or escalate to a frontier model as appropriate.
5. **Load Agent Skills**: Select relevant `SKILL.md` workflow packages for planning, safety, authorization, recovery, cost optimization, and trace analysis.
6. **Plan**: Decompose goal into ordered steps using LLM + structured prompting. Validate steps align with available robot skills.
7. **Authorize Plan & Context**: Check whether each planned data read, agent handoff, MCP tool, robot skill, and approval request is permitted.
8. **Validate Safety**: Check all constraints (human presence, aisle blockage, robot battery, machine idle, weight limits, approvals).
9. **Route to Robot Skills**: Match each step to a robot skill contract and resolve callable MCP tools.
10. **Execute via MCP**: Dispatch approved actions through MCP robot tools backed by FastAPI skill services after final per-tool authorization.
11. **Monitor & Adapt**: Poll execution status. If a robot reroutes, update telemetry. If a robot skill fails, use recovery skills to choose fallback or ask a human.
12. **Gather Feedback**: Stream progress, request approvals, log exceptions to the React operator UI.
13. **Write Memory**: Persist structured task memory, summarized episodic memory, skill outcomes, safety decisions, and cost/quality metrics with retention and authorization metadata.
14. **Trace, Learn & Optimize**: Store execution outcome, authorization decisions, agent skill usage, robot skill usage, decision points, token/cost metrics, cache behavior, and quality outcomes for fleet learning and cost optimization.

---

## Common Development Tasks

### Adding a New Robot Skill
1. Define the skill contract in `neuraflow/models/skill.py`
2. Add the skill endpoint to the corresponding robot service (e.g., `neuraflow/skills/mav_service.py`)
3. Expose the skill as an MCP tool in `neuraflow/mcp_servers/robot_tools.py`
4. Define required scopes, robot/workcell constraints, approval requirements, and audit fields in `neuraflow/auth/policies.py`
5. Register it in the Skill Registry (update seed data or migration)
6. Add tests in `tests/skills/`, `tests/mcp_servers/`, and authorization tests for allowed/denied calls
7. Update the Task Planning Agent's tool list if a new capability is needed

### Adding a New Agent Skill
1. Create a new folder under `neuraflow/agent_skills/` with a `SKILL.md` file.
2. Define when the skill should be used, required inputs, expected outputs, constraints, and examples.
3. Add any supporting scripts, templates, fixtures, or evaluation examples inside the skill folder.
4. Register the skill in the agent skill loader so the orchestrator can select it by intent, agent role, risk, and task phase.
5. Ensure the skill references MCP tools and robot skills by contract name, not by provider-specific implementation details.
6. Add tests for skill selection, prompt assembly, expected outputs, and interactions with authorization, cost routing, and safety checks.

### Using Coding Assistant Skills
1. Use Google Agents CLI Skills, Gemini Skills, Codex skills, or Claude Code skills only to accelerate development work.
2. Keep generated code and project-local `SKILL.md` files in the repository; do not require a specific coding assistant at runtime.
3. Prefer coding skills for ADK/Gemini experiments, eval scaffolding, deployment docs, observability setup, and SDK-specific best practices.
4. Treat external coding skills as developer tooling dependencies, not product architecture dependencies.

### Adding a New Sub-Agent
1. Create `neuraflow/agents/my_agent.py` with an agent function
2. Define input/output schema in `neuraflow/models/`
3. Define its A2A message contract in `neuraflow/protocols/a2a.py`
4. Define which agent skills, A2A message types, context fields, MCP tools, memory types, and trace data the agent may access
5. Integrate into `neuraflow/orchestrator/graph.py` as a node
6. Add edges to the graph workflow
7. Test in isolation in `tests/agents/test_my_agent.py`, then in integration

### Adding or Changing Memory
1. Classify the memory type: short-term, task, episodic, semantic, skill, safety, or cost/quality.
2. Define the structured schema in `neuraflow/models/memory.py` and database migrations.
3. Define embedding behavior only for memory that benefits from similarity search.
4. Add authorization metadata, sensitivity level, source, TTL/retention policy, and redaction rules.
5. Add retrieval filters so tenant, site, role, task, and safety scope are always enforced.
6. Add tests for write, retrieve, summarize, redact, expire, and cross-tenant denial behavior.

### Debugging a Task Failure
1. Check execution trace in vector DB: `query_traces(task_id)`
2. Review LLM reasoning in Langfuse (check message history & tool calls)
3. Check robot telemetry in `GET /robots/{robot_id}/status`
4. Review MCP tool calls and A2A handoff logs for failed delegation or malformed tool arguments
5. Review model routing, cache decisions, token budgets, retry counts, and quality guardrail outcomes
6. Review authorization decisions, missing scopes, denied context access, invalid approver authority, and audit correlation IDs
7. Review safety checks in the plan (was a constraint violated?)
8. If low confidence, check the VLM input in Perception Agent

### Adding Authorization Policy
1. Define the principal type: operator, supervisor, engineer, service account, agent, robot, or external system.
2. Define scopes and attributes: tenant, site, zone, workcell, robot, skill, data class, task risk, shift, and approval authority.
3. Add policy checks in `neuraflow/auth/policies.py` and call them from FastAPI routes, A2A handlers, MCP tools, data access, and robot skill execution.
4. Emit audit records for allow, deny, approval, escalation, and execution decisions.
5. Add tests for positive access, denied access, cross-tenant isolation, stale tokens, cache isolation, and privilege escalation attempts.

### Optimizing LLM Cost
1. Measure current spend and identify the highest-cost intents or workflows.
2. Define the quality baseline using task completion, accuracy, feedback, escalation, safety, latency, and drop-off metrics.
3. Remove unnecessary LLM calls with deterministic APIs, tools, and templates.
4. Add or tune model routing with fallback to frontier models or human support for low-confidence/high-risk cases.
5. Reduce prompt, chat history, RAG context, output, retry, and tool-call token waste.
6. Apply prompt caching and safe application caching with strict user, permission, freshness, and TTL boundaries.
7. Move offline workloads to async batch processing.
8. Clean up RAG data lifecycle if vector storage or retrieval cost is material.
9. Roll out through golden datasets, shadow tests, small A/B cohorts, monitoring, and fast rollback.
10. Communicate trade-offs clearly before enforcing new routing, caching, or model policies.

### Deploying to Production
1. Ensure all tests pass: `pytest`
2. Build Docker images: `docker-compose build`
3. Deploy the lowest-cost cloud profile that satisfies the demo: free static frontend hosting, free-tier backend hosting, and free-tier Postgres/pgvector first.
4. Keep Docker Compose as the local fallback and demo recovery path.
5. Use paid cloud services only when the prototype needs public uptime, real device connectivity, shared state, or compliance controls.
6. If AWS/GCP is required, use existing credits/free allocations before technical preference.
7. Provision only the required resources from `infra/aws/` or `infra/gcp/` using OpenTofu.
8. Run migrations: `alembic upgrade head`
9. Use AgentCore Registry/Gateway only when free-tier/preview limits or approved credits cover it.
10. Monitor spend, logs, Sentry, and Langfuse/Opik dashboards; set budget alerts before enabling paid services.

---

## External Service Configuration

Before running the system, ensure these environment variables are set in `.env`:

```bash
# LLM & Embeddings
GROQ_API_KEY=...            # or ANTHROPIC_API_KEY for Codex
COHERE_API_KEY=...          # For embeddings
ANTHROPIC_API_KEY=...       # If using Codex models

# Cloud profile
CLOUD_PROVIDER=free-tier    # free-tier, local, aws, or gcp
CLOUD_COST_MODE=zero-dollar # zero-dollar, minimal, balanced, or production
MONTHLY_CLOUD_BUDGET_USD=0
AWS_REGION=us-east-1
AWS_BEDROCK_MODEL_ID=...
AWS_BEDROCK_EMBEDDING_MODEL_ID=...
AWS_AGENTCORE_ENABLED=false
AWS_AGENTCORE_REGISTRY_ID=...
AWS_AGENTCORE_GATEWAY_ID=...
GCP_PROJECT_ID=...
GCP_REGION=us-central1
VERTEX_MODEL_ID=...
VERTEX_EMBEDDING_MODEL_ID=...
GEMINI_API_KEY=...
GROQ_API_KEY=...
JINA_API_KEY=...

# Databases
DATABASE_URL=postgresql://user:pass@localhost:5432/neuraflow
POSTGRES_URL=postgresql://user:pass@localhost:5432/neuraflow
QDRANT_API_KEY=...          # If using Qdrant Cloud
QDRANT_URL=...              # Qdrant endpoint

# Observability
LANGFUSE_PUBLIC_KEY=...
LANGFUSE_SECRET_KEY=...
SENTRY_DSN=...

# Authorization
OIDC_ISSUER_URL=...
OIDC_AUDIENCE=neuraflow-api
AUTHZ_POLICY_MODE=enforce       # enforce, shadow, or disabled for local-only demos
JWT_SIGNING_KEY_ID=...
SERVICE_ACCOUNT_TOKEN=...
AUDIT_LOG_ENABLED=true

# MCP / A2A
MCP_SERVER_URL=...          # Optional remote MCP host; local servers can run in-process
A2A_AGENT_ID=orchestrator   # Stable identity for A2A messages and traces

# Agent skills
AGENT_SKILLS_PATH=neuraflow/agent_skills
AGENT_SKILLS_PROVIDER=portable-skill-md
AGENT_SKILLS_AUTOLOAD=true

# Memory
MEMORY_BACKEND=postgres_pgvector
MEMORY_SUMMARIZATION_ENABLED=true
MEMORY_DEFAULT_TTL_DAYS=30
MEMORY_SAFETY_TTL_DAYS=365
MEMORY_EMBEDDINGS_ENABLED=true
AGENTCORE_MEMORY_ENABLED=false

# Cost governance
COST_TELEMETRY_ENABLED=true
DEFAULT_MODEL_TIER=small
FRONTIER_MODEL_TIER=frontier
PROMPT_CACHE_ENABLED=true
APP_CACHE_TTL_SECONDS=300
REQUIRE_COST_APPROVAL_FOR_PAID_SERVICES=true
DISABLE_PAID_SERVICES=true

# Optional
TAVILY_API_KEY=...          # For web search (if needed)
FIRECRAWL_API_KEY=...       # For web scraping (if needed)
```

---

## Testing Strategy

- **Unit tests**: Each agent and skill in isolation
- **Integration tests**: Full task from instruction → plan → execution
- **Mocking**: Robot services return pre-recorded telemetry (no physical robots needed)
- **Fixtures**: Sample warehouse layouts, robot fleets, blocked aisles, and images
- **Trace verification**: Check that execution traces are stored and retrievable
- **Memory tests**: Validate memory writes, retrieval filters, summarization, embeddings, retention, redaction, authorization, and stale-state handling
- **Agent skill tests**: Validate `SKILL.md` selection, prompt assembly, expected outputs, and provider-neutral references to MCP tools and robot skills
- **Protocol tests**: Validate A2A message schemas and MCP tool contracts for robot actions, context reads, and approvals
- **Authorization tests**: Validate UI, FastAPI, A2A, MCP, robot skill, data, cache, and approval policies for allowed and denied paths
- **Cost and quality tests**: Validate model routing, deterministic bypasses, token budgets, cache scoping, fallback behavior, and quality guardrails against golden datasets

Example test:
```python
def test_task_planning_with_blocked_aisle():
    instruction = "Pick from B3 and move to CNC3, avoid A2"
    context = {"blocked_aisles": ["A2"]}
    plan = planner_agent(instruction, context)
    assert "navigate_to_B3_via_B1" in plan.steps  # Takes alternate route
    assert "avoid_A2" in plan.constraints
```

---

## References

- **LangGraph**: https://langchain-ai.github.io/langgraph/
- **Agent Skills**: https://help.openai.com/en/articles/20001066-skills-in-chatgpt
- **Model Context Protocol**: https://modelcontextprotocol.io/
- **A2A Protocol**: https://github.com/a2aproject/A2A
- **FastAPI**: https://fastapi.tiangolo.com/
- **Groq**: https://console.groq.com
- **Langfuse**: https://langfuse.com
- **Qdrant**: https://qdrant.tech
- **NEURA Robotics**: https://neura.ai (public product direction)
