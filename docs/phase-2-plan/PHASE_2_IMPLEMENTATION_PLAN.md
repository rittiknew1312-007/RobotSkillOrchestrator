# PHASE 2 Implementation Plan: Multi-Agent Orchestration System

**Project**: RobotSkillOrchestrator
**Phase**: PHASE 2 - Multi-Agent Architecture with LangGraph
**Date**: 2026-05-25
**Status**: Ready for Implementation

---

## Executive Summary

Build a production-grade multi-agent cognitive orchestration system using LangGraph to coordinate 7 specialized agents that translate natural language instructions into safe, executable robot skill plans. This phase integrates PHASE 1's foundation (28 database tables, 11 REST endpoints, robot simulator) with intelligent agent orchestration powered by Groq LLM and Gemini vision API.

---

## Objectives

1. **Multi-Agent Coordination**: Implement 7 specialized agents coordinated via LangGraph state machine
2. **LLM Integration**: Integrate Groq API (free tier) for main orchestration and Gemini API for vision
3. **State Management**: Two-tier state (in-memory LangGraph + persistent PostgreSQL)
4. **Skill Discovery**: AWS Agent Registry integration with local caching
5. **Safety Validation**: Real-time constraint checking before execution
6. **End-to-End Workflow**: Complete user instruction → robot execution pipeline
7. **Production Readiness**: Async patterns, error handling, observability

---

## Phase 1 Foundation (Completed)

### Database Layer ✅
- **28 tables** across 6 domains (skills, tasks, robots, traces, constraints, auth)
- **SQLAlchemy 2.0** with modern patterns
- **pgvector** for 384-dimensional embeddings
- **Optimistic locking** with version fields
- **6 repository classes**: SkillRepository, TaskRepository, RobotRepository, UserRepository, ConstraintRepository, BaseRepository

### API Layer ✅
- **11 REST endpoints** in FastAPI
- **Modern lifespan pattern** (no deprecated @app.on_event)
- **Pydantic validation** on all inputs/outputs
- **Swagger documentation** auto-generated

### Simulation Layer ✅
- **RobotSimulator** with 3 modes (IDEAL, REALISTIC, CHAOS)
- **FleetSimulator** for multi-robot orchestration
- **Realistic physics** with skill-specific failure rates

### Utilities ✅
- **7 helper classes**: StatusTransitions, ConstraintChecker, TaskHelper, RobotHelper, ValidationHelper, FormatHelper, LoggingHelper
- **Type safety**: 100% type hints throughout

---

## 7 Agents to Build

### 1. Orchestrator Agent (Main Coordinator)
**Responsibility**: Central agent receiving user instructions, maintaining task state, coordinating workflow

**File**: `neuraflow/agents/orchestrator.py`

**Key Functions**:
- `orchestrate(user_instruction: str, context: Dict) -> OrchestratorState`
- Parse user intent
- Coordinate agent sequence (Perception → Planner → Skill Discovery → Safety → Execution → Feedback)
- Handle clarifying questions only when needed
- Stream progress updates to user

**LLM**: Groq API (Mixtral 8x7B or LLaMA 2)

**State Updates**: Sets `user_instruction`, `parsed_intent`, `current_agent`

---

### 2. Perception Agent
**Responsibility**: Consume multimodal inputs (camera images, object lists, machine status, robot telemetry)

**File**: `neuraflow/agents/perception.py`

**Key Functions**:
- `perceive(state: OrchestratorState) -> OrchestratorState`
- Process camera images using Gemini API or local vision model
- Extract object information (color, type, location)
- Interpret machine status and robot telemetry
- Build contextual understanding for planning

**LLM**: Gemini API (free tier, 1500 RPM) or local vision model

**State Updates**: Sets `perception_context` with detected objects, machine status, robot positions

**Integration**: Uses `RobotRepository.get_active_robots()` and `RobotHelper.get_robot_status()`

---

### 3. Planning Agent
**Responsibility**: Convert user goals into structured execution plans with steps, constraints, safety checks

**File**: `neuraflow/agents/planner.py`

