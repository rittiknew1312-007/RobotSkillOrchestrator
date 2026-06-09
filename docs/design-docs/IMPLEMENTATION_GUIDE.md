# RobotSkillOrchestrator: Implementation Guide

**Your step-by-step guide from design → production**

---

## Overview

This guide takes you from **design complete** → **running system** in 4 weeks. Each phase has clear deliverables, acceptance criteria, and testing checkpoints.

### What You'll Build

**Week 1-2**: Infrastructure & Core Agents
**Week 3**: Execution & Learning
**Week 4**: Testing & Deployment

---

## PHASE 1: Foundation (Days 1-5)

### Objective
Set up infrastructure, database schema, and core models so you can code agents.

### Day 1: Local Environment Setup

#### 1.1 Initialize Project
```bash
cd /Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator

# Create Python virtual environment
python3 -m venv venv
source venv/bin/activate

# Create directory structure
mkdir -p neuraflow/{agents,models,db,orchestrator,services,auth,tests}
mkdir -p frontend/{src/{pages,components,lib}}
mkdir -p docker

# Initialize Poetry
poetry init --name neuraflow --description "Multi-agent robot orchestration"
```

#### 1.2 Install Core Dependencies
```bash
poetry add fastapi uvicorn sqlalchemy psycopg2-binary pgvector python-dotenv
poetry add langchain-core langchain langgraph groq
poetry add pydantic pydantic-settings
poetry add pytest pytest-asyncio pytest-cov
poetry add ruff black mypy
poetry add sentry-sdk langfuse
```

#### 1.3 Create `.env` File
```env
# Database
DATABASE_URL=postgresql://postgres:password@localhost:5432/neuraflow
REDIS_URL=redis://localhost:6379

# LLM & Embeddings
GROQ_API_KEY=your_groq_key
GEMINI_API_KEY=your_gemini_key
JINA_API_KEY=your_jina_key

# AWS (if using AgentCore)
AWS_ACCESS_KEY_ID=your_key
AWS_SECRET_ACCESS_KEY=your_secret
AWS_REGION=us-east-1
AGENTCORE_GATEWAY_URL=https://agentcore.amazonaws.com/gateway

# Observability
LANGFUSE_PUBLIC_KEY=your_key
LANGFUSE_SECRET_KEY=your_secret
SENTRY_DSN=your_dsn

# App
LOG_LEVEL=INFO
DEBUG=False
```

#### 1.4 Docker Compose for Local Dev
```yaml
# docker-compose.yml

version: '3.8'

services:
  postgres:
    image: postgres:15-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: password
      POSTGRES_DB: neuraflow
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    command: >
      postgres
      -c shared_preload_libraries=vector
      -c pgvector.similarity_distance=cosine

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data

  neo4j:
    image: neo4j:5-community
    ports:
      - "7687:7687"
      - "7474:7474"
    environment:
      NEO4J_AUTH: neo4j/password
      NEO4J_apoc_import_file_enabled: "true"
      NEO4J_plugins: '["apoc"]'
    volumes:
      - neo4j_data:/data

volumes:
  postgres_data:
  redis_data:
  neo4j_data:
```

**Run**: `docker-compose up -d`

#### Acceptance Criteria
- [ ] Virtual environment created & activated
- [ ] Poetry dependencies installed
- [ ] `.env` file created with placeholders
- [ ] `docker-compose up -d` runs successfully
- [ ] Can connect to PostgreSQL: `psql $DATABASE_URL`
- [ ] Can connect to Redis: `redis-cli`
- [ ] Can access Neo4j browser: http://localhost:7474

---

### Day 2: Database Schema & Models

#### 2.1 Create Base Models & ORM Setup

File: `neuraflow/db/base.py`
```python
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy_utils import database_exists, create_database
import os

DATABASE_URL = os.getenv("DATABASE_URL")

engine = create_engine(
    DATABASE_URL,
    echo=os.getenv("DEBUG") == "True"
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def init_db():
    """Create all tables"""
    if not database_exists(DATABASE_URL):
        create_database(DATABASE_URL)
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

#### 2.2 Create Skill Models

File: `neuraflow/models/skill.py` (copy from TECHNICAL_DESIGN_PART1.md section 1.4)

```python
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy import Column, String, JSON, DateTime, Boolean, Index, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import JSONB
from pgvector.sqlalchemy import Vector
from neuraflow.db.base import Base

