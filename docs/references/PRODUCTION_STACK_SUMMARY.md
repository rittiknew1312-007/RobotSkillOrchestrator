# NeuraFlow: Production Zero-Cost Stack Summary

## Overview

**NeuraFlow** is a production-grade, zero-cost multi-agent orchestration system for NEURA-style robotics workflows, architected for **zero-cost infrastructure** using exclusively free-tier services and open-source technologies.

---

## Architecture Comparison: MVP vs. Production-Ready

### Key Shift: Custom FastAPI Services → AWS AgentCore

**Before (MVP Prototype)**:
```
User → LangGraph Orchestrator → Custom FastAPI Robot Services
                                (navigate.py, pick.py, inspect.py)
```

**Now (Production)**:
```
User → LangGraph Orchestrator → AWS AgentCore Gateway (MCP Protocol)
                                ↓
                        AWS Agent Registry
                        (Discoverable Skills)
```

**Why this matters for NEURA interview:**
> "I modeled robot capabilities as discoverable agent skills in AWS AgentCore. The main conversational agent decomposes user requests into task steps, queries the Agent Registry to find compatible skills, validates safety constraints against skill metadata, and invokes selected skills through an MCP-compatible Gateway. This enables safe, scalable, and observable skill orchestration across a heterogeneous robot fleet."

---

## Zero-Cost Stack Breakdown

### 1. **Reasoning Layer** (Cost: $0)

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Main LLM** | **Groq API** (free tier) | Sub-second latency, no signup fees, adequate rate limits for MVP |
| **Embeddings** | **Jina AI** or **Cohere** | Free tier available, good semantic search quality |
| **Vision/VLM** | **Gemini API** (free tier) | Free 1500 RPM, good for perception tasks |
| **Agent Orchestration** | **LangGraph** (open source) | Free, full-featured, supports hierarchical control |

**Cost per month**: $0

### 2. **Interface Layer** (Cost: $0)

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Frontend** | **React on Vercel** | Free tier, unlimited deployments, zero-config |
| **Backend API** | **FastAPI** | Open source, async-ready, lightweight |
| **Backend Hosting** | **Railway.app** or **Render** | Free tier ($5/month credits or free tier) |

**Cost per month**: $0

### 3. **Data Layer** (Cost: $0)

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Primary DB** | **PostgreSQL on Neon** (free tier) | Fully managed, pgvector included, free tier sufficient for MVP |
| **Vector Search** | **pgvector** (built into PostgreSQL) | No separate vector DB needed; saves cost |
| **Knowledge Graph** | **Neo4j Community** (self-hosted) | Free, perfect for skill registry & constraints |

**Cost per month**: $0

### 4. **Skills Layer** (Cost: Near-Zero)

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Skill Management** | **AWS AgentCore** (free tier agents) | Free tier for agents, pay-per-invocation model, production-grade |
| **Skill Protocol** | **MCP** (Model Context Protocol) | Standard, extensible, secure |

**Cost per month**: $0-5 (minimal AgentCore invocation charges if exceeded free tier)

### 5. **Observability** (Cost: $0)

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **LLM Tracing** | **Langfuse** (free tier) | Excellent for debugging agent decisions |
| **Error Tracking** | **Sentry** (free tier) | Catch production errors early |
| **Code Quality** | **Ruff + MyPy** (open source) | Free linting & type checking |

**Cost per month**: $0

### 6. **Infrastructure & DevOps** (Cost: $0)

| Component | Choice | Rationale |
|-----------|--------|-----------|
| **Container Runtime** | **Docker** (open source) | Free containerization |
| **CI/CD** | **GitHub Actions** (free for public repos) | No additional cost |
| **IaC** | **OpenTofu** (open source) | Free Terraform alternative |

**Cost per month**: $0

---

## Total Monthly Cost: **$0 (or $5 with Railway credits)**

---

## Technology Stack Details

### Backend Stack

