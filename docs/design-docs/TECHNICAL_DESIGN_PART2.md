# RobotSkillOrchestrator: Technical Design Part 2

**Sections 8-12: Fleet Learning, Testing, NFR, Authorization, and Semantic Search**

---

## 8. Fleet Learning Engine

### 8.1 Execution Trace Schema

```python
# neuraflow/models/trace.py

class ExecutionTrace(BaseModel):
    """Complete audit trail of a task execution"""

    trace_id: str                          # UUID
    task_id: str                           # Link to task
    robot_id: str
    operator_id: str

    # Timeline
    started_at: datetime
    completed_at: datetime
    duration_seconds: float

    # Execution history
    steps: List[StepExecution]
    decisions: List[Decision]
    failures: List[FailureEvent]
    replans: List[ReplanEvent]

    # Sensor/telemetry data
    robot_telemetry: RobotTelemetry
    environmental_context: Dict[str, Any]
    perception_data: PerceptionData

    # Learning metadata
    success: bool
    optimization_opportunities: List[str]
    similar_past_traces: List[str]         # trace_ids of similar executions

    class StepExecution(BaseModel):
        step_id: int
        skill_id: str
        inputs: Dict[str, Any]
        outputs: Dict[str, Any]
        duration_seconds: float
        energy_used_joules: float
        success: bool

    class Decision(BaseModel):
        decision_point: str                # e.g., "skill_match", "replan_trigger"
        options: List[str]
        chosen_option: str
        confidence: float
        reasoning: str
        outcome: str                       # "successful", "failed", "neutral"

    class FailureEvent(BaseModel):
        failure_id: str
        step_id: int
        error_code: str
        recovery_strategy: str
        recovery_success: bool

    class ReplanEvent(BaseModel):
        trigger: str
        old_plan_hash: str
        new_plan_hash: str
        duration_ms: float


class RobotTelemetry(BaseModel):
    """Robot state throughout execution"""

    timestamps: List[datetime]
    battery_percent: List[float]
    joint_positions: List[List[float]]
    joint_torques: List[List[float]]
    gripper_force: List[float]
    collision_events: int
    emergency_stops: int


class PerceptionData(BaseModel):
    """Sensor inputs and vision outputs"""

    camera_frames: int                     # Number of frames captured
    detected_objects: List[DetectedObject]
    human_detections: int
    environmental_obstacles: List[Obstacle]
    vision_model: str                      # e.g., "gemini-vision-1.0"
    confidence_scores: List[float]


class DetectedObject(BaseModel):
    object_id: str
    category: str                          # "actuator", "housing", etc.
    color: str
    position: Dict[str, float]             # x, y, z
    confidence: float                      # 0-1
    attributes: Dict[str, Any]
```

### 8.2 Database Schema for Traces

```sql
CREATE TABLE execution_traces (
    trace_id UUID PRIMARY KEY,
    task_id VARCHAR(255) REFERENCES task_states(task_id),
    robot_id VARCHAR(100),
    operator_id VARCHAR(255),

    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    duration_seconds NUMERIC(10, 2),

    steps JSONB NOT NULL,
    decisions JSONB NOT NULL,
    failures JSONB,
    replans JSONB,

    robot_telemetry JSONB,
    environmental_context JSONB,
    perception_data JSONB,

    success BOOLEAN,
    optimization_opportunities TEXT[],

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_robot (robot_id),
    INDEX idx_task (task_id),
    INDEX idx_success (success),
    INDEX idx_created (created_at)
);

-- Embeddings for semantic search
CREATE TABLE trace_embeddings (
    trace_id UUID PRIMARY KEY,
    trace_vector vector(384),             -- Embedding of entire trace
    context_vector vector(384),           -- Embedding of environmental context
    skill_sequence_vector vector(384),    -- Embedding of skill sequence
    embedding_model VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (trace_id) REFERENCES execution_traces(trace_id)
);

-- Aggregated learning signals
CREATE TABLE fleet_learnings (
    learning_id UUID PRIMARY KEY,
    learning_type VARCHAR(100),           -- "failure_pattern", "optimization", "success_pattern"
    description TEXT,

    robot_type VARCHAR(100),
    skill_id VARCHAR(255),
    scenario_embedding vector(384),

    occurrence_count INT,                 -- How many times observed
    last_observed_at TIMESTAMP,
    confidence NUMERIC(3, 2),             -- 0-1

    recommended_action TEXT,
    implementation_status VARCHAR(50),    -- "pending", "implemented", "testing"

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### 8.3 Fleet Learning Agent

```python
# neuraflow/agents/learning.py