class Skill(Base):
    __tablename__ = "skills"

    skill_id: str = Column(String(255), primary_key=True)
    skill_version: str = Column(String(50), nullable=False)
    skill_name: str = Column(String(255), nullable=False)
    description: str = Column(String(2000))
    category: str = Column(String(100))
    semantic_tags: List[str] = Column(ARRAY(String), default=[])

    input_schema: Dict = Column(JSONB, nullable=False)
    output_schema: Dict = Column(JSONB, nullable=False)
    constraints: Dict = Column(JSONB, nullable=False)
    failure_modes: List[Dict] = Column(JSONB, nullable=False)
    performance_profile: Dict = Column(JSONB)

    safety_metadata: Dict = Column(JSONB)
    capability_mapping: Dict = Column(JSONB)

    created_at: datetime = Column(DateTime, default=datetime.utcnow)
    updated_at: datetime = Column(DateTime, default=datetime.utcnow)
    deprecated_at: Optional[datetime] = Column(DateTime, nullable=True)
    is_active: bool = Column(Boolean, default=True)

    embeddings = relationship("SkillEmbedding", back_populates="skill")
    robot_capabilities = relationship("RobotCapability", back_populates="skill")

    __table_args__ = (
        Index('idx_category', 'category'),
        Index('idx_tags', 'semantic_tags'),
    )


class SkillEmbedding(Base):
    __tablename__ = "skill_embeddings"

    skill_id: str = Column(String(255), ForeignKey("skills.skill_id"), primary_key=True)
    description_vector: Vector = Column(Vector(384))
    semantic_vector: Vector = Column(Vector(384))
    capability_vector: Vector = Column(Vector(384))
    embedding_model: str = Column(String(100))
    created_at: datetime = Column(DateTime, default=datetime.utcnow)

    skill = relationship("Skill", back_populates="embeddings")


class RobotCapability(Base):
    __tablename__ = "robot_capabilities"

    robot_type: str = Column(String(100), primary_key=True)
    skill_id: str = Column(String(255), ForeignKey("skills.skill_id"), primary_key=True)

    gripper_types: List[str] = Column(ARRAY(String))
    max_payload_kg: float = Column(Numeric(10, 2))
    precision_mm: float = Column(Numeric(10, 2))
    min_robot_version: str = Column(String(50))

    created_at: datetime = Column(DateTime, default=datetime.utcnow)
    skill = relationship("Skill", back_populates="robot_capabilities")
```

#### 2.3 Create Task State Models

File: `neuraflow/models/task.py`
```python
from enum import Enum
from datetime import datetime
from typing import List, Dict, Optional, Any
from sqlalchemy import Column, String, JSON, DateTime, Integer, Index
from sqlalchemy.dialects.postgresql import JSONB
from neuraflow.db.base import Base

class TaskStatus(str, Enum):
    PENDING = "pending"
    PLANNING = "planning"
    READY = "ready"
    EXECUTING = "executing"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"

class TaskStateModel(Base):
    __tablename__ = "task_states"

    task_id: str = Column(String(255), primary_key=True)
    operator_id: str = Column(String(255), index=True)

    user_instruction: str = Column(String(2000))
    context_input: Dict = Column(JSONB)
    parsed_intent: Dict = Column(JSONB)
    execution_plan: Dict = Column(JSONB)
    safety_validation: Dict = Column(JSONB)

    status: str = Column(String(50), index=True, default="pending")
    current_step_index: int = Column(Integer, default=0)
    steps: List[Dict] = Column(JSONB)

    feedback_messages: List[Dict] = Column(JSONB, default=[])
    execution_trace: Dict = Column(JSONB)

    created_at: datetime = Column(DateTime, index=True, default=datetime.utcnow)
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    updated_at: datetime = Column(DateTime, default=datetime.utcnow)

    version: int = Column(Integer, default=1)

    __table_args__ = (
        Index('idx_status_operator', 'status', 'operator_id'),
    )
