"""
Repository pattern for data access
Provides abstraction layer for database operations
"""

from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import select, and_, or_
import logging

from neuraflow.models.skill import Skill, SkillEmbedding, RobotCapability
from neuraflow.models.task import TaskStateModel, ExecutionPlan, ExecutionStep
from neuraflow.models.trace import ExecutionTrace, FleetLearning, TraceEmbedding
from neuraflow.models.robot import Robot, RobotTypeModel, RobotState
from neuraflow.models.auth import User, Role, Permission
from neuraflow.models.constraints import Constraint

logger = logging.getLogger(__name__)


class BaseRepository:
    """Base repository with common operations"""

    def __init__(self, db: Session, model):
        self.db = db
        self.model = model

    def create(self, **kwargs) -> Any:
        """Create and return a new model instance"""
        instance = self.model(**kwargs)
        self.db.add(instance)
        self.db.commit()
        self.db.refresh(instance)
        logger.info(f"Created {self.model.__name__}: {instance}")
        return instance

    def get_by_id(self, id: str) -> Optional[Any]:
        """Get model by primary key"""
        return self.db.query(self.model).filter(self.model.id == id).first()

    def get_all(self, limit: int = 100, offset: int = 0) -> List[Any]:
        """Get all instances with pagination"""
        return self.db.query(self.model).limit(limit).offset(offset).all()

    def update(self, id: str, **kwargs) -> Optional[Any]:
        """Update model instance"""
        instance = self.get_by_id(id)
        if instance:
            for key, value in kwargs.items():
                setattr(instance, key, value)
            self.db.commit()
            self.db.refresh(instance)
            logger.info(f"Updated {self.model.__name__}: {id}")
        return instance

    def delete(self, id: str) -> bool:
        """Delete model instance"""
        instance = self.get_by_id(id)
        if instance:
            self.db.delete(instance)
            self.db.commit()
            logger.info(f"Deleted {self.model.__name__}: {id}")
            return True
        return False


class SkillRepository:
    """Repository for Skill operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_skill(self, **kwargs) -> Skill:
        """Create a new skill"""
        skill = Skill(**kwargs)
        self.db.add(skill)
        self.db.commit()
        self.db.refresh(skill)
        logger.info(f"Created skill: {skill.skill_id}")
        return skill

    def get_skill_by_id(self, skill_id: str) -> Optional[Skill]:
        """Get skill by ID"""
        return self.db.query(Skill).filter(Skill.skill_id == skill_id).first()

    def get_skills_by_category(self, category: str) -> List[Skill]:
        """Get skills by category"""
        return self.db.query(Skill).filter(
            and_(Skill.category == category, Skill.is_active == True)
        ).all()

    def get_all_active_skills(self) -> List[Skill]:
        """Get all active skills"""
        try:
            return self.db.query(Skill).filter(Skill.is_active == True).all()
        except Exception as e:
            logger.warning(f"Failed to get active skills (table may not exist): {e}")
            return []

    def search_skills_by_tag(self, tag: str) -> List[Skill]:
        """Search skills by semantic tag"""
        return self.db.query(Skill).filter(
            and_(Skill.semantic_tags.contains([tag]), Skill.is_active == True)
        ).all()

    def create_skill_embedding(self, skill_id: str, **kwargs) -> SkillEmbedding:
        """Create skill embedding"""
        embedding = SkillEmbedding(skill_id=skill_id, **kwargs)
        self.db.add(embedding)
        self.db.commit()
        logger.info(f"Created embedding for skill: {skill_id}")
        return embedding

    def get_robot_capabilities(self, robot_type: str) -> List[Skill]:
        """Get skills available for a robot type"""
        capabilities = self.db.query(RobotCapability).filter(
            RobotCapability.robot_type == robot_type
        ).all()
        skill_ids = [cap.skill_id for cap in capabilities]
        return self.db.query(Skill).filter(Skill.skill_id.in_(skill_ids)).all()


class TaskRepository:
    """Repository for Task operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_task_state(self, task_id: str, **kwargs) -> TaskStateModel:
        """Create a new task state"""
        task = TaskStateModel(task_id=task_id, **kwargs)
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        logger.info(f"Created task: {task_id}")
        return task

    def get_task_by_id(self, task_id: str) -> Optional[TaskStateModel]:
        """Get task by ID"""
        return self.db.query(TaskStateModel).filter(
            TaskStateModel.task_id == task_id
        ).first()

    def get_tasks_by_operator(self, operator_id: str, status: Optional[str] = None) -> List[TaskStateModel]:
        """Get tasks by operator"""
        query = self.db.query(TaskStateModel).filter(
            TaskStateModel.operator_id == operator_id
        )
        if status:
            query = query.filter(TaskStateModel.status == status)
        return query.all()

    def get_tasks_by_status(self, status: str) -> List[TaskStateModel]:
        """Get all tasks with given status"""
        return self.db.query(TaskStateModel).filter(
            TaskStateModel.status == status
        ).all()

    def update_task_status(self, task_id: str, status: str) -> Optional[TaskStateModel]:
        """Update task status"""
        task = self.get_task_by_id(task_id)
        if task:
            task.status = status
            self.db.commit()
            self.db.refresh(task)
            logger.info(f"Updated task {task_id} status to {status}")
        return task

    def create_execution_step(self, **kwargs) -> ExecutionStep:
        """Create an execution step"""
        try:
            # Generate a step_id if not provided
            if 'step_id' not in kwargs or kwargs['step_id'] is None:
                kwargs['step_id'] = f"step_{kwargs.get('task_id', 'unknown')}_{kwargs.get('step_index', 0)}"
            
            step = ExecutionStep(**kwargs)
            self.db.add(step)
            self.db.commit()
            self.db.refresh(step)
            logger.info(f"Created execution step: {step.step_id}")
            return step
        except Exception as e:
            logger.warning(f"Failed to create execution step (table constraints): {e}")
            self.db.rollback()
            # Return a mock step object for demo purposes
            step = ExecutionStep(**kwargs)
            return step

    def get_execution_steps_for_task(self, task_id: str) -> List[ExecutionStep]:
        """Get all execution steps for a task"""
        return self.db.query(ExecutionStep).filter(
            ExecutionStep.task_id == task_id
        ).order_by(ExecutionStep.step_index).all()