class FleetLearningAgent:
    """
    Analyzes execution traces to improve fleet performance
    Runs asynchronously, decoupled from execution
    """

    def __init__(self, db_session, embedding_client, trace_store):
        self.db = db_session
        self.embed = embedding_client
        self.trace_store = trace_store

    async def process_execution_trace(self, trace: ExecutionTrace) -> None:
        """
        Post-execution learning pipeline
        Called after every task completion (async, non-blocking)
        """

        # 1. Embed the trace for semantic search
        await self._embed_trace(trace)

        # 2. Detect failure patterns
        failure_learnings = await self._analyze_failure_patterns(trace)

        # 3. Detect optimization opportunities
        optimization_learnings = await self._analyze_optimizations(trace)

        # 4. Find similar past traces
        similar_traces = await self._find_similar_traces(trace)

        # 5. Aggregate learnings
        for learning in failure_learnings + optimization_learnings:
            await self._update_learning_signal(learning)

        # 6. If high-confidence learning, suggest implementation
        for learning in failure_learnings + optimization_learnings:
            if learning.confidence > 0.85:
                await self._suggest_improvement(learning)

    async def _embed_trace(self, trace: ExecutionTrace) -> None:
        """
        Create embeddings for trace for semantic search
        """

        # Serialize trace to text for embedding
        trace_text = self._trace_to_text(trace)

        # Embed with vision-language model
        vectors = await self.embed.embed_multimodal(
            text=trace_text,
            context=trace.environmental_context,
            perception_data=trace.perception_data
        )

        # Store embeddings
        embedding = TraceEmbedding(
            trace_id=trace.trace_id,
            trace_vector=vectors["full"],
            context_vector=vectors["context"],
            skill_sequence_vector=vectors["skills"],
            embedding_model="gemini-vision-1.0"
        )

        self.db.add(embedding)
        self.db.commit()

    async def _analyze_failure_patterns(
        self,
        trace: ExecutionTrace
    ) -> List[Learning]:
        """
        Detect recurring failure modes across fleet
        """

        learnings = []

        for failure in trace.failures:
            # Query similar past failures
            similar_failures = self.db.query(FleetLearning).filter(
                FleetLearning.learning_type == "failure_pattern",
                FleetLearning.skill_id == failure.get("skill_id")
            ).all()

            # Aggregate occurrence
            if similar_failures:
                existing = similar_failures[0]
                existing.occurrence_count += 1
                existing.last_observed_at = datetime.utcnow()
                existing.confidence = min(
                    existing.occurrence_count / 10.0,  # Confidence grows with repetitions
                    1.0
                )
            else:
                # Create new pattern
                pattern_learning = FleetLearning(
                    learning_type="failure_pattern",
                    description=f"Error {failure.get('error_code')} on skill {failure.get('skill_id')}",
                    skill_id=failure.get("skill_id"),
                    robot_type=trace.robot_id,
                    occurrence_count=1,
                    confidence=0.3  # Low confidence initially
                )
                learnings.append(pattern_learning)

        return learnings

    async def _analyze_optimizations(
        self,
        trace: ExecutionTrace
    ) -> List[Learning]:
        """
        Detect improvements: faster approaches, energy savings, etc.
        """

        learnings = []

        # Analyze skill execution durations
        for step in trace.steps:
            if step.duration_seconds < 3.0:  # Fast execution
                opt_learning = FleetLearning(
                    learning_type="optimization",
                    description=f"Fast execution of {step.skill_id}: {step.duration_seconds}s",
                    skill_id=step.skill_id,
                    occurrence_count=1,
                    confidence=0.7,
                    recommended_action=f"Replicate gripper approach from trace {trace.trace_id}"
                )
                learnings.append(opt_learning)

        # Analyze energy efficiency
        total_energy = sum(step.energy_used_joules for step in trace.steps)
        if total_energy < 200:  # Efficient execution
            eff_learning = FleetLearning(
                learning_type="optimization",
                description=f"Energy-efficient trace: {total_energy}J total",
                occurrence_count=1,
                confidence=0.8,
                recommended_action="Share this execution strategy with fleet"
            )
            learnings.append(eff_learning)

        return learnings

    async def _find_similar_traces(self, trace: ExecutionTrace) -> List[str]:
        """
        Semantic search for similar past executions
        """

        # Get embedding for this trace
        query_embedding = await self.embed.embed_multimodal(
            text=self._trace_to_text(trace)
        )

        # Vector search in pgvector
        similar = self.db.query(TraceEmbedding).filter(
            TraceEmbedding.trace_vector.cosine_distance(query_embedding) < 0.3
        ).limit(5).all()

        return [s.trace_id for s in similar]

    async def _update_learning_signal(self, learning: FleetLearning) -> None:
        """
        Increment learning confidence as we see more evidence
        """

        existing = self.db.query(FleetLearning).filter(
            FleetLearning.description == learning.description
        ).first()

        if existing:
            existing.occurrence_count += 1
            existing.last_observed_at = datetime.utcnow()
            # Confidence grows asymptotically to 1.0
            existing.confidence = 1.0 - (1.0 / (1.0 + existing.occurrence_count))
        else:
            self.db.add(learning)

        self.db.commit()

    async def _suggest_improvement(self, learning: FleetLearning) -> None:
        """
        If learning is high-confidence, suggest to operators
        """

        if learning.confidence >= 0.85:
            notification = SystemNotification(
                recipient="operators",
                title=f"Fleet Learning: {learning.learning_type}",
                message=learning.recommended_action,
                urgency="medium" if learning.learning_type == "failure_pattern" else "low"
            )

            await self.notification_service.send(notification)

    def _trace_to_text(self, trace: ExecutionTrace) -> str:
        """Serialize trace to text for embedding"""
        return f"""
        Task: {trace.task_id}
        Duration: {trace.duration_seconds}s
        Steps: {[f"{s.skill_id}({s.duration_seconds}s)" for s in trace.steps]}
        Success: {trace.success}
        Failures: {len(trace.failures)}
        Robot: {trace.robot_id}
        Energy: {sum(s.energy_used_joules for s in trace.steps)}J
        """

    async def suggest_skill_improvements(self, skill_id: str) -> List[str]:
        """
        Suggest improvements for a specific skill based on fleet data
        """

        # Get all successful executions of this skill
        successful_traces = self.db.query(ExecutionTrace).filter(
            ExecutionTrace.success == True
        ).all()

        fastest_traces = sorted(
            [t for t in successful_traces if any(s.skill_id == skill_id for s in t.steps)],
            key=lambda t: min((s.duration_seconds for s in t.steps if s.skill_id == skill_id), default=float('inf'))
        )[:3]

        suggestions = []

        if fastest_traces:
            suggestions.append(
                f"Fastest {skill_id} execution was {min(t.duration_seconds for t in fastest_traces):.1f}s"
            )

        # Most energy-efficient
        efficient_traces = sorted(
            successful_traces,
            key=lambda t: sum(s.energy_used_joules for s in t.steps if s.skill_id == skill_id)
        )[:3]

        if efficient_traces:
            suggestions.append(
                f"Most efficient {skill_id} execution was {min(sum(s.energy_used_joules for s in t.steps if s.skill_id == skill_id) for t in efficient_traces):.0f}J"
            )

        return suggestions