```

#### 2.4 Create Execution Trace Models

File: `neuraflow/models/trace.py`
```python
from datetime import datetime
from sqlalchemy import Column, String, JSON, DateTime, Integer, Boolean, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy_utils import UUIDType
from pgvector.sqlalchemy import Vector
from neuraflow.db.base import Base
import uuid

class ExecutionTrace(Base):
    __tablename__ = "execution_traces"

    trace_id: UUID = Column(UUIDType(binary=False), primary_key=True, default=uuid.uuid4)
    task_id: str = Column(String(255), index=True)
    robot_id: str = Column(String(100))
    operator_id: str = Column(String(255))

    started_at: datetime
    completed_at: Optional[datetime]
    duration_seconds: float = Column(Numeric(10, 2))

    steps: List[Dict] = Column(JSONB)
    decisions: List[Dict] = Column(JSONB)
    failures: List[Dict] = Column(JSONB)

    robot_telemetry: Dict = Column(JSONB)
    perception_data: Dict = Column(JSONB)

    success: bool = Column(Boolean)
    optimization_opportunities: List[str] = Column(ARRAY(String))

    created_at: datetime = Column(DateTime, index=True, default=datetime.utcnow)


class TraceEmbedding(Base):
    __tablename__ = "trace_embeddings"

    trace_id: UUID = Column(UUIDType(binary=False), ForeignKey("execution_traces.trace_id"), primary_key=True)
    trace_vector: Vector = Column(Vector(384))
    context_vector: Vector = Column(Vector(384))
    skill_sequence_vector: Vector = Column(Vector(384))
    embedding_model: str = Column(String(100))
    created_at: datetime = Column(DateTime, default=datetime.utcnow)
```

#### 2.5 Run Migrations

```bash
# Initialize Alembic
alembic init migrations

# Create migration
alembic revision --autogenerate -m "Initial schema"

# Apply migration
alembic upgrade head

# Verify tables created
psql $DATABASE_URL -c "\dt"
```

#### Acceptance Criteria
- [ ] All models defined in Python files
- [ ] `docker-compose up` runs without errors
- [ ] Alembic migrations created successfully
- [ ] `psql` shows tables: `skills`, `skill_embeddings`, `robot_capabilities`, `task_states`, `execution_traces`
- [ ] Can insert test record: `INSERT INTO skills VALUES (...)`
- [ ] No SQLAlchemy errors

---

### Day 3: Core Models & Utilities

#### 3.1 Robot Models

File: `neuraflow/models/robot.py`
```python
from enum import Enum
from typing import List, Dict, Optional
from pydantic import BaseModel

class RobotType(str, Enum):
    SENTINEL = "sentinel"    # Humanoid generalist
    TITAN = "titan"          # Cobot arm
    ATLAS = "atlas"          # Mobile manipulator
    ECHO = "echo"            # Autonomous mobile base

class Robot(BaseModel):
    robot_id: str
    robot_type: RobotType
    version: str

    # State
    battery_percent: float
    is_charging: bool

    # Position (if mobile)
    position_x: Optional[float]
    position_y: Optional[float]
    position_z: Optional[float]

    # Capabilities
    available_grippers: List[str]      # ["parallel_jaw", "suction"]
    max_payload_kg: float

    # Status
    is_idle: bool
    current_task_id: Optional[str]

    # Connectivity
    is_online: bool
    last_heartbeat: datetime
```

#### 3.2 Execution Context

File: `neuraflow/models/context.py`
```python
from typing import List, Dict, Optional, Any
from datetime import datetime
from pydantic import BaseModel
from neuraflow.models.robot import Robot
from neuraflow.models.task import TaskStatus

class ExecutionContext(BaseModel):
    """Runtime context for all agents"""

    task_id: str
    task_state: Dict[str, Any]
    robot_fleet: List[Robot]

    # Environmental state
    facility_layout: Dict[str, Any]
    blocked_aisles: List[str]
    human_positions: List[Dict]

    # Perception
    camera_frames: Optional[List[bytes]]
    detected_objects: List[Dict]

    # Timing
    task_start_time: datetime
    current_step_index: int

    # Context for decision-making
    past_decisions: List[Dict]
    failure_count: int
    replan_count: int
