# NeuraFlow Implementation Roadmap

## Project Timeline: 4 Weeks to Production

### Phase 1: Foundation (Week 1)

#### Day 1-2: Project Setup & Infrastructure
- [ ] Create GitHub repo + set up GitHub Actions workflow
- [ ] Set up free-tier accounts:
  - [ ] Groq API (LLM)
  - [ ] Gemini API (Vision)
  - [ ] Neon PostgreSQL
  - [ ] Neo4j Aura (or local)
  - [ ] AWS (AgentCore)
  - [ ] Langfuse (tracing)
  - [ ] Sentry (errors)
  - [ ] Vercel (frontend)
  - [ ] Railway/Render (backend)
- [ ] Create Poetry project structure
- [ ] Initialize Docker Compose (PostgreSQL + Neo4j)
- [ ] Set up pre-commit hooks (Ruff, MyPy)

#### Day 3-4: Core Data Models & Database
- [ ] Design PostgreSQL schema:
  - [ ] `execution_traces` (task history)
  - [ ] `skill_cache` (AWS Agent Registry)
  - [ ] `execution_logs` (per-step logs)
  - [ ] `skill_performance_metrics` (fleet learning)
- [ ] Implement Alembic migrations
- [ ] Design Neo4j schema:
  - [ ] Skill nodes with relationships
  - [ ] Robot capability graph
  - [ ] Safety constraint rules
- [ ] Test database connections (PostgreSQL + Neo4j)
- [ ] Implement connection pooling

#### Day 5: AWS AgentCore Integration
- [ ] Implement `neuraflow/agentcore/client.py`:
  - [ ] Agent Registry list/get operations
  - [ ] Agent Gateway request builder
  - [ ] MCP protocol wrapper
- [ ] Implement `neuraflow/agentcore/skill_cache.py`:
  - [ ] Fetch skills from Registry
  - [ ] Cache to PostgreSQL
  - [ ] TTL & refresh logic
- [ ] Write integration tests for AWS client
- [ ] Document MCP contract schema

---

### Phase 2: Multi-Agent Core (Week 2)

#### Day 6-7: Main Orchestrator Agent
- [ ] Implement `neuraflow/orchestrator/state.py`:
  - [ ] Define LangGraph state schema
  - [ ] Define edge conditions
- [ ] Implement `neuraflow/orchestrator/main.py`:
  - [ ] FastAPI routes (/orchestrate, /health)
  - [ ] WebSocket for streaming responses
  - [ ] Error handling & retry logic
- [ ] Integrate Groq LLM for conversational interface
- [ ] Add Langfuse tracing
- [ ] Test with simple prompts

#### Day 8-9: Perception & Planning Agents
- [ ] Implement `neuraflow/agents/perception.py`:
  - [ ] Gemini API vision integration
  - [ ] Mock perception data for MVP
  - [ ] Context extraction (obstacles, layout, inventory)
- [ ] Implement `neuraflow/agents/planner.py`:
  - [ ] Task decomposition logic
  - [ ] Structured output with steps
  - [ ] Constraint extraction
- [ ] Test with sample warehouse scenarios

#### Day 10: Safety & Skill Discovery Agents
- [ ] Implement `neuraflow/agents/safety.py`:
  - [ ] Constraint validation rules
  - [ ] Safety approval gates
  - [ ] Risk scoring
- [ ] Implement `neuraflow/agents/skill_discovery.py`:
  - [ ] Query cached skills
  - [ ] Match task steps to skills
  - [ ] Return compatible skills with confidence
- [ ] Test rule validation

---

### Phase 3: Execution & Feedback (Week 3)

#### Day 11-12: Executor & Feedback Agents
- [ ] Implement `neuraflow/agents/executor.py`:
  - [ ] AWS AgentCore Gateway invocation
  - [ ] MCP request formatting
  - [ ] Polling/callback handling
  - [ ] Error recovery logic
- [ ] Implement `neuraflow/agents/feedback.py`:
  - [ ] Stream execution updates
  - [ ] Handle human approvals
  - [ ] Reroute on failures
- [ ] Implement WebSocket event streaming

#### Day 13-14: Learning & Observability
- [ ] Implement `neuraflow/agents/learning.py`:
  - [ ] Trace storage to PostgreSQL
  - [ ] Trace embedding (Jina)
  - [ ] Vector DB queries
  - [ ] Fleet metrics aggregation
- [ ] Set up Langfuse integration
- [ ] Set up Sentry integration
- [ ] Create Neo4j dashboard queries

#### Day 15: Frontend Integration
- [ ] Create Next.js frontend structure
- [ ] Build task submission form
- [ ] Implement WebSocket listener for streaming updates
- [ ] Display progress UI
- [ ] Add approval request UI
- [ ] Mock API for development

---

### Phase 4: Testing & Deployment (Week 4)

#### Day 16-17: Comprehensive Testing
- [ ] Unit tests for all agents:
  - [ ] `tests/agents/test_planner.py`
  - [ ] `tests/agents/test_safety.py`
  - [ ] `tests/agents/test_skill_discovery.py`
  - [ ] `tests/agents/test_executor.py`
  - [ ] `tests/agentcore/test_client.py`
- [ ] Integration tests:
  - [ ] End-to-end workflow (instruction → execution → feedback)
  - [ ] Database persistence
  - [ ] AWS AgentCore mocking
- [ ] Run full test suite with coverage
- [ ] Fix any test failures

