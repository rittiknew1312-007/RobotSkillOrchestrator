"""
RobotSkillOrchestrator - Main FastAPI Application
"""

from fastapi import FastAPI, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List, AsyncGenerator, Dict, Any
from contextlib import asynccontextmanager
import os
import logging
import asyncio
import json
from datetime import datetime

from neuraflow.db.base import SessionLocal, get_db, init_db
from neuraflow.db.repositories import RobotRepository, SkillRepository, TaskRepository, ConstraintRepository, TraceRepository
from neuraflow.simulator import create_default_fleet, SimulationMode
from neuraflow.utils import TaskHelper, RobotHelper, FormatHelper
from neuraflow.agents.workflow import MultiAgentWorkflow
from neuraflow.agents.base import AgentFactory
from neuraflow.llm.groq_client import GroqClient, GroqConfig
from neuraflow.llm.gemini_client import GeminiClient, GeminiConfig

# Setup logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global fleet simulator (for development)
global_fleet = None

# Global workflow instance (for real-time agent orchestration)
global_workflow = None

# WebSocket Connection Manager
class WorkflowConnectionManager:
    """Manages WebSocket connections for real-time workflow updates"""
    
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}
        
    async def connect(self, websocket: WebSocket, task_id: str):
        await websocket.accept()
        if task_id not in self.active_connections:
            self.active_connections[task_id] = []
        self.active_connections[task_id].append(websocket)
        logger.info(f"WebSocket connected for task {task_id}")
        
    def disconnect(self, websocket: WebSocket, task_id: str):
        if task_id in self.active_connections:
            if websocket in self.active_connections[task_id]:
                self.active_connections[task_id].remove(websocket)
                logger.info(f"WebSocket disconnected for task {task_id}")
                
    async def send_task_update(self, task_id: str, message: Dict[str, Any]):
        """Send update to all connections for a specific task"""
        if task_id in self.active_connections:
            disconnected = []
            for connection in self.active_connections[task_id]:
                try:
                    await connection.send_text(json.dumps(message))
                except:
                    disconnected.append(connection)
            
            # Remove disconnected connections
            for conn in disconnected:
                self.active_connections[task_id].remove(conn)

