"""
RobotSkillOrchestrator - Main FastAPI Application
"""

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Optional, List, AsyncGenerator
from contextlib import asynccontextmanager
import os
import logging
from datetime import datetime

from neuraflow.db.base import SessionLocal, get_db, init_db
from neuraflow.db.repositories import RobotRepository, SkillRepository, TaskRepository
from neuraflow.simulator import create_default_fleet, SimulationMode
from neuraflow.utils import TaskHelper, RobotHelper, FormatHelper

# Setup logging
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global fleet simulator (for development)
global_fleet = None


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

# Task Management Endpoints

@app.post("/api/v1/tasks", response_model=TaskResponse)
async def create_task(
    task_req: TaskRequest,
    db: Session = Depends(get_db)
):
    """
    Create a new task from natural language instruction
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

        return TaskResponse(
            task_id=task_id,
            status="pending",
            message=f"Task created: {task_id}"
        )
    except Exception as e:
        logger.error(f"Error creating task: {e}")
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
    """Root endpoint"""
    return {
        "service": "RobotSkillOrchestrator",
        "version": "0.1.0",
        "docs": "/api/docs",
        "endpoints": {
            "health": "/health",
            "ready": "/ready",
            "api_v1": "/api/v1"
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
            "openapi": "/api/openapi.json"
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