```

#### 3.3 Logger Setup

File: `neuraflow/utils/logger.py`
```python
import logging
import os
from logging.handlers import RotatingFileHandler
import sentry_sdk

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

# Sentry integration
sentry_sdk.init(
    dsn=os.getenv("SENTRY_DSN"),
    traces_sample_rate=1.0
)

# Root logger
logging.basicConfig(
    level=LOG_LEVEL,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# File logger
file_handler = RotatingFileHandler(
    'logs/orchestrator.log',
    maxBytes=10485760,  # 10MB
    backupCount=5
)
file_handler.setFormatter(logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
))

logging.getLogger().addHandler(file_handler)

def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
```

#### Acceptance Criteria
- [ ] All Pydantic models defined
- [ ] Logger configured with file rotation
- [ ] Sentry SDK initialized
- [ ] Can import all models without errors
- [ ] `get_logger("test")` works

---

### Day 4: Robot Simulator & Fixtures

#### 4.1 Robot Simulator

File: `neuraflow/simulators/robot_simulator.py`
```python
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from neuraflow.models.robot import Robot, RobotType

class RobotSimulator:
    """
    Simulates robot execution for testing
    No real hardware needed for MVP
    """

    def __init__(self):
        self.robots: Dict[str, Robot] = {}
        self.executing_tasks: Dict[str, Dict] = {}

    def create_robot(
        self,
        robot_id: str,
        robot_type: RobotType,
        battery_percent: float = 100.0
    ) -> Robot:
        """Create a simulated robot"""

        robot = Robot(
            robot_id=robot_id,
            robot_type=robot_type,
            version="2.0.0",
            battery_percent=battery_percent,
            is_charging=False,
            position_x=0.0,
            position_y=0.0,
            position_z=0.0,
            available_grippers=["parallel_jaw", "suction"] if robot_type == RobotType.SENTINEL else ["parallel_jaw"],
            max_payload_kg=5.0 if robot_type == RobotType.SENTINEL else 25.0,
            is_idle=True,
            is_online=True,
            last_heartbeat=datetime.utcnow()
        )

        self.robots[robot_id] = robot
        return robot

    async def execute_skill(
        self,
        robot_id: str,
        skill_id: str,
        inputs: Dict[str, Any],
        duration_seconds: float = 5.0
    ) -> Dict[str, Any]:
        """Simulate skill execution"""

        robot = self.robots.get(robot_id)
        if not robot:
            raise ValueError(f"Robot {robot_id} not found")

        # Mark as executing
        robot.is_idle = False
        robot.current_task_id = f"task-{datetime.utcnow().timestamp()}"

        # Simulate execution
        await asyncio.sleep(duration_seconds)

        # Simulate battery drain
        robot.battery_percent -= 2.0

        # Mark as idle
        robot.is_idle = True
        robot.current_task_id = None

        return {
            "success": True,
            "outputs": {"result": "simulated"},
            "duration_seconds": duration_seconds,
            "energy_used_joules": 50.0
        }

    async def simulate_failure(
        self,
        robot_id: str,
        error_code: str
    ) -> None:
        """Simulate a skill failure"""

        robot = self.robots.get(robot_id)
        if robot:
            robot.is_idle = True
            robot.current_task_id = None
```

#### 4.2 Test Fixtures

File: `tests/fixtures.py`
```python
import pytest
from neuraflow.simulators.robot_simulator import RobotSimulator
from neuraflow.models.robot import RobotType
from neuraflow.db.base import SessionLocal

@pytest.fixture
def robot_simulator():
    """Create robot simulator"""
    simulator = RobotSimulator()
    simulator.create_robot("sentinel-01", RobotType.SENTINEL, battery_percent=85)
    simulator.create_robot("titan-01", RobotType.TITAN, battery_percent=90)
    simulator.create_robot("atlas-01", RobotType.ATLAS, battery_percent=75)
    return simulator