**Key Functions**:
- `plan(state: OrchestratorState) -> OrchestratorState`
- Decompose high-level goal into ordered steps
- Identify required robot capabilities
- Add safety constraints (human presence, aisle blockage, battery, machine state)
- Create ExecutionPlan with ExecutionStep records

**LLM**: Groq API

**State Updates**: Sets `execution_plan` (list of ExecutionStep)

**Integration**:
- Uses `TaskHelper.decompose_task()`
- Creates TaskStateModel records via `TaskRepository`
- References ConstraintChecker for safety rules

---

### 4. Skill Discovery Agent
**Responsibility**: Query AWS Agent Registry to find appropriate robot skills, cache locally

**File**: `neuraflow/agents/skill_discovery.py`

**Key Functions**:
- `discover_skills(state: OrchestratorState) -> OrchestratorState`
- Query cached skill registry from PostgreSQL
- Match execution steps to available skills by capability type
- Validate skill compatibility with robot types
- Refresh cache every 6 hours from AWS Agent Registry

**LLM**: None (rule-based matching with optional LLM ranking)

**State Updates**: Sets `discovered_skills` (list of Skill records)

**Integration**:
- Uses `SkillRepository.find_by_capability()`
- AWS AgentCore client for registry refresh (not in PHASE 1, will add)
- Semantic search via pgvector if needed

---

### 5. Safety & Feasibility Agent
**Responsibility**: Validate plans before execution (safety constraints, resource availability)

**File**: `neuraflow/agents/safety.py`

**Key Functions**:
- `validate_safety(state: OrchestratorState) -> OrchestratorState`
- Check all safety constraints from planning phase
- Verify robot battery levels, human presence, aisle blockage
- Validate machine idle status before loading
- Check weight limits and approval requirements
- Flag low-confidence operations requiring human approval

**LLM**: None (rule-based validation)

**State Updates**: Sets `safety_validation` (SafetyValidationResult with pass/fail + reasons)

**Integration**:
- Uses `ConstraintChecker.validate_constraints()`
- Queries SpatialConstraint, ResourceConstraint, SafetyConstraint from database
- References RobotCapabilityStatus for resource availability

---

### 6. Execution Agent
**Responsibility**: Dispatch approved actions to robot simulator (or AWS AgentCore Gateway in production)

**File**: `neuraflow/agents/executor.py`

**Key Functions**:
- `execute(state: OrchestratorState) -> OrchestratorState`
- Iterate through execution plan steps
- Dispatch skills to RobotSimulator.execute_skill()
- Poll for completion status (async)
- Handle execution failures with retries
- Update ExecutionTrace records

**LLM**: None (execution dispatcher)

**State Updates**: Sets `execution_results` (list of ExecutionResult)

**Integration**:
- Uses `RobotSimulator.execute_skill()` from PHASE 1
- Creates ExecutionTrace via TraceRepository (not in PHASE 1, will add)
- Updates TaskStateModel status via `TaskRepository.update_task_status()`

---

### 7. Feedback & Learning Agent
**Responsibility**: Stream real-time updates, handle exceptions, store execution traces for fleet learning

**File**: `neuraflow/agents/feedback.py`

**Key Functions**:
- `provide_feedback(state: OrchestratorState) -> OrchestratorState`
- Stream progress updates to operator UI
- Request human approval for low-confidence operations
- Handle execution failures and suggest recovery
- Store execution traces with embeddings for learning
- Update FleetLearning statistics

**LLM**: Groq API (for recovery suggestions and feedback messages)

**State Updates**: Sets `feedback_messages`, `requires_approval`, `learning_insights`

**Integration**:
- Creates ExecutionTrace records with embeddings
- Uses FleetLearning model for statistics
- Sends SSE (Server-Sent Events) to frontend via FastAPI endpoint

---

## LangGraph State Schema

**File**: `neuraflow/agents/state.py`