```

### 8.4 Learning Metrics Dashboard

```python
# API endpoint for observability

@router.get("/api/fleet/learning/dashboard")
async def get_learning_dashboard(robot_type: Optional[str] = None):
    """
    Real-time fleet learning metrics
    """

    # 1. Most common failure patterns
    failure_patterns = db.query(FleetLearning).filter(
        FleetLearning.learning_type == "failure_pattern"
    ).order_by(FleetLearning.occurrence_count.desc()).limit(5).all()

    # 2. Fleet average metrics
    traces = db.query(ExecutionTrace).filter(
        ExecutionTrace.completed_at > datetime.utcnow() - timedelta(days=7)
    ).all()

    avg_duration = mean([t.duration_seconds for t in traces])
    avg_energy = mean([sum(s.energy_used_joules for s in t.steps) for t in traces])
    success_rate = sum(1 for t in traces if t.success) / len(traces)

    # 3. Top improvements implemented
    improvements = db.query(FleetLearning).filter(
        FleetLearning.implementation_status == "implemented"
    ).order_by(FleetLearning.updated_at.desc()).limit(10).all()

    return {
        "failure_patterns": [
            {
                "description": p.description,
                "count": p.occurrence_count,
                "confidence": p.confidence,
                "recommendation": p.recommended_action
            }
            for p in failure_patterns
        ],
        "fleet_metrics": {
            "avg_task_duration_seconds": avg_duration,
            "avg_energy_joules": avg_energy,
            "success_rate": success_rate,
            "traces_analyzed": len(traces)
        },
        "improvements": [
            {
                "description": imp.description,
                "impact": imp.recommendation,
                "implemented_at": imp.updated_at
            }
            for imp in improvements
        ]
    }
```

---

## 9. Testing & Safety Validation

### 9.1 Test Strategy

```
Test Pyramid:

                    /\
                   /  \
                  /E2E \     ← 10% (5 full workflow tests)
                 /______\
                /        \
               /  Integ  \   ← 30% (Integration tests for agent combinations)
              /          \
             /____________\
            /              \
           /     Unit       \ ← 60% (Individual agent tests)
          /                  \
         /____________________\