@pytest.fixture
def db_session():
    """Create test database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@pytest.fixture
def mock_execution_context():
    """Create mock execution context"""
    return {
        "task_id": "task-test-001",
        "robot_fleet": [
            {"robot_id": "sentinel-01", "robot_type": "sentinel"},
            {"robot_id": "titan-01", "robot_type": "titan"}
        ],
        "blocked_aisles": [],
        "facility_layout": {}
    }
```

#### Acceptance Criteria
- [ ] RobotSimulator can create robots
- [ ] `execute_skill()` returns successful result
- [ ] Battery drains during execution
- [ ] Fixtures work with pytest
- [ ] Can run: `pytest tests/fixtures.py -v`

---

### Day 5: API Setup & Health Checks

#### 5.1 Create FastAPI App

File: `neuraflow/orchestrator/main.py`
```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os
from neuraflow.utils.logger import get_logger
from neuraflow.db.base import init_db

logger = get_logger(__name__)

app = FastAPI(
    title="RobotSkillOrchestrator",
    description="Multi-agent robot coordination system",
    version="0.1.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    """Initialize on startup"""
    logger.info("Starting RobotSkillOrchestrator...")
    init_db()
    logger.info("Database initialized")

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "0.1.0",
        "service": "RobotSkillOrchestrator"
    }

@app.get("/ready")
async def readiness_check():
    """Readiness check endpoint"""
    # TODO: Check database, Redis, LLM connectivity
    return {"ready": True}

# Import routers (will add in later phases)
# from neuraflow.routes import skills, tasks, robots

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "neuraflow.orchestrator.main:app",
        host="0.0.0.0",
        port=8000,
        reload=os.getenv("DEBUG") == "True"
    )
```

#### 5.2 Run Backend

```bash
cd /Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator

# Start background services
docker-compose up -d

# Wait for services to be ready
sleep 10

# Run backend
uvicorn neuraflow.orchestrator.main:app --reload --port 8000
```

#### 5.3 Test Health Endpoints

```bash
# In another terminal
curl http://localhost:8000/health
curl http://localhost:8000/ready
```

#### Acceptance Criteria
- [ ] FastAPI app starts without errors
- [ ] `GET /health` returns 200 with status "healthy"
- [ ] `GET /ready` returns 200 with ready: true
- [ ] CORS middleware allows requests
- [ ] Logs appear in `logs/orchestrator.log`

---

## PHASE 1 Summary

**Deliverables**:
- ✅ Local development environment (Docker, Python, Poetry)
- ✅ Complete database schema (PostgreSQL + pgvector)
- ✅ Core data models (Skills, Tasks, Traces, Robots)
- ✅ Robot simulator for testing
- ✅ FastAPI app with health checks

**Next**: Move to PHASE 2 to implement agents

---

## PHASE 2: Core Agents (Days 6-15)

**Objective**: Build the 7 core agents and integrate them with LangGraph.

### Day 6-7: Main Conversational Orchestrator

File: `neuraflow/agents/orchestrator.py`

[THIS IS A LONG IMPLEMENTATION - SEE DETAILED CODE BELOW]

...

---

## File Structure Summary

```
neuraflow/
├── orchestrator/
│   ├── __init__.py
│   ├── main.py              ← FastAPI entry point
│   ├── graph.py             ← LangGraph workflow
│   └── state.py             ← Shared task state
│
├── agents/
│   ├── orchestrator.py      ← Main conversational agent
│   ├── perception.py        ← Multimodal context extraction
│   ├── planning.py          ← Task decomposition
│   ├── skill_discovery.py   ← Skill matching
│   ├── safety.py            ← Constraint validation
│   ├── executor.py          ← Skill dispatch
│   ├── feedback.py          ← User feedback
│   └── learning.py          ← Fleet learning
│
├── models/
│   ├── skill.py             ← Skill definition
│   ├── robot.py             ← Robot state
│   ├── task.py              ← Task state
│   ├── trace.py             ← Execution trace
│   ├── context.py           ← Execution context
│   └── constraints.py       ← Safety constraints
│
├── db/
│   ├── base.py              ← SQLAlchemy setup
│   ├── state_manager.py     ← Optimistic locking
│   └── queries.py           ← Common DB operations
│
├── services/
│   ├── skill_vault.py       ← Semantic search
│   ├── embedding.py         ← Vector embeddings
│   └── notification.py      ← Alerts/approvals
│
├── simulators/
│   └── robot_simulator.py   ← Test robot execution
│
├── utils/
│   ├── logger.py            ← Logging setup
│   └── decorators.py        ← Common decorators
│
├── auth/
│   ├── models.py            ← RBAC models
│   ├── policies.py          ← Authorization checks
│   └── audit.py             ← Audit logging
│
├── tests/
│   ├── fixtures.py
│   ├── agents/
│   │   ├── test_orchestrator.py
│   │   ├── test_skill_matcher.py
│   │   ├── test_safety.py
│   │   └── ...
│   ├── integration/
│   │   └── test_workflows.py
│   └── conftest.py
│
├── migrations/              ← Alembic migrations
├── logs/                    ← Application logs
│
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── .env
└── README.md
```

---

## Implementation Checklist

### Phase 1 (Days 1-5)
- [ ] Environment setup + Docker
- [ ] Database schema + migrations
- [ ] Core models + ORM
- [ ] Robot simulator
- [ ] FastAPI app + health checks

### Phase 2 (Days 6-15)
- [ ] Main Orchestrator Agent
- [ ] Perception Agent
- [ ] Planning Agent
- [ ] Skill Discovery Agent
- [ ] Safety Validator Agent
- [ ] Execution Agent
- [ ] Feedback Agent
- [ ] LangGraph workflow
- [ ] Unit tests for each agent

### Phase 3 (Days 16-19)
- [ ] Learning Agent + fleet learning
- [ ] Integration tests (full workflows)
- [ ] Error recovery tests
- [ ] Performance testing

### Phase 4 (Days 20+)
- [ ] Production deployment (Railway + Neon + Vercel)
- [ ] Observability setup (Langfuse + Sentry)
- [ ] Documentation
- [ ] Demo + presentation

---

## Key Principles for Implementation

1. **Test-Driven**: Write tests first, then code
2. **Modular**: Each agent is independently testable
3. **Observable**: Log every decision, integrate Langfuse
4. **Safe**: Constraint validation at every step
5. **Reproducible**: Mocked robots, deterministic tests
6. **Documented**: Comments, docstrings, API docs

---

## Success Criteria for End of Week 1

- [ ] Can start backend: `uvicorn neuraflow.orchestrator.main:app --reload`
- [ ] Can connect to PostgreSQL: `psql $DATABASE_URL`
- [ ] All models are defined and testable
- [ ] Robot simulator works: `pytest tests/simulators/ -v`
- [ ] FastAPI health checks pass
- [ ] No errors in `logs/orchestrator.log`
- [ ] Code passes linting: `ruff check neuraflow/`
- [ ] Code passes type checking: `mypy neuraflow/`

---

## Quick Commands Reference

```bash
# Development
docker-compose up -d                   # Start services
source venv/bin/activate              # Activate Python env
uvicorn neuraflow.orchestrator.main:app --reload  # Start backend

# Database
alembic revision --autogenerate -m "Description"  # Create migration
alembic upgrade head                  # Apply migrations
psql $DATABASE_URL                    # Connect to DB

# Testing
pytest tests/ -v                      # Run all tests
pytest tests/agents/test_orchestrator.py::test_parse_intent -v  # Single test
pytest --cov=neuraflow tests/       # Coverage report

# Code Quality
ruff check neuraflow/                # Linting
ruff check --fix neuraflow/          # Auto-fix
black neuraflow/                     # Formatting
mypy neuraflow/                      # Type checking

# Deployment
docker build -t neuraflow:latest .   # Build image
docker run -p 8000:8000 neuraflow:latest  # Run container
```

---

## Next Steps

1. **Complete PHASE 1** (Days 1-5) following the acceptance criteria above
2. **Then proceed to PHASE 2** where I'll provide detailed agent implementations
3. **Track progress** in the task list (will create next)
4. **Deploy to production** at end of Week 4

Are you ready to start PHASE 1? I can provide more detailed code for any specific component.