# Global connection manager
connection_manager = WorkflowConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Lifespan context manager for FastAPI app startup and shutdown.
    Modern replacement for @app.on_event() decorator (deprecated).
    """
    global global_fleet

    # Startup
    logger.info("=" * 60)
    logger.info("🚀 RobotSkillOrchestrator Starting...")
    logger.info("=" * 60)
    logger.info(f"Environment: {os.getenv('LOG_LEVEL')}")
    logger.info(f"Timestamp: {datetime.utcnow().isoformat()}")

    # Initialize database
    try:
        init_db()
        logger.info("✅ Database initialized")
    except Exception as e:
        logger.error(f"⚠️  Database initialization: {e}")

    # Initialize fleet simulator
    mode = SimulationMode(os.getenv("SIM_MODE", "realistic"))
    global_fleet = create_default_fleet(mode)
    logger.info(f"✅ Fleet simulator initialized ({mode.value})")
    
    # Initialize MultiAgent Workflow
    try:
        global global_workflow
        session = SessionLocal()
        
        # Initialize repositories
        robot_repo = RobotRepository(session)
        skill_repo = SkillRepository(session)
        task_repo = TaskRepository(session)
        constraint_repo = ConstraintRepository(session)
        trace_repo = TraceRepository(session)
        
        # Initialize LLM clients using UnifiedLLMClient
        from neuraflow.llm.unified_client import UnifiedLLMClient
        
        # Create UnifiedLLMClient (it will read API keys from environment)
        llm_client = UnifiedLLMClient()
        logger.info("✅ Unified LLM client initialized")
        
        # Create agent factory with all dependencies
        agent_factory = AgentFactory(
            robot_repo=robot_repo,
            skill_repo=skill_repo,
            task_repo=task_repo,
            constraint_repo=constraint_repo,
            trace_repo=trace_repo,
            user_repo=None,  # Optional parameter
            llm_client=llm_client
        )
        
        # Initialize the MultiAgentWorkflow
        global_workflow = MultiAgentWorkflow(agent_factory)
        logger.info("✅ MultiAgentWorkflow initialized")
        
    except Exception as e:
        logger.warning(f"⚠️ MultiAgentWorkflow initialization failed: {e}")
        logger.info("🔄 Demo will run without real LLM workflow")
    
    logger.info("=" * 60)

    yield

    # Shutdown
    logger.info("=" * 60)
    logger.info("🛑 RobotSkillOrchestrator Shutting Down...")
    logger.info("=" * 60)


# Create FastAPI app with lifespan
app = FastAPI(
    title="RobotSkillOrchestrator",
    description="Multi-agent cognitive orchestration system for heterogeneous robot fleets",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request/Response Models
class TaskRequest(BaseModel):
    """Task request model"""
    instruction: str
    context: Optional[dict] = {}

class TaskResponse(BaseModel):
    """Task response model"""
    task_id: str
    status: str
    message: str

class RobotStatusResponse(BaseModel):
    """Robot status response"""
    robot_id: str
    status: str
    battery_percent: float
    is_busy: bool

# Health check endpoint
@app.get("/health")
async def health_check():
    """
    Health check endpoint
    Returns: Service health status
    """
    return {
        "status": "healthy",
        "version": "0.1.0",
        "service": "RobotSkillOrchestrator",
        "timestamp": datetime.utcnow().isoformat()
    }

@app.get("/ready")
async def readiness_check(db: Session = Depends(get_db)):
    """
    Readiness check endpoint
    Verifies all dependencies are available
    """
    try:
        # Check database
        db.execute("SELECT 1")
        db_ok = True
    except Exception as e:
        logger.error(f"Database check failed: {e}")
        db_ok = False

    ready = db_ok
    return {
        "ready": ready,
        "dependencies": {
            "database": "ok" if db_ok else "error",
            "fleet_simulator": "ok" if global_fleet else "error"
        },
        "timestamp": datetime.utcnow().isoformat()
    }

# WebSocket Endpoint for Real-Time Task Updates
@app.websocket("/ws/tasks/{task_id}")
async def websocket_task_updates(websocket: WebSocket, task_id: str):
    """WebSocket endpoint for real-time task progress updates"""
    await connection_manager.connect(websocket, task_id)
    try:
        while True:
            # Keep connection alive and listen for disconnection
            await websocket.receive_text()
    except WebSocketDisconnect:
        connection_manager.disconnect(websocket, task_id)

# Task Management Endpoints

@app.post("/api/v1/tasks", response_model=TaskResponse)
async def create_task(
    task_req: TaskRequest,
    db: Session = Depends(get_db)
):
    """
    Create a new task from natural language instruction and execute it with real MultiAgentWorkflow
    """
    logger.info(f"Creating task: {task_req.instruction[:50]}...")

    try:
        task_repo = TaskRepository(db)
        task_id = TaskHelper.generate_task_id()

        # Create task in database
        task = task_repo.create_task_state(
            task_id=task_id,
            operator_id="demo-operator",
            user_instruction=task_req.instruction,
            context_input=task_req.context,
            status="pending"
        )

        # Execute workflow asynchronously
        if global_workflow:
            asyncio.create_task(execute_workflow_with_updates(task_id, task_req.instruction, task_req.context, db))
        else:
            logger.warning("⚠️ No workflow available - task created but not executed")

        return TaskResponse(
            task_id=task_id,
            status="pending",
            message=f"Task created: {task_id}"
        )
    except Exception as e:
        logger.error(f"Error creating task: {e}")
        raise HTTPException(status_code=400, detail=str(e))

async def execute_workflow_with_updates(task_id: str, instruction: str, context: Dict[str, Any], db: Session):
    """Execute the real MultiAgentWorkflow with real-time WebSocket updates"""
    try:
        logger.info(f"🚀 Starting workflow execution for task {task_id}")
        
        # Notify WebSocket clients that execution started
        await connection_manager.send_task_update(task_id, {
            "type": "task_started",
            "task_id": task_id,
            "status": "executing",
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Execute the real LangGraph workflow
        final_state = await global_workflow.run(instruction, context)
        
        # Send workflow completion update
        await connection_manager.send_task_update(task_id, {
            "type": "task_completed",
            "task_id": task_id,
            "status": "completed" if final_state.get("workflow_complete") else "failed",
            "result": {
                "workflow_status": final_state.get("workflow_status"),
                "execution_results": final_state.get("execution_results", []),
                "errors": final_state.get("errors", [])
            },
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Update task status in database
        task_repo = TaskRepository(db)
        task_repo.update_task_status(
            task_id, 
            "completed" if final_state.get("workflow_complete") else "failed"
        )
        
        logger.info(f"✅ Workflow completed for task {task_id}")
        
    except Exception as e:
        logger.error(f"❌ Workflow execution failed for task {task_id}: {e}")
        
        # Send error update
        await connection_manager.send_task_update(task_id, {
            "type": "task_error",
            "task_id": task_id,
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Update task status in database
        task_repo = TaskRepository(db)
        task_repo.update_task_status(task_id, "failed")

@app.get("/api/v1/tasks")
async def list_tasks(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db)
):
    """
    List all tasks, optionally filtered by status
    """
    try:
        task_repo = TaskRepository(db)
        
        if status:
            tasks = task_repo.get_tasks_by_status(status)
        else:
            # Get tasks with various statuses and combine them
            all_tasks = []
            for status_type in ["pending", "executing", "completed", "failed"]:
                tasks_by_status = task_repo.get_tasks_by_status(status_type)
                all_tasks.extend(tasks_by_status)
            tasks = all_tasks

        return [
            {
                "task_id": task.task_id,
                "status": task.status,
                "operator_id": task.operator_id,
                "instruction": task.user_instruction,
                "created_at": task.created_at.isoformat(),
                "completed_at": task.completed_at.isoformat() if task.completed_at else None
            }
            for task in tasks
        ]
    except Exception as e:
        logger.error(f"Error listing tasks: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/v1/tasks/{task_id}")
async def get_task(
    task_id: str,
    db: Session = Depends(get_db)
):
    """
    Get task status and details
    """
    try:
        task_repo = TaskRepository(db)
        task = task_repo.get_task_by_id(task_id)

        if not task:
            raise HTTPException(status_code=404, detail="Task not found")

        return {
            "task_id": task.task_id,
            "status": task.status,
            "operator_id": task.operator_id,
            "instruction": task.user_instruction,
            "created_at": task.created_at.isoformat(),
            "completed_at": task.completed_at.isoformat() if task.completed_at else None
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting task: {e}")
        raise HTTPException(status_code=400, detail=str(e))

# Robot Management Endpoints

@app.get("/api/v1/robots", response_model=List[RobotStatusResponse])
async def list_robots(db: Session = Depends(get_db)):
    """
    List all robots and their status
    """
    try:
        robot_repo = RobotRepository(db)
        robots = robot_repo.get_all()

        return [
            RobotStatusResponse(
                robot_id=robot.robot_id,
                status=robot.status,
                battery_percent=float(robot.battery_percent or 0),
                is_busy=robot.status == "active"
            )
            for robot in robots
        ]
    except Exception as e:
        logger.error(f"Error listing robots: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/v1/robots/{robot_id}")
async def get_robot_status(
    robot_id: str,
    db: Session = Depends(get_db)
):
    """
    Get detailed status of a specific robot
    """
    try:
        robot_repo = RobotRepository(db)
        robot = robot_repo.get_robot_by_id(robot_id)

        if not robot:
            raise HTTPException(status_code=404, detail="Robot not found")

        # Get recent telemetry
        telemetry_history = robot_repo.get_robot_state_history(robot_id, limit=5)

        return {
            "robot_id": robot.robot_id,
            "robot_type": robot.robot_type,
            "status": robot.status,
            "battery_percent": float(robot.battery_percent or 0),
            "location": robot.location,
            "current_skill": robot.current_skill,
            "is_connected": robot.is_connected,
            "last_heartbeat": robot.last_heartbeat.isoformat() if robot.last_heartbeat else None,
            "telemetry_history": [
                {
                    "timestamp": t.timestamp.isoformat(),
                    "battery": float(t.battery_percent),
                    "status": t.status
                }
                for t in telemetry_history
            ]
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting robot status: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/v1/robots/{robot_id}/charge")
async def charge_robot(
    robot_id: str,
    target_percent: float = Query(100.0, ge=0, le=100),
    db: Session = Depends(get_db)
):
    """
    Initiate robot charging
    """
    try:
        robot_repo = RobotRepository(db)
        robot = robot_repo.get_robot_by_id(robot_id)

        if not robot:
            raise HTTPException(status_code=404, detail="Robot not found")

        robot_repo.update_robot_status(robot_id, "charging")
        # In production, would send command to actual robot
        # For now, simulate
        if global_fleet:
            sim_robot = global_fleet.get_robot(robot_id)
            if sim_robot:
                import asyncio
                asyncio.create_task(sim_robot.charge(target_percent))

        return {
            "robot_id": robot_id,
            "status": "charging",
            "target_percent": target_percent,
            "message": f"Charging {robot_id} to {target_percent}%"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error charging robot: {e}")
        raise HTTPException(status_code=400, detail=str(e))

# Skill Management Endpoints

@app.get("/api/v1/skills")
async def list_skills(
    category: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    List available skills, optionally filtered by category
    """
    try:
        skill_repo = SkillRepository(db)

        if category:
            skills = skill_repo.get_skills_by_category(category)
        else:
            skills = skill_repo.get_all_active_skills()

        return {
            "skill_count": len(skills),
            "skills": [
                {
                    "skill_id": skill.skill_id,
                    "name": skill.skill_name,
                    "category": skill.category,
                    "description": skill.description,
                    "version": skill.skill_version
                }
                for skill in skills
            ]
        }
    except Exception as e:
        logger.error(f"Error listing skills: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/v1/skills/{skill_id}")