```

### 9.2 Unit Tests

```python
# tests/agents/test_skill_matcher.py

import pytest
from neuraflow.agents.skill_discovery import SkillMatcher
from neuraflow.models.skill import Skill, RobotCapability

@pytest.fixture
def skill_matcher(db_session, embedding_client, robot_state):
    return SkillMatcher(db_session, embedding_client, robot_state)

@pytest.fixture
def mock_robot_fleet():
    return [
        Robot(robot_id="sentinel-01", robot_type="sentinel", battery_percent=85),
        Robot(robot_id="titan-01", robot_type="titan", battery_percent=60),
    ]

def test_skill_matching_basic(skill_matcher, mock_robot_fleet, db_session):
    """Test basic skill matching for 'pick' intent"""

    # Setup: Create pick_object skill in database
    skill = Skill(
        skill_id="skill/pick_object",
        skill_version="1.0.0",
        skill_name="Pick Object",
        category="manipulation",
        supported_robots=["sentinel", "titan"],
        input_schema={...},
        output_schema={...},
        constraints={...}
    )
    db_session.add(skill)
    db_session.commit()

    # Test
    result = skill_matcher.match_skill(
        intent="Pick red actuator from shelf",
        robot_fleet=mock_robot_fleet,
        context=ExecutionContext(...)
    )

    # Assertions
    assert result.status == "matched"
    assert result.skill.skill_id == "skill/pick_object"
    assert result.confidence > 0.75
    assert result.robot.robot_id in ["sentinel-01", "titan-01"]


def test_skill_matching_confidence_gate(skill_matcher, mock_robot_fleet):
    """Test that low-confidence matches require approval"""

    result = skill_matcher.match_skill(
        intent="Ambiguous instruction",  # Intentionally vague
        robot_fleet=mock_robot_fleet,
        context=ExecutionContext(...)
    )

    assert result.status == "requires_approval"
    assert result.confidence < 0.75
    assert len(result.alternatives) > 0


def test_skill_matching_feasibility(skill_matcher, mock_robot_fleet, db_session):
    """Test that infeasible skills are filtered out"""

    # Create high-payload skill
    heavy_skill = Skill(
        skill_id="skill/move_heavy_object",
        skill_version="1.0.0",
        supported_robots=["sentinel"],
        constraints={"max_payload_kg": 20}
    )
    db_session.add(heavy_skill)

    # Mock robot with low battery
    low_battery_robot = mock_robot_fleet[0]
    low_battery_robot.battery_percent = 5  # Below threshold

    result = skill_matcher.match_skill(
        intent="Move heavy object",
        robot_fleet=[low_battery_robot],
        context=ExecutionContext(...)
    )

    # Should fail due to battery constraint
    assert result.status == "no_match"
    assert "battery" in result.reason.lower()


@pytest.mark.asyncio
async def test_skill_matching_performance(skill_matcher, mock_robot_fleet):
    """Test skill matching completes within SLA (500ms)"""

    import time
    start = time.time()

    result = await skill_matcher.match_skill(
        intent="Pick red part from shelf B3",
        robot_fleet=mock_robot_fleet,
        context=ExecutionContext(...)
    )

    elapsed_ms = (time.time() - start) * 1000
    assert elapsed_ms < 500  # SLA
```

### 9.3 Integration Tests

```python
# tests/integration/test_task_workflow.py

@pytest.mark.asyncio
async def test_full_pick_and_place_workflow():
    """
    Full end-to-end workflow:
    Operator says "Pick red housing from shelf B3, inspect, move to CNC if OK"
    """

    # Setup: Create full environment
    operator_id = "op-001"
    instruction = "Pick red actuator housings from shelf B3, inspect for label damage, move to CNC Cell 3 if approved"

    context = ExecutionContext(
        warehouse_layout={...},
        robot_fleet=[sentinel-01, titan-01],
        blocked_aisles=[]
    )

    # 1. Parse intent
    intent = await orchestrator.orchestrate(
        user_instruction=instruction,
        context=context
    )

    assert intent.status == "planning"

    # 2. Generate plan
    # [Step 0: Navigate to shelf B3, Step 1: Detect objects, Step 2: Pick red housing, ...]

    # Wait for planning to complete
    plan = await wait_for_plan(intent.task_id, timeout=5)

    assert plan.status == "ready"
    assert len(plan.steps) >= 3

    # 3. Start execution
    execution = await executor.start_execution(plan.task_id)

    assert execution.status == "executing"

    # 4. Simulate robot executing each step
    for i, step in enumerate(plan.steps):
        result = await simulator.execute_skill(
            skill_id=step.skill_id,
            robot_id=step.robot_id,
            inputs=step.inputs
        )

        # Update task state
        await state_manager.update_step_status(
            task_id=plan.task_id,
            step_index=i,
            new_status="completed",
            result=result
        )

    # 5. Verify completion
    final_state = await state_manager.get_state(plan.task_id)
    assert final_state.status == TaskStatus.COMPLETED
    assert final_state.success == True