#### Day 18: Documentation & Quality
- [ ] Complete CLAUDE.md
- [ ] Complete PRODUCTION_STACK_SUMMARY.md
- [ ] Complete API documentation
- [ ] Create example scripts
- [ ] Document environment setup
- [ ] Code review pass (Ruff, MyPy)

#### Day 19: Staging Deployment
- [ ] Deploy to Railway/Render staging
- [ ] Deploy frontend to Vercel staging
- [ ] Set up staging databases (Neon staging cluster)
- [ ] Run smoke tests
- [ ] Monitor with Langfuse & Sentry

#### Day 20: Production Launch
- [ ] Create production database (Neon production)
- [ ] Run final migrations
- [ ] Deploy to production
- [ ] Verify all services up
- [ ] Monitor for 24 hours
- [ ] Celebrate! 🎉

---

## Key Milestones

### Milestone 1: API Online (Day 5)
- Backend API responding to `/health`
- PostgreSQL + Neo4j connected
- AWS AgentCore client initialized

### Milestone 2: Orchestration Working (Day 10)
- Full LangGraph workflow executing
- All agents implemented
- End-to-end flow working locally

### Milestone 3: Frontend Online (Day 15)
- React UI deployed to Vercel
- Can submit tasks and see progress
- WebSocket streaming working

### Milestone 4: Production Ready (Day 20)
- 100% test coverage for critical paths
- All free-tier services integrated
- Zero-cost infrastructure verified
- Documentation complete

---

## Development Strategy

### MVP First, Polish Later
**Week 1-2 Focus**: Get core agents working, even with rough implementations
- Mocked AWS skill responses for now
- Simple safety rules
- No advanced NLP

**Week 3-4 Focus**: Add sophistication
- Real AWS AgentCore integration
- Advanced safety validation
- Complex task decomposition

### Incremental Deployment
- Deploy core API first (no frontend)
- Add frontend later
- Add observability incrementally
- No big bang deployment

### Testing Pyramid
```
            Integration Tests (5%)
          /                      \
        /   End-to-end workflows   \
      /________________________________\
     |                                 |
     |    Component Tests (25%)        |
     | (Agents, DB, External APIs)    |
     |_________________________________|
    /                                 / \
   /     Unit Tests (70%)            /   \
  /   (Business logic, helpers)     /     \
 /________________________________/       \
```

---

## Risk Mitigation

| Risk | Mitigation |
|------|-----------|
| **Free-tier rate limits** | Implement request queuing & caching; start with low traffic |
| **AWS AgentCore skill lookup failure** | Fall back to cached skills; warn operator |
| **PostgreSQL connection drops** | Connection pooling; automatic reconnects |
| **Groq LLM down** | Graceful degradation; queue tasks for retry |
| **Neo4j constraint violations** | Pre-validate against KG before execution |
| **Long-running tasks timeout** | Implement async jobs with polling |
| **Concurrent task conflicts** | Distributed locks on robot resources |

---

## Success Criteria

### Functional
- [ ] System accepts natural-language task requests
- [ ] Decomposes tasks into 3+ steps
- [ ] Queries AWS Agent Registry for skills
- [ ] Validates safety constraints (at least 5 rules)
- [ ] Executes via AWS AgentCore Gateway (mocked for MVP)
- [ ] Streams progress to frontend in real-time
- [ ] Handles at least 1 failure scenario gracefully

### Quality
- [ ] >80% test coverage for critical paths
- [ ] All unit tests passing
- [ ] All integration tests passing
- [ ] Zero security vulnerabilities (Ruff, MyPy passing)
- [ ] <2 second response time for planning

### Operational
- [ ] Deployed to production free-tier services
- [ ] Zero monthly infrastructure cost
- [ ] All errors tracked in Sentry
- [ ] All LLM calls traced in Langfuse
- [ ] Complete documentation written

### Interview-Ready
- [ ] Clear story: "We model robot skills as discoverable agents..."
- [ ] Production-grade architecture (AWS AgentCore, MCP, etc.)
- [ ] Zero-cost infrastructure (all free tiers)
- [ ] Aligned with NEURA JD requirements
- [ ] Demonstrates understanding of: agents, orchestration, safety, scaling

---

## Team Structure (Solo Developer)

Since this is a solo project, prioritize in this order:
1. Backend orchestrator (most critical)
2. AWS AgentCore integration (shows architecture)
3. Frontend UI (nice to have, can be mocked)
4. Advanced features (learning, complex safety rules)

Don't get blocked on frontend—use Postman/cURL for testing.

---

## Post-Launch Improvements

After week 4, consider (if time permits):

### Short-term (1-2 weeks)
- [ ] Add more skills to registry
- [ ] Implement human-in-the-loop approval UI
- [ ] Add robot fleet telemetry dashboard
- [ ] Create defect library (vector DB of inspection results)

### Medium-term (1 month)
- [ ] Implement real AWS AgentCore skill invocation (not mocked)
- [ ] Add Kubernetes deployment (optional, for scaling)
- [ ] Implement multi-robot coordination
- [ ] Create audit logs for compliance

### Long-term (ongoing)
- [ ] Fleet learning from execution traces
- [ ] Operator preference learning
- [ ] Predictive maintenance
- [ ] Real-world robot integration (beyond mocked skills)

---

## Reference

- **CLAUDE.md**: Full architecture documentation
- **PRODUCTION_STACK_SUMMARY.md**: Technology stack breakdown
- **QUICK_START.md**: Step-by-step setup guide

Good luck! 🚀