async def get_skill_details(
    skill_id: str,
    db: Session = Depends(get_db)
):
    """
    Get detailed information about a specific skill
    """
    try:
        skill_repo = SkillRepository(db)
        skill = skill_repo.get_skill_by_id(skill_id)

        if not skill:
            raise HTTPException(status_code=404, detail="Skill not found")

        return {
            "skill_id": skill.skill_id,
            "name": skill.skill_name,
            "version": skill.skill_version,
            "category": skill.category,
            "description": skill.description,
            "input_schema": skill.input_schema,
            "output_schema": skill.output_schema,
            "failure_modes": skill.failure_modes,
            "performance_profile": skill.performance_profile,
            "safety_metadata": skill.safety_metadata
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting skill details: {e}")
        raise HTTPException(status_code=400, detail=str(e))

# System Information Endpoints

@app.get("/api/v1/system/info")
async def system_info():
    """
    Get system information and statistics
    """
    if not global_fleet:
        raise HTTPException(status_code=503, detail="Fleet not initialized")

    fleet_status = global_fleet.get_fleet_status()

    return {
        "system": "RobotSkillOrchestrator",
        "version": "0.1.0",
        "timestamp": datetime.utcnow().isoformat(),
        "fleet": {
            "robot_count": fleet_status["robot_count"],
            "available_count": fleet_status["available_count"],
            "avg_battery": round(fleet_status["avg_battery"], 2),
            "robots": fleet_status["robots"]
        }
    }

@app.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "service": "RobotSkillOrchestrator",
        "version": "0.1.0",
        "description": "Multi-agent robot coordination system",
        "endpoints": {
            "health": "/health",
            "ready": "/ready",
            "docs": "/api/docs",
            "openapi": "/api/openapi.json",
            "websocket": "/ws/tasks/{task_id}",
            "api_v1": "/api/v1"
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "neuraflow.orchestrator.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