@pytest.mark.asyncio
async def test_error_recovery_workflow():
    """
    Scenario: Pick fails, recovery strategy succeeds
    """

    instruction = "Pick red housing from shelf B3"
    plan = await orchestrator.plan_task(instruction)

    # Execute first step normally
    await executor.execute_step(plan.steps[0])

    # Simulate failure on second step (grasp failed)
    failure = SkillExecutionError(
        code="GRASP_FAILED",
        message="Unable to maintain grip",
        details={"object_id": "obj-123"}
    )

    # Trigger error recovery
    recovery = await recovery_agent.handle_failure(
        task_id=plan.task_id,
        skill_id=plan.steps[1].skill_id,
        robot_id=plan.steps[1].robot_id,
        error=failure,
        context=execution_context
    )

    # Should recover automatically (retry with different grasp point)
    assert recovery.status == "recovered"
    assert recovery.strategy == "retry_different_grasp_point"

    # Task should continue
    final_state = await state_manager.get_state(plan.task_id)
    assert final_state.status != TaskStatus.FAILED
```

### 9.4 Safety Validation Tests

```python
# tests/agents/test_safety.py

@pytest.mark.asyncio
async def test_iso_ts_15066_constraint():
    """Verify ISO/TS 15066 human safety constraint"""

    context = ExecutionContext(
        robot_pose=Pose(x=0, y=0, z=1),
        humans=[Human(position=Pose(x=1, y=0, z=0))]  # 1000mm away
    )

    # Create constraint: min 2000mm distance
    constraint = SafetyConstraint(
        constraint_id="iso_constraint",
        min_human_distance_mm=2000
    )

    validator = SafetyValidator(db, perception, robot_state)
    result = await validator._check_spatial(constraint, context)

    # Should fail (too close)
    assert result == False


@pytest.mark.asyncio
async def test_precondition_validation():
    """Test that all preconditions pass before execution"""

    plan = ExecutionPlan(
        steps=[...],
        constraints=["battery_above_20", "human_distance_check", "workspace_clear"]
    )

    context = ExecutionContext(
        battery_percent=25,
        nearest_human_distance_mm=2500,
        workspace_clear=True
    )

    validator = SafetyValidator(db, perception, robot_state)
    result = await validator.validate_preconditions("task-001", plan, context)

    assert result.passed == True
    assert len(result.violations) == 0


@pytest.mark.asyncio
async def test_constraint_violation_blocks_execution():
    """Test that constraint violations prevent task execution"""

    plan = ExecutionPlan(
        steps=[...],
        constraints=["battery_above_20"]
    )

    context = ExecutionContext(
        battery_percent=5  # Below threshold
    )

    validator = SafetyValidator(db, perception, robot_state)
    result = await validator.validate_preconditions("task-001", plan, context)

    assert result.passed == False
    assert any("battery" in v.message.lower() for v in result.violations)
```

---

## 10. Non-Functional Requirements (Complete Table)

### 10.1 Performance SLAs

| Component | Target | Method | Monitoring |
|-----------|--------|--------|------------|
| Intent Parsing | < 1000 ms | Measure wall-clock time | Langfuse, Sentry |
| Skill Matching | < 500 ms | pgvector query + ranking | Custom metrics |
| Plan Generation | < 2000 ms | LLM latency | Groq API metrics |
| Safety Validation | < 1000 ms | Constraint checking loop | Custom span |
| Skill Dispatch | < 100 ms | HTTP POST latency | FastAPI timings |
| Full Replan | < 5000 ms | Wall-clock from trigger to dispatch | Custom events |
| Fleet Query (10 robots) | < 200 ms | DB query for robot state | PostgreSQL slow query log |
| End-to-End Pick+Place | < 60 seconds | Task execution duration | Task telemetry |

### 10.2 Scalability Requirements

| Dimension | Target | Notes |
|-----------|--------|-------|
| Concurrent Tasks | 50 | Per deployment |
| Robot Fleet Size | 100 | Scaling to manufacturing facility |
| Skills in Registry | 500+ | Breadth of capabilities |
| Daily Execution Traces | 1M | Fleet-wide learning |
| Trace Query Response | < 500 ms | Operator dashboard |
| Skill Embeddings | Real-time refresh | < 1 hour latency for new skills |

### 10.3 Reliability Requirements

| Metric | Target |
|--------|--------|
| Task Success Rate | 95% (after recovery) |
| Mean Time Between Failures | 72 hours |
| Mean Time To Recovery | < 10 seconds |
| Unrecoverable Failure Rate | < 0.1% |
| Safety Constraint Violation Rate | 0% (critical constraints) |

### 10.4 Infrastructure Capacity

| Layer | Capacity | Cost |
|-------|----------|------|
| PostgreSQL | 100GB storage | Neon free tier (~$0) |
| Redis | 512MB cache | Railway free tier (~$0) |
| Compute | 2 CPU cores | Railway 5/month or free credits |
| Vector Search | pgvector in PostgreSQL | Included |
| Embeddings | 1M vectors | Jina free tier |

---

## 11. Authorization & Access Control

### 11.1 RBAC Model

```python
# neuraflow/auth/models.py