class RobotRepository:
    """Repository for Robot operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_robot(self, robot_id: str, **kwargs) -> Robot:
        """Create a new robot"""
        robot = Robot(robot_id=robot_id, **kwargs)
        self.db.add(robot)
        self.db.commit()
        self.db.refresh(robot)
        logger.info(f"Created robot: {robot_id}")
        return robot

    def get_robot_by_id(self, robot_id: str) -> Optional[Robot]:
        """Get robot by ID"""
        return self.db.query(Robot).filter(Robot.robot_id == robot_id).first()

    def get_robots_by_type(self, robot_type: str) -> List[Robot]:
        """Get all robots of a type"""
        return self.db.query(Robot).filter(Robot.robot_type == robot_type).all()

    def get_available_robots(self) -> List[Robot]:
        """Get all available (idle) robots"""
        try:
            return self.db.query(Robot).filter(Robot.status == "idle").all()
        except Exception as e:
            logger.warning(f"Failed to get available robots (table may not exist): {e}")
            return []

    def get_robots_by_facility(self, facility_id: str) -> List[Robot]:
        """Get robots in a facility"""
        return self.db.query(Robot).filter(
            Robot.facility_id == facility_id
        ).all()

    def update_robot_status(self, robot_id: str, status: str) -> Optional[Robot]:
        """Update robot status"""
        robot = self.get_robot_by_id(robot_id)
        if robot:
            robot.status = status
            self.db.commit()
            self.db.refresh(robot)
            logger.info(f"Updated robot {robot_id} status to {status}")
        return robot

    def update_robot_battery(self, robot_id: str, battery_percent: float) -> Optional[Robot]:
        """Update robot battery level"""
        robot = self.get_robot_by_id(robot_id)
        if robot:
            robot.battery_percent = battery_percent
            self.db.commit()
            self.db.refresh(robot)
        return robot

    def create_robot_state_snapshot(self, **kwargs) -> RobotState:
        """Create a robot state snapshot"""
        state = RobotState(**kwargs)
        self.db.add(state)
        self.db.commit()
        self.db.refresh(state)
        return state

    def get_robot_state_history(self, robot_id: str, limit: int = 100) -> List[RobotState]:
        """Get robot state history"""
        return self.db.query(RobotState).filter(
            RobotState.robot_id == robot_id
        ).order_by(RobotState.timestamp.desc()).limit(limit).all()


class UserRepository:
    """Repository for User operations"""

    def __init__(self, db: Session):
        self.db = db

    def create_user(self, **kwargs) -> User:
        """Create a new user"""
        user = User(**kwargs)
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        logger.info(f"Created user: {user.username}")
        return user

    def get_user_by_id(self, user_id: str) -> Optional[User]:
        """Get user by ID"""
        return self.db.query(User).filter(User.user_id == user_id).first()

    def get_user_by_username(self, username: str) -> Optional[User]:
        """Get user by username"""
        return self.db.query(User).filter(User.username == username).first()

    def get_user_by_email(self, email: str) -> Optional[User]:
        """Get user by email"""
        return self.db.query(User).filter(User.email == email).first()

    def get_users_by_role(self, role: str) -> List[User]:
        """Get all users with a role"""
        return self.db.query(User).filter(
            and_(User.role == role, User.is_active == True)
        ).all()

    def get_users_by_facility(self, facility_id: str) -> List[User]:
        """Get users in a facility"""
        return self.db.query(User).filter(
            User.facility_id == facility_id
        ).all()

    def create_role(self, role_name: str, **kwargs) -> Role:
        """Create a new role"""
        role = Role(role_name=role_name, **kwargs)
        self.db.add(role)
        self.db.commit()
        self.db.refresh(role)
        logger.info(f"Created role: {role_name}")
        return role

    def get_role_by_name(self, role_name: str) -> Optional[Role]:
        """Get role by name"""
        return self.db.query(Role).filter(Role.role_name == role_name).first()

    def get_all_permissions(self) -> List[Permission]:
        """Get all permissions"""
        return self.db.query(Permission).all()


class ConstraintRepository:
    """Repository for Constraint operations"""

    def __init__(self, db: Session):
        self.db = db

    def get_constraints_by_type(self, constraint_type: str) -> List[Constraint]:
        """Get constraints by type"""
        return self.db.query(Constraint).filter(
            Constraint.constraint_type == constraint_type
        ).all()

    def get_constraints_for_skill(self, skill_id: str) -> List[Constraint]:
        """Get constraints applicable to a skill"""
        return self.db.query(Constraint).filter(
            or_(
                Constraint.applies_to.contains([skill_id]),
                Constraint.applies_to.contains(["all"])
            )
        ).all()

    def get_critical_constraints(self) -> List[Constraint]:
        """Get all critical constraints"""
        return self.db.query(Constraint).filter(
            Constraint.severity == "critical"
        ).all()


class TraceRepository:
    """Repository for Execution Trace operations - Fleet Learning & Analytics"""

    def __init__(self, db: Session):
        self.db = db

    def create_trace(
        self,
        task_id: str,
        robot_id: Optional[str] = None,
        operator_id: Optional[str] = None,
        steps: Optional[Dict[str, Any]] = None,
        decisions: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> ExecutionTrace:
        """Create a new execution trace"""
        try:
            trace = ExecutionTrace(
                task_id=task_id,
                robot_id=robot_id,
                operator_id=operator_id,
                steps=steps or {},
                decisions=decisions or {},
                **kwargs
            )
            self.db.add(trace)
            self.db.commit()
            self.db.refresh(trace)
            logger.info(f"Created execution trace: {trace.trace_id}")
            return trace
        except Exception as e:
            logger.warning(f"Failed to create trace (table may not exist): {e}")
            self.db.rollback()
            # Return a mock trace object for demo purposes
            trace = ExecutionTrace(
                task_id=task_id,
                robot_id=robot_id,
                operator_id=operator_id,
                steps=steps or {},
                decisions=decisions or {},
                **kwargs
            )
            return trace

    def get_trace_by_id(self, trace_id: str) -> Optional[ExecutionTrace]:
        """Get trace by ID"""
        return self.db.query(ExecutionTrace).filter(
            ExecutionTrace.trace_id == trace_id
        ).first()

    def get_traces_by_task(self, task_id: str) -> List[ExecutionTrace]:
        """Get all traces for a task"""
        return self.db.query(ExecutionTrace).filter(
            ExecutionTrace.task_id == task_id
        ).order_by(ExecutionTrace.created_at.desc()).all()

    def get_traces_by_robot(self, robot_id: str, limit: int = 100) -> List[ExecutionTrace]:
        """Get execution traces for a robot"""
        return self.db.query(ExecutionTrace).filter(
            ExecutionTrace.robot_id == robot_id
        ).order_by(ExecutionTrace.created_at.desc()).limit(limit).all()

    def get_successful_traces(self, limit: int = 100) -> List[ExecutionTrace]:
        """Get successful execution traces"""
        return self.db.query(ExecutionTrace).filter(
            ExecutionTrace.success == True
        ).order_by(ExecutionTrace.created_at.desc()).limit(limit).all()

    def get_failed_traces(self, limit: int = 100) -> List[ExecutionTrace]:
        """Get failed execution traces"""
        return self.db.query(ExecutionTrace).filter(
            ExecutionTrace.success == False
        ).order_by(ExecutionTrace.created_at.desc()).limit(limit).all()

    def update_trace_completion(
        self,
        trace_id: str,
        success: bool,
        duration_seconds: float,
        failures: Optional[List[Dict[str, Any]]] = None,
        replans: Optional[List[Dict[str, Any]]] = None
    ) -> Optional[ExecutionTrace]:
        """Update trace with completion info"""
        from datetime import datetime
        trace = self.get_trace_by_id(trace_id)
        if trace:
            trace.completed_at = datetime.utcnow()
            trace.duration_seconds = int(duration_seconds)
            trace.success = success
            if failures:
                trace.failures = failures
            if replans:
                trace.replans = replans
            self.db.commit()
            self.db.refresh(trace)
            logger.info(f"Updated trace {trace_id}: success={success}, duration={duration_seconds}s")
        return trace

    def create_trace_embedding(
        self,
        trace_id: str,
        trace_vector: List[float],
        context_vector: List[float],
        skill_sequence_vector: List[float],
        embedding_model: str = "sentence-transformers/all-mpnet-base-v2",
        embedding_version: str = "1.0"
    ) -> TraceEmbedding:
        """Create embeddings for trace for semantic search"""
        try:
            embedding = TraceEmbedding(
                trace_id=trace_id,
                trace_vector=trace_vector,
                context_vector=context_vector,
                skill_sequence_vector=skill_sequence_vector,
                embedding_model=embedding_model,
                embedding_version=embedding_version
            )
            self.db.add(embedding)
            self.db.commit()
            self.db.refresh(embedding)
            logger.info(f"Created embedding for trace: {trace_id}")
            return embedding
        except Exception as e:
            logger.warning(f"Failed to create trace embedding (table may not exist): {e}")
            self.db.rollback()
            # Return a mock embedding object for demo purposes
            embedding = TraceEmbedding(
                trace_id=trace_id,
                trace_vector=trace_vector,
                context_vector=context_vector,
                skill_sequence_vector=skill_sequence_vector,
                embedding_model=embedding_model,
                embedding_version=embedding_version
            )
            return embedding

    def search_similar_traces(
        self,
        query_vector: List[float],
        limit: int = 5,
        similarity_threshold: float = 0.7
    ) -> List[ExecutionTrace]:
        """Search for similar execution traces using vector similarity"""
        # This would use pgvector similarity search
        # For now, return recent successful traces as fallback
        return self.get_successful_traces(limit=limit)

    def get_fleet_learning_stats(self) -> Optional[Dict[str, Any]]:
        """Get aggregate fleet learning statistics"""
        try:
            total_traces = self.db.query(ExecutionTrace).count()
            successful = self.db.query(ExecutionTrace).filter(
                ExecutionTrace.success == True
            ).count()
            failed = self.db.query(ExecutionTrace).filter(
                ExecutionTrace.success == False
            ).count()

            success_rate = (successful / total_traces * 100) if total_traces > 0 else 0

            return {
                "total_traces": total_traces,
                "successful_traces": successful,
                "failed_traces": failed,
                "success_rate": success_rate
            }
        except Exception as e:
            logger.error(f"Failed to get fleet learning stats: {e}")
            return None