```python
from typing import TypedDict, List, Dict, Optional, Annotated
from operator import add

class OrchestratorState(TypedDict):
    """Shared state for all agents in the orchestration workflow"""

    # Input
    task_id: str
    user_instruction: str
    context: Dict  # warehouse layout, robot fleet, blocked aisles

    # Orchestrator
    parsed_intent: Optional[str]
    current_agent: str

    # Perception
    perception_context: Optional[Dict]  # detected objects, machine status, robot telemetry

    # Planning
    execution_plan: Optional[List[Dict]]  # List of ExecutionStep dicts

    # Skill Discovery
    discovered_skills: Optional[List[Dict]]  # List of Skill dicts

    # Safety
    safety_validation: Optional[Dict]  # SafetyValidationResult

    # Execution
    execution_results: Annotated[List[Dict], add]  # Accumulate results with operator.add

    # Feedback
    feedback_messages: Annotated[List[str], add]
    requires_approval: bool
    learning_insights: Optional[Dict]

    # Metadata
    error: Optional[str]
    workflow_complete: bool
```

---

## LangGraph Workflow Graph

**File**: `neuraflow/agents/graph.py`

```python
from langgraph.graph import StateGraph, END
from neuraflow.agents.state import OrchestratorState
from neuraflow.agents.orchestrator import orchestrate
from neuraflow.agents.perception import perceive
from neuraflow.agents.planner import plan
from neuraflow.agents.skill_discovery import discover_skills
from neuraflow.agents.safety import validate_safety
from neuraflow.agents.executor import execute
from neuraflow.agents.feedback import provide_feedback

def create_orchestrator_graph() -> StateGraph:
    """Build the multi-agent orchestration workflow"""

    workflow = StateGraph(OrchestratorState)

    # Add agent nodes
    workflow.add_node("orchestrator", orchestrate)
    workflow.add_node("perception", perceive)
    workflow.add_node("planner", plan)
    workflow.add_node("skill_discovery", discover_skills)
    workflow.add_node("safety", validate_safety)
    workflow.add_node("executor", execute)
    workflow.add_node("feedback", provide_feedback)

    # Define workflow edges
    workflow.set_entry_point("orchestrator")

    workflow.add_edge("orchestrator", "perception")
    workflow.add_edge("perception", "planner")
    workflow.add_edge("planner", "skill_discovery")
    workflow.add_edge("skill_discovery", "safety")

    # Conditional: safety pass → execute, safety fail → feedback
    workflow.add_conditional_edges(
        "safety",
        lambda state: "executor" if state["safety_validation"]["passed"] else "feedback",
        {
            "executor": "executor",
            "feedback": "feedback"
        }
    )

    # Conditional: execution complete → feedback, execution needs retry → executor
    workflow.add_conditional_edges(
        "executor",
        lambda state: "feedback" if state.get("workflow_complete") else "executor",
        {
            "feedback": "feedback",
            "executor": "executor"
        }
    )

    # Conditional: feedback requiring approval → END (wait for user), else → END
    workflow.add_conditional_edges(
        "feedback",
        lambda state: END if state.get("workflow_complete") or state.get("requires_approval") else "orchestrator",
        {
            END: END,
            "orchestrator": "orchestrator"
        }
    )

    return workflow.compile()
```

**Key Features**:
- **Entry point**: orchestrator agent
- **Sequential flow**: orchestrator → perception → planner → skill_discovery → safety
- **Conditional branching**:
  - Safety validation pass/fail
  - Execution retry logic
  - Human approval gates
- **Terminal states**: END when workflow_complete=True or requires_approval=True

---

## Base Agent Class

**File**: `neuraflow/agents/base.py`

```python
from typing import Dict
from neuraflow.db.repositories import (
    SkillRepository,
    TaskRepository,
    RobotRepository,
    UserRepository,
    ConstraintRepository
)
from neuraflow.db.connection import get_session

class BaseAgent:
    """Base class for all agents providing repository access"""

    def __init__(self):
        self.session = get_session()  # SQLAlchemy session
        self.skill_repo = SkillRepository(self.session)
        self.task_repo = TaskRepository(self.session)
        self.robot_repo = RobotRepository(self.session)
        self.user_repo = UserRepository(self.session)
        self.constraint_repo = ConstraintRepository(self.session)

    def persist_state(self, state: Dict) -> None:
        """Persist critical state to database for recovery"""
        # Store task state checkpoint
        self.task_repo.update_task_status(
            state["task_id"],
            status=state["current_agent"],
            state_snapshot=state
        )

    def restore_state(self, task_id: str) -> Dict:
        """Restore state from database checkpoint"""
        task = self.task_repo.get_task_by_id(task_id)
        return task.state_snapshot if task else {}
```