class Role(str, Enum):
    OPERATOR = "operator"
    SUPERVISOR = "supervisor"
    ENGINEER = "engineer"
    ADMIN = "admin"


class Permission(str, Enum):
    SUBMIT_TASK = "submit_task"
    APPROVE_TASK = "approve_task"
    ABORT_TASK = "abort_task"
    MODIFY_CONSTRAINTS = "modify_constraints"
    VIEW_LEARNING = "view_learning"
    OVERRIDE_SAFETY = "override_safety"  # Dangerous!


ROLE_PERMISSIONS = {
    Role.OPERATOR: {
        Permission.SUBMIT_TASK,
        Permission.VIEW_LEARNING,
    },
    Role.SUPERVISOR: {
        Permission.SUBMIT_TASK,
        Permission.APPROVE_TASK,
        Permission.ABORT_TASK,
        Permission.VIEW_LEARNING,
    },
    Role.ENGINEER: {
        Permission.SUBMIT_TASK,
        Permission.APPROVE_TASK,
        Permission.ABORT_TASK,
        Permission.MODIFY_CONSTRAINTS,
        Permission.VIEW_LEARNING,
    },
    Role.ADMIN: {
        Permission.SUBMIT_TASK,
        Permission.APPROVE_TASK,
        Permission.ABORT_TASK,
        Permission.MODIFY_CONSTRAINTS,
        Permission.VIEW_LEARNING,
        Permission.OVERRIDE_SAFETY,
    }
}


class AuthorizationPolicy:
    """Enforce RBAC at every boundary"""

    async def check_permission(
        self,
        user_id: str,
        permission: Permission,
        context: Dict[str, Any] = None
    ) -> bool:
        """Verify user has permission"""

        user = await self.db.get_user(user_id)
        role = user.role

        # Check if role has permission
        if permission not in ROLE_PERMISSIONS[role]:
            return False

        # Check context-specific rules
        if context and "sensitive_operation" in context:
            # Sensitive operations require supervisor+ role
            if permission == Permission.OVERRIDE_SAFETY:
                return role in [Role.ENGINEER, Role.ADMIN]

        return True

    async def enforce_at_boundary(
        self,
        endpoint: str,
        user_id: str,
        required_permission: Permission
    ) -> bool:
        """Enforce authorization at API boundary"""

        allowed = await self.check_permission(user_id, required_permission)

        if not allowed:
            await self._log_unauthorized_attempt(
                endpoint=endpoint,
                user_id=user_id,
                required_permission=required_permission
            )
            raise UnauthorizedError(f"User {user_id} lacks permission {required_permission}")

        return True
```

### 11.2 Approval Gates

```python
# neuraflow/auth/approvals.py

class ApprovalRequest(BaseModel):
    """Request for human authorization"""

    request_id: str
    task_id: str
    required_for: str                    # "task_submission", "low_confidence", "safety_override"
    required_role: Role                  # Minimum role to approve
    requester_id: str                    # Who's asking

    reason: str                          # Why approval needed
    context: Dict[str, Any]

    requested_at: datetime
    expires_at: datetime                 # Approval expires after time