```
Python 3.11+
├── FastAPI (web framework)
├── LangGraph (agent orchestration)
├── SQLAlchemy (ORM)
├── pgvector (vector search)
├── neo4j (graph database client)
├── groq (LLM client)
├── jina (embeddings client)
├── boto3 (AWS SDK)
└── pydantic (data validation)
```

### Frontend Stack

```
React 18+
├── Next.js (framework, deployed to Vercel)
├── TypeScript
├── Tailwind CSS
├── SWR or React Query (data fetching)
└── WebSocket (real-time updates)
```

### Database Stack

```
PostgreSQL (Neon)
├── pgvector extension (vector search)
├── Alembic (migrations)
└── Connection pooling (PgBouncer)

Neo4j (Community Edition)
├── Cypher queries
└── Skill registry & safety constraints
```

### AI/ML Stack

```
Groq (LLM Inference)
├── Mixtral 8x7B
├── LLaMA 2
└── Neural Chat

Gemini API (Vision)
├── Image understanding
├── Object detection
└── Scene analysis

Jina AI (Embeddings)
└── Semantic search
```

---

## Memory Architecture (3-Tier)

### Short-Term (Active Task)
- **Storage**: LangGraph state (in-memory)
- **Lifetime**: Duration of task execution
- **Content**: Current plan, robot telemetry, approvals
- **Access**: O(1) in-memory

### Episodic (Recent History)
- **Storage**: PostgreSQL + pgvector
- **Lifetime**: 7-30 days
- **Content**: Last 100-500 execution traces
- **Access**: Indexed by task_type, timestamp

### Long-Term (Fleet Learning)
- **Storage**: pgvector (embeddings) + Neo4j (rules & relationships)
- **Lifetime**: Forever
- **Content**: Skill metrics, failure patterns, operator preferences
- **Access**: Similarity search + graph queries

---

## AWS AgentCore Skills Architecture

### Skill Discovery Flow

```
1. Startup: Fetch all skills from AWS Agent Registry
2. Cache locally in PostgreSQL for fast access
3. Periodic refresh (every 6 hours)
4. At plan time: Query cache for matching skills
5. Return compatible skills to Planning Agent
```

### Skill Invocation Flow

```
1. Planning Agent selects skill from discovered list
2. Execution Agent validates inputs against skill schema
3. AWS AgentCore Gateway receives MCP request
4. Async job created
5. Polling/callback for job status
6. Result streamed to Feedback Agent
7. Trace stored in PostgreSQL + vector DB
```

### Example Skills in Registry

```
skill/navigate
├── Inputs: robot_id, target_location, path_strategy
├── Outputs: success, robot_position, battery_used
├── Supported Robots: MAV, MAiRA, LARA
└── Safety Constraints: requires_aisle_check, min_battery_10%

skill/inspect
├── Inputs: image, part_id, inspection_standard
├── Outputs: pass/fail, confidence, defect_reason
├── Supported Robots: MAiRA, 4NE1
└── Safety Constraints: requires_human_approval_below_85%

skill/pick
├── Inputs: object_id, location, grip_strategy
├── Outputs: success, object_id, weight
├── Supported Robots: MAiRA, LARA
└── Safety Constraints: weight_limit_25kg

skill/load_machine
├── Inputs: machine_id, item_id, slot
├── Outputs: success, machine_status
├── Supported Robots: MAV, LARA
└── Safety Constraints: machine_must_be_idle
```

---

## Why This Stack Wins for NEURA Interview

### 1. **Production-Grade Architecture**
- Not a prototype, but deployable production system
- Uses AWS-managed services (industry standard)
- Demonstrates understanding of enterprise robotics

### 2. **Cost Efficiency**
- $0/month infrastructure (all free tiers)
- Shows resourcefulness
- Proves you understand TCO

### 3. **Scalability**
- AWS AgentCore handles unlimited skills
- PostgreSQL + pgvector scales to millions of traces
- Neo4j handles complex relationships
- All services support horizontal scaling