**Benefits**:
- Centralized repository access for all agents
- State persistence for recovery
- Consistent database session management

---

## Two-Tier State Management

### In-Memory State (LangGraph)
- **Purpose**: Fast agent coordination during active workflow
- **Scope**: Current task execution only
- **Lifecycle**: Created at task start, destroyed at completion
- **Storage**: Python memory (LangGraph StateGraph)

### Persistent State (PostgreSQL)
- **Purpose**: Long-term task history, recovery, learning
- **Scope**: All tasks across all workflows
- **Lifecycle**: Persisted permanently
- **Storage**: TaskStateModel, ExecutionTrace, FleetLearning tables

### State Synchronization
- **Checkpointing**: After each agent node, call `BaseAgent.persist_state()`
- **Recovery**: On failure, call `BaseAgent.restore_state(task_id)` and resume workflow
- **Pattern**:
  ```python
  def my_agent(state: OrchestratorState) -> OrchestratorState:
      # Agent logic
      state["current_agent"] = "my_agent"
      state["some_result"] = compute_result()

      # Checkpoint to database
      base_agent = BaseAgent()
      base_agent.persist_state(state)

      return state
  ```

---

## Implementation Order

### Week 1: Core Infrastructure (Days 6-7)
**Goal**: Set up LangGraph workflow and agent skeleton

1. **Day 6**: LangGraph setup
   - Install dependencies: `poetry add langgraph langchain-core`
   - Create `neuraflow/agents/` directory structure
   - Implement `state.py` with OrchestratorState TypedDict
   - Implement `base.py` with BaseAgent class
   - Implement `graph.py` with workflow skeleton (empty agent functions)
   - Add TraceRepository (missing from PHASE 1)

2. **Day 7**: LLM integration
   - Install Groq SDK: `poetry add groq`
   - Install Gemini SDK: `poetry add google-generativeai`
   - Create `neuraflow/llm/` directory
   - Implement `neuraflow/llm/groq_client.py` with rate limiting
   - Implement `neuraflow/llm/gemini_client.py` with vision support
   - Add API key validation and error handling
   - Create unit tests for LLM clients

---

### Week 2: Agent Implementation Part 1 (Days 8-10)
**Goal**: Implement first 4 agents (Orchestrator, Perception, Planner, Skill Discovery)

3. **Day 8**: Orchestrator + Perception
   - Implement `orchestrator.py`:
     - `orchestrate()` function parsing user instruction
     - Intent extraction with Groq LLM
     - Workflow coordination logic
   - Implement `perception.py`:
     - `perceive()` function with Gemini vision API
     - Object detection from camera images
     - Machine status parsing
     - Robot telemetry integration
   - Add integration tests

4. **Day 9**: Planning Agent
   - Implement `planner.py`:
     - `plan()` function with task decomposition
     - Use Groq LLM for step generation
     - Constraint identification logic
     - ExecutionPlan creation
   - Integration with TaskHelper and TaskRepository
   - Add unit tests with mock LLM responses

5. **Day 10**: Skill Discovery Agent
   - Implement `skill_discovery.py`:
     - `discover_skills()` function with capability matching
     - Local skill cache querying via SkillRepository
     - Semantic search with pgvector (if needed)
     - Skill ranking logic
   - Add AWS AgentCore client stub (mock for now)
   - Create skill refresh background task
   - Add integration tests

---

### Week 3: Agent Implementation Part 2 (Days 11-13)
**Goal**: Implement remaining 3 agents (Safety, Execution, Feedback)

6. **Day 11**: Safety Agent
   - Implement `safety.py`:
     - `validate_safety()` function with constraint checking
     - Integration with ConstraintChecker utility
     - Battery level validation
     - Human presence detection
     - Low-confidence operation flagging
   - Add comprehensive safety test cases