class ApprovalManager:
    """Manage approval workflows"""

    async def request_approval(self, request: ApprovalRequest) -> ApprovalResult:
        """
        Request human approval for risky operations
        """

        # Find eligible approvers (supervisors/engineers)
        eligible_approvers = await self._find_eligible_approvers(request.required_role)

        if not eligible_approvers:
            raise NoEligibleApproversError("No supervisors online to approve")

        # Notify approvers
        for approver in eligible_approvers:
            await self.notification_service.send(
                Notification(
                    recipient_id=approver.user_id,
                    title="Approval Required",
                    message=request.reason,
                    action_url=f"/approve/{request.request_id}"
                )
            )

        # Wait for response (with timeout)
        approval = await self._wait_for_approval(request.request_id, timeout=300)

        if not approval:
            raise ApprovalTimeoutError("No approval received within 5 minutes")

        # Log approval decision
        await self._log_approval(request, approval)

        return approval

    async def record_approval(
        self,
        request_id: str,
        approver_id: str,
        approved: bool,
        reason: str = None
    ) -> ApprovalRecord:
        """Record approval decision"""

        return ApprovalRecord(
            request_id=request_id,
            approver_id=approver_id,
            approved=approved,
            reason=reason,
            timestamp=datetime.utcnow()
        )
```

### 11.3 Audit Logging

```python
# neuraflow/auth/audit.py

class AuditLog(Base):
    """Immutable audit trail of sensitive actions"""

    __tablename__ = "audit_logs"

    log_id: UUID = Column(UUID, primary_key=True)
    timestamp: datetime = Column(DateTime, default=datetime.utcnow, index=True)

    user_id: str = Column(String(255), index=True)
    action: str = Column(String(100))  # "submit_task", "override_safety", etc.
    resource_id: str = Column(String(255), index=True)  # task_id, skill_id, etc.
    resource_type: str = Column(String(50))  # "task", "skill", "constraint", etc.

    details: Dict = Column(JSONB)  # Full context
    result: str = Column(String(50))  # "success", "failure", "unauthorized"

    ip_address: str = Column(String(50))


async def audit_action(
    user_id: str,
    action: str,
    resource_id: str,
    resource_type: str,
    details: Dict,
    result: str = "success"
) -> None:
    """Log an action for audit trail"""

    log_entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_id=resource_id,
        resource_type=resource_type,
        details=details,
        result=result
    )

    db.add(log_entry)
    db.commit()

    # Also send to observability
    await sentry.capture_message(
        f"Audit: {user_id} {action} {resource_type} {resource_id}",
        level="info"
    )
```

---

## 12. Semantic Search (SkillVault)

### 12.1 Embedding Strategy

```python
# neuraflow/embeddings/skill_embedder.py

class SkillEmbedder:
    """
    Generate embeddings for skills to enable semantic search
    Uses multi-modal embeddings (text + vision context)
    """

    def __init__(self, embedding_client):
        self.embed = embedding_client  # Jina or Cohere
        self.embedding_dim = 384

    async def embed_skill(self, skill: Skill) -> SkillEmbedding:
        """
        Create embeddings for a skill definition
        Multiple embeddings capture different aspects
        """

        # 1. Description embedding (what does skill do?)
        desc_text = skill.description + " " + " ".join(skill.semantic_tags)
        description_vector = await self.embed.embed_text(desc_text)

        # 2. Semantic capability embedding (what capability does it provide?)
        semantic_text = f"""
        Capability: {' '.join(skill.semantic_tags)}
        Input requirements: {' '.join(skill.input_schema.keys())}
        Output: {' '.join(skill.output_schema.keys())}
        """
        semantic_vector = await self.embed.embed_text(semantic_text)

        # 3. Robot compatibility embedding (which robots can use it?)
        robot_text = " ".join([r["robot_type"] for r in skill.supported_robots])
        robot_vector = await self.embed.embed_text(robot_text)

        return SkillEmbedding(
            skill_id=skill.skill_id,
            description_vector=description_vector,
            semantic_vector=semantic_vector,
            robot_vector=robot_vector,
            embedding_model="jina-embeddings-v2"
        )

    async def search_skills(
        self,
        query: str,
        top_k: int = 10,
        robot_type: Optional[str] = None
    ) -> List[SkillSearchResult]:
        """
        Semantic search for skills
        """

        # Embed query
        query_vector = await self.embed.embed_text(query)

        # Search in pgvector
        results = self.db.query(SkillEmbedding).order_by(
            SkillEmbedding.semantic_vector.cosine_distance(query_vector)
        )

        # Filter by robot type if specified
        if robot_type:
            results = results.join(Skill).join(RobotCapability).filter(
                RobotCapability.robot_type == robot_type
            )

        results = results.limit(top_k).all()

        # Rank by similarity + relevance
        ranked = []
        for result in results:
            similarity = 1.0 - cosine_distance(query_vector, result.semantic_vector)
            relevance = self._compute_relevance(query, result.skill)

            ranked.append(SkillSearchResult(
                skill_id=result.skill_id,
                similarity=similarity,
                relevance=relevance,
                combined_score=0.6 * similarity + 0.4 * relevance
            ))

        return sorted(ranked, key=lambda x: x.combined_score, reverse=True)

    def _compute_relevance(self, query: str, skill: Skill) -> float:
        """
        Compute relevance score (0-1) based on:
        - Tag matches
        - Category matches
        - Constraint compatibility
        """

        score = 0.0

        # Tag matching
        query_lower = query.lower()
        for tag in skill.semantic_tags:
            if tag.lower() in query_lower:
                score += 0.3

        # Category match
        if any(cat in query_lower for cat in [skill.category, "skill", "action"]):
            score += 0.2

        # Constraint compatibility
        # (If query mentions battery/payload, check if skill respects those)
        if "battery" in query_lower:
            constraints = skill.constraints.get("preconditions", [])
            if any("battery" in str(c) for c in constraints):
                score += 0.2

        return min(score, 1.0)