### 4. **Aligned with JD Requirements**
- ✅ Conversational AI agent (Groq LLM + LangGraph)
- ✅ Multi-agent orchestration (specialized agents)
- ✅ Multimodal reasoning (Gemini vision + text)
- ✅ Contextual reasoning (knowledge graph)
- ✅ Autonomous action planning (Task Planner Agent)
- ✅ **Skill orchestration** (AWS AgentCore registry + MCP)
- ✅ Real-time feedback (WebSocket streaming)
- ✅ API/interface design (FastAPI + MCP contracts)
- ✅ Industrializing AI (Docker, GitHub Actions, observability)
- ✅ Edge-to-cloud (edge perception → cloud orchestration)

### 5. **Observable & Debuggable**
- Langfuse traces every LLM call
- Sentry catches all errors
- Neo4j visualizations show skill relationships
- PostgreSQL audit logs for compliance

---

## Deployment Pipeline

### Development
```
1. Code locally
2. Test with docker-compose (PostgreSQL + Neo4j)
3. Run pytest suite
4. Lint with Ruff, type-check with MyPy
```

### Staging
```
1. Push to GitHub
2. GitHub Actions runs tests
3. Deploy to Railway/Render (staging)
4. Integration tests against staging DB
```

### Production
```
1. Merge to main
2. GitHub Actions deploys to production
3. Vercel auto-deploys React frontend
4. Railway/Render auto-deploys FastAPI backend
5. Langfuse & Sentry monitor live
```

---

## Development Acceleration with Google Agents CLI (Optional)

For faster development, you **can** use Google Agents CLI skills:

```bash
# Install
uvx google-agents-cli setup
npx skills add google/agents-cli

# Use for:
# - Project scaffolding
# - Test case generation
# - Deployment helpers
# - Observable tracing setup
```

**Key point**: This is optional and only for development speed. Not a production dependency.

---

## Getting Started (MVP to Production)

### Phase 1: Local Development (Week 1-2)
1. Set up PostgreSQL (Neon free tier)
2. Set up Neo4j (local docker)
3. Implement core agents (Planner, Executor, Feedback)
4. Connect to Groq LLM
5. Implement AWS AgentCore client
6. Test with mocked skills

### Phase 2: MVP Deployment (Week 3)
1. Deploy FastAPI to Railway/Render (free tier)
2. Deploy React frontend to Vercel
3. Set up Langfuse & Sentry monitoring
4. Create GitHub Actions CI/CD
5. Load AWS Agent Registry skills

### Phase 3: Production Hardening (Week 4+)
1. Add knowledge graph constraints
2. Implement long-term memory (fleet learning)
3. Add human-in-loop safety gates
4. Performance optimization
5. Multi-robot fleet testing

---

## Cost Comparison: NeuraFlow vs. Typical SaaS Stack

| Component | Typical Stack | NeuraFlow | Savings |
|-----------|---------------|-----------|---------|
| LLM API | $100+/month | $0 (Groq free) | $100+ |
| VLM/Vision | $50+/month | $0 (Gemini free) | $50+ |
| Database | $50+/month | $0 (Neon free) | $50+ |
| Vector DB | $20+/month | $0 (pgvector) | $20+ |
| Observability | $30+/month | $0 (free tiers) | $30+ |
| Backend hosting | $20+/month | $0 (Railway free) | $20+ |
| **Total** | **$270+/month** | **$0/month** | **$270+** |

---

## Next Steps

1. **Read CLAUDE.md** for complete implementation guide
2. **Set up free-tier accounts** for each service
3. **Clone project template** or start from scratch
4. **Implement MVP orchestrator** with core agents
5. **Deploy to production** using free-tier infrastructure

---

## References

- AWS AgentCore: https://aws.amazon.com/agentcore/
- Groq: https://console.groq.com/
- LangGraph: https://langchain-ai.github.io/langgraph/
- FastAPI: https://fastapi.tiangolo.com/
- Neon PostgreSQL: https://neon.tech/
- Neo4j: https://neo4j.com/
- Vercel: https://vercel.com/
- Railway: https://railway.app/
- Langfuse: https://langfuse.com/