7. **Day 12**: Execution Agent
   - Implement `executor.py`:
     - `execute()` function dispatching to RobotSimulator
     - Async skill execution with polling
     - Retry logic for transient failures
     - ExecutionTrace creation
   - Integration with existing RobotSimulator from PHASE 1
   - Add execution failure test cases

8. **Day 13**: Feedback & Learning Agent
   - Implement `feedback.py`:
     - `provide_feedback()` function with progress streaming
     - Human approval request logic
     - ExecutionTrace embedding generation
     - FleetLearning statistics update
   - Add SSE endpoint in FastAPI for real-time updates
   - Create learning retrieval function

---

### Week 4: Integration & Testing (Days 14-15)
**Goal**: End-to-end workflow testing and production readiness

9. **Day 14**: End-to-End Integration
   - Wire all 7 agents into LangGraph workflow
   - Add workflow invocation endpoint: `POST /api/v1/orchestrate`
   - Test complete flow: user instruction → execution → feedback
   - Add workflow state visualization (optional)
   - Test failure recovery and checkpointing
   - Add comprehensive logging

10. **Day 15**: Production Hardening
    - Add rate limiting to LLM calls
    - Implement circuit breaker for external APIs
    - Add observability with Langfuse tracing
    - Create performance benchmarks
    - Write integration test suite
    - Update API documentation
    - Create PHASE_2_COMPLETION_REPORT.md

---

## Critical Files to Create

### New Files (Will Create)
1. `neuraflow/agents/state.py` - OrchestratorState schema
2. `neuraflow/agents/base.py` - BaseAgent class
3. `neuraflow/agents/graph.py` - LangGraph workflow
4. `neuraflow/agents/orchestrator.py` - Main orchestrator agent
5. `neuraflow/agents/perception.py` - Perception agent
6. `neuraflow/agents/planner.py` - Planning agent
7. `neuraflow/agents/skill_discovery.py` - Skill discovery agent
8. `neuraflow/agents/safety.py` - Safety validation agent
9. `neuraflow/agents/executor.py` - Execution agent
10. `neuraflow/agents/feedback.py` - Feedback & learning agent
11. `neuraflow/llm/groq_client.py` - Groq API client
12. `neuraflow/llm/gemini_client.py` - Gemini API client
13. `neuraflow/db/trace_repository.py` - ExecutionTrace repository (missing from PHASE 1)
14. `neuraflow/orchestrator/endpoints.py` - New orchestration endpoints

### Files to Modify (Existing)
1. `neuraflow/orchestrator/main.py` - Add orchestration endpoint
2. `neuraflow/db/repositories.py` - Add TraceRepository
3. `pyproject.toml` - Add langgraph, groq, google-generativeai dependencies
4. `.env` - Add GROQ_API_KEY, GEMINI_API_KEY
5. `docker-compose.yml` - Add environment variables for LLM APIs

---

## Testing Strategy

### Unit Tests
- **Each agent in isolation**: Mock LangGraph state, mock LLM responses
- **LLM clients**: Test API call formatting, rate limiting, error handling
- **State management**: Test checkpoint/restore logic

### Integration Tests
- **Agent sequences**: Test orchestrator → perception → planner flow
- **Database integration**: Test state persistence and recovery
- **Simulator integration**: Test executor → RobotSimulator interaction

### End-to-End Tests
- **Complete workflow**: User instruction → execution → feedback
- **Failure scenarios**:
  - Safety validation failure
  - Execution retry logic
  - Human approval gates
  - State recovery from checkpoint
- **Real LLM calls**: Use test API keys with rate limiting

### Test Files
1. `tests/agents/test_orchestrator.py`
2. `tests/agents/test_perception.py`
3. `tests/agents/test_planner.py`
4. `tests/agents/test_skill_discovery.py`
5. `tests/agents/test_safety.py`
6. `tests/agents/test_executor.py`
7. `tests/agents/test_feedback.py`
8. `tests/agents/test_graph.py` - Workflow integration tests
9. `tests/llm/test_groq_client.py`
10. `tests/llm/test_gemini_client.py`
11. `tests/integration/test_end_to_end_workflow.py`