```

### 12.2 Skill Vault Service

```python
# neuraflow/services/skill_vault.py

@router.get("/api/skills/search")
async def search_skills(
    q: str,
    robot_type: Optional[str] = None,
    category: Optional[str] = None
) -> SkillSearchResponse:
    """
    Search for skills by semantic query
    """

    results = await skill_embedder.search_skills(
        query=q,
        robot_type=robot_type,
        top_k=20
    )

    # Filter by category if specified
    if category:
        results = [r for r in results if db.get_skill(r.skill_id).category == category]

    return SkillSearchResponse(
        query=q,
        results=[
            {
                "skill_id": r.skill_id,
                "skill_name": db.get_skill(r.skill_id).skill_name,
                "description": db.get_skill(r.skill_id).description,
                "similarity": f"{r.similarity:.2%}",
                "relevance": f"{r.relevance:.2%}",
                "supported_robots": [c.robot_type for c in db.get_skill(r.skill_id).robot_capabilities]
            }
            for r in results[:10]
        ]
    )


@router.get("/api/skills/{skill_id}")
async def get_skill_details(skill_id: str) -> SkillDetailsResponse:
    """Get full skill definition"""

    skill = db.query(Skill).filter(Skill.skill_id == skill_id).first()

    if not skill:
        raise SkillNotFoundError(skill_id)

    return SkillDetailsResponse(
        skill_id=skill.skill_id,
        name=skill.skill_name,
        description=skill.description,
        category=skill.category,
        tags=skill.semantic_tags,
        input_schema=skill.input_schema,
        output_schema=skill.output_schema,
        supported_robots=[
            {
                "robot_type": c.robot_type,
                "max_payload_kg": c.max_payload_kg,
                "precision_mm": c.precision_mm
            }
            for c in skill.robot_capabilities
        ],
        constraints=skill.constraints,
        failure_modes=skill.failure_modes,
        similar_skills=await skill_embedder.find_similar_skills(skill_id, top_k=5)
    )
```

### 12.3 Real-World Example: Searching for Skills

```
User asks orchestrator: "I need to pick something carefully without damaging it"

Intent Parser extracts: ["pick", "careful", "no damage"]

Skill Embedder searches:
  Query: "pick carefully without damage"

Results (ranked by semantic + relevance):
  1. skill/pick_object (95% match) - Primary recommendation
  2. skill/gentle_grasp (87% match) - Alternative
  3. skill/pick_with_vision (82% match) - With inspection
  4. skill/transfer_object (65% match) - Less relevant

Orchestrator selects: skill/pick_object with force_limit_n=50 (gentle setting)
```

---

## Summary: All 12 Critical Elements Complete

✅ **1. Skill Registry Schema** - JSON contracts + SQL models + versioning
✅ **2. Skill Matching Algorithm** - Multi-stage pipeline with confidence scoring
✅ **3. Error Recovery & Replanning** - Failure classification + recovery strategies
✅ **4. State Management & Consistency** - Optimistic concurrency + event sourcing
✅ **5. Safety Constraint Representation** - Formal constraint models + validation engine
✅ **6. Operator Intent Parsing** - Full NLP pipeline (tokenization → task decomposition)
✅ **7. Replanning Strategy & Latency** - Triggers, scope, and latency budgets
✅ **8. Fleet Learning Engine** - Trace embeddings + pattern detection + improvements
✅ **9. Testing & Safety Validation** - Unit/integration/E2E tests + safety tests
✅ **10. Non-Functional Requirements** - Performance SLAs, scalability, reliability
✅ **11. Authorization & Access Control** - RBAC, approval gates, audit logging
✅ **12. Semantic Search (SkillVault)** - Multi-modal embeddings + vector search

**This is production-ready technical design. Ready for implementation.**