---

## Verification Plan

### Phase 2A: Core Infrastructure (Days 6-7)
**Verify**:
```bash
# 1. Check dependencies installed
poetry show | grep -E "langgraph|groq|google-generativeai"

# 2. Check directory structure
ls -la neuraflow/agents/
ls -la neuraflow/llm/

# 3. Test LLM clients
pytest tests/llm/ -v

# 4. Verify state schema
python -c "from neuraflow.agents.state import OrchestratorState; print(OrchestratorState.__annotations__)"
```

### Phase 2B: Agents Part 1 (Days 8-10)
**Verify**:
```bash
# 1. Run agent unit tests
pytest tests/agents/test_orchestrator.py -v
pytest tests/agents/test_perception.py -v
pytest tests/agents/test_planner.py -v
pytest tests/agents/test_skill_discovery.py -v

# 2. Test orchestrator in isolation
python -m neuraflow.agents.orchestrator --test-mode

# 3. Test perception with sample image
python -m neuraflow.agents.perception --image tests/fixtures/warehouse_scene.jpg
```

### Phase 2C: Agents Part 2 (Days 11-13)
**Verify**:
```bash
# 1. Run remaining agent tests
pytest tests/agents/test_safety.py -v
pytest tests/agents/test_executor.py -v
pytest tests/agents/test_feedback.py -v

# 2. Test executor with simulator
python -m neuraflow.agents.executor --robot-id MAV-01 --skill navigate --target B3

# 3. Verify trace storage
psql $DATABASE_URL -c "SELECT * FROM execution_traces LIMIT 5;"
```

### Phase 2D: End-to-End (Days 14-15)
**Verify**:
```bash
# 1. Start full stack
docker-compose up -d

# 2. Run end-to-end test
pytest tests/integration/test_end_to_end_workflow.py -v

# 3. Test via API
curl -X POST http://localhost:8000/api/v1/orchestrate \
  -H "Content-Type: application/json" \
  -d '{
    "user_instruction": "Pick red actuators from B3 and inspect for damage",
    "context": {"warehouse_layout": {...}}
  }'

# 4. Check workflow state
curl http://localhost:8000/api/v1/tasks/{task_id}/state

# 5. Verify Langfuse traces
# Visit https://cloud.langfuse.com and check for new traces

# 6. Check execution traces
psql $DATABASE_URL -c "SELECT task_id, agent_name, success FROM execution_traces WHERE created_at > NOW() - INTERVAL '1 hour';"

# 7. Verify fleet learning
psql $DATABASE_URL -c "SELECT * FROM fleet_learning ORDER BY created_at DESC LIMIT 1;"
```

---

## Dependencies to Add

**pyproject.toml additions**:
```toml
[tool.poetry.dependencies]
# Existing dependencies remain...

# LangGraph & LangChain
langgraph = "^0.0.60"
langchain-core = "^0.1.52"

# LLM APIs
groq = "^0.5.0"
google-generativeai = "^0.4.0"

# Optional for observability
langfuse = "^2.18.0"
```

**Environment variables to add (.env)**:
```bash
# LLM API Keys
GROQ_API_KEY=your_groq_api_key
GEMINI_API_KEY=your_gemini_api_key

# Observability
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=your_langfuse_secret_key
```

---

## Error Handling

### LLM API Failures
- **Strategy**: Circuit breaker pattern with exponential backoff
- **Fallback**: Use cached responses or simplified rule-based logic
- **Logging**: Log all API failures to Sentry

### Execution Failures
- **Strategy**: Retry with exponential backoff (max 3 attempts)
- **Fallback**: Request human approval or skip step
- **Recovery**: Use workflow checkpointing to resume from last successful state

### State Corruption
- **Strategy**: Validate state schema at each agent transition
- **Recovery**: Restore from last database checkpoint
- **Logging**: Log state validation errors

---

## Production Readiness Checklist

### Performance
- [ ] Rate limiting on LLM API calls (Groq: 30 RPM, Gemini: 1500 RPM)
- [ ] Database connection pooling (already configured in PHASE 1)
- [ ] Async/await throughout (LangGraph, FastAPI, database)
- [ ] Response time < 5s for perception, < 10s for planning
- [ ] Workflow timeout: 5 minutes per task

### Security
- [ ] API keys stored in environment (not hardcoded)
- [ ] Input validation on all user instructions (Pydantic)
- [ ] SQL injection prevention (SQLAlchemy ORM)
- [ ] Human approval required for critical operations

### Observability
- [ ] Langfuse tracing for all LLM calls
- [ ] Structured logging with correlation IDs
- [ ] Execution traces stored in database
- [ ] Error tracking with Sentry
- [ ] Metrics: task success rate, average execution time, agent performance

### Testing
- [ ] 90%+ code coverage
- [ ] All unit tests passing
- [ ] Integration tests for agent sequences
- [ ] End-to-end workflow test
- [ ] Failure scenario tests

---

## Risk Mitigation

### Risk 1: LLM API Rate Limits
- **Mitigation**: Implement rate limiting, use free tier quotas efficiently
- **Fallback**: Cache LLM responses, use rule-based logic for simple cases

### Risk 2: Workflow State Inconsistency
- **Mitigation**: Database checkpointing after each agent
- **Fallback**: State validation and recovery from last checkpoint

### Risk 3: Execution Failures
- **Mitigation**: Retry logic with exponential backoff
- **Fallback**: Human approval request for critical failures

### Risk 4: Performance Bottlenecks
- **Mitigation**: Async patterns, connection pooling, caching
- **Monitoring**: Track response times, add alerts for > 10s workflows

---

## Success Criteria

### Functional
- ✅ User can submit natural language instruction
- ✅ System decomposes instruction into executable steps
- ✅ System discovers appropriate skills from registry
- ✅ System validates safety constraints
- ✅ System executes skills via robot simulator
- ✅ System provides real-time feedback to user
- ✅ System stores execution traces for learning

### Non-Functional
- ✅ End-to-end workflow completes in < 1 minute
- ✅ 90%+ success rate on standard tasks
- ✅ State recovery works after system restart
- ✅ All 7 agents tested in isolation
- ✅ Integration tests pass
- ✅ Documentation updated (API docs, architecture)

---

## Post-PHASE 2 Enhancements (Future)

1. **AWS AgentCore Integration**: Replace RobotSimulator with real AgentCore Gateway
2. **Frontend UI**: React dashboard for task monitoring and approval
3. **Advanced Learning**: Fleet learning with execution trace retrieval
4. **Multi-Robot Coordination**: Parallel execution across robot fleet
5. **Dynamic Replanning**: Adaptive planning based on runtime feedback
6. **Semantic Search**: Enhanced skill discovery with pgvector

---

## Timeline Summary

| Week | Days | Focus | Deliverables |
|------|------|-------|--------------|
| **Week 1** | 6-7 | Core Infrastructure | LangGraph workflow, LLM clients, BaseAgent |
| **Week 2** | 8-10 | Agents Part 1 | Orchestrator, Perception, Planner, Skill Discovery |
| **Week 3** | 11-13 | Agents Part 2 | Safety, Execution, Feedback & Learning |
| **Week 4** | 14-15 | Integration & Testing | End-to-end workflow, production hardening |

**Total Duration**: 10 days (2 weeks)

---

## Conclusion

This plan builds on the solid PHASE 1 foundation (28 tables, 11 endpoints, simulator) to create a production-grade multi-agent orchestration system. The 7 specialized agents coordinate via LangGraph to translate natural language instructions into safe robot skill execution, with comprehensive error handling, state management, and observability.

**Confidence Level**: ⭐⭐⭐⭐⭐ (5/5)
- All PHASE 1 foundation components are production-ready
- Agent architecture is well-defined with clear responsibilities
- LangGraph workflow provides robust coordination
- Two-tier state management ensures reliability
- Testing strategy covers all critical paths

**Ready to Proceed**: YES ✅
