"""
Database seeding utilities
Populates initial data for development and testing
"""

import logging
from sqlalchemy.orm import Session
import uuid

from neuraflow.models.skill import Skill, RobotCapability, SAMPLE_SKILLS
from neuraflow.models.robot import Robot, RobotTypeModel, SAMPLE_ROBOT_TYPES, SAMPLE_ROBOTS
from neuraflow.models.auth import User, Role, Permission, SAMPLE_PERMISSIONS, SAMPLE_ROLES
from neuraflow.models.constraints import Constraint, ConstraintType, ConstraintSeverity

logger = logging.getLogger(__name__)


def seed_robot_types(db: Session) -> None:
    """Seed robot type definitions"""
    logger.info("Seeding robot types...")

    for robot_type_data in SAMPLE_ROBOT_TYPES:
        robot_type_str = robot_type_data["robot_type"]
        existing = db.query(RobotTypeModel).filter(
            RobotTypeModel.robot_type == robot_type_str
        ).first()

        if existing:
            logger.info(f"Robot type {robot_type_data['robot_type']} already exists")
            continue

        robot_type = RobotTypeModel(**robot_type_data)
        db.add(robot_type)
        logger.info(f"Created robot type: {robot_type_data['robot_type']}")

    db.commit()


def seed_robots(db: Session) -> None:
    """Seed robot instances"""
    logger.info("Seeding robots...")

    for robot_data in SAMPLE_ROBOTS:
        existing = db.query(Robot).filter(
            Robot.robot_id == robot_data["robot_id"]
        ).first()

        if existing:
            logger.info(f"Robot {robot_data['robot_id']} already exists")
            continue

        robot = Robot(**robot_data)
        db.add(robot)
        logger.info(f"Created robot: {robot_data['robot_id']}")

    db.commit()


def seed_skills(db: Session) -> None:
    """Seed skill definitions"""
    logger.info("Seeding skills...")

    for skill_data in SAMPLE_SKILLS:
        existing = db.query(Skill).filter(
            Skill.skill_id == skill_data["skill_id"]
        ).first()

        if existing:
            logger.info(f"Skill {skill_data['skill_id']} already exists")
            continue

        skill = Skill(**skill_data)
        db.add(skill)
        logger.info(f"Created skill: {skill_data['skill_id']}")

    db.commit()


def seed_robot_capabilities(db: Session) -> None:
    """Seed robot-to-skill capability mappings"""
    logger.info("Seeding robot capabilities...")

    # MAV can perform: navigate, detect, pick, place
    mav_capabilities = [
        ("mav", "skill/navigate"),
        ("mav", "skill/detect_objects"),
        ("mav", "skill/pick_object"),
        ("mav", "skill/place_object"),
    ]

    # MAiRA can perform: pick, place, inspect, load_machine
    maira_capabilities = [
        ("maira", "skill/pick_object"),
        ("maira", "skill/place_object"),
        ("maira", "skill/inspect_quality"),
    ]

    all_capabilities = mav_capabilities + maira_capabilities

    for robot_type, skill_id in all_capabilities:
        existing = db.query(RobotCapability).filter(
            (RobotCapability.robot_type == robot_type) &
            (RobotCapability.skill_id == skill_id)
        ).first()

        if existing:
            logger.info(f"Capability {robot_type}-{skill_id} already exists")
            continue

        capability = RobotCapability(
            robot_type=robot_type,
            skill_id=skill_id,
            max_payload_kg=5.0 if robot_type == "mav" else 3.0,
            precision_mm=10.0 if robot_type == "maira" else 50.0,
            speed_profile="normal"
        )
        db.add(capability)
        logger.info(f"Created capability: {robot_type} -> {skill_id}")

    db.commit()


def seed_permissions(db: Session) -> None:
    """Seed permissions"""
    logger.info("Seeding permissions...")

    for perm_data in SAMPLE_PERMISSIONS:
        existing = db.query(Permission).filter(
            (Permission.resource == perm_data["resource"]) &
            (Permission.action == perm_data["action"])
        ).first()

        if existing:
            logger.info(f"Permission {perm_data['resource']}:{perm_data['action']} already exists")
            continue

        permission = Permission(
            permission_id=str(uuid.uuid4()),
            resource=perm_data["resource"],
            action=perm_data["action"],
            description=perm_data["description"]
        )
        db.add(permission)
        logger.info(f"Created permission: {perm_data['resource']}:{perm_data['action']}")

    db.commit()


def seed_roles(db: Session) -> None:
    """Seed roles"""
    logger.info("Seeding roles...")

    for role_data in SAMPLE_ROLES:
        existing = db.query(Role).filter(
            Role.role_name == role_data["role_name"]
        ).first()

        if existing:
            logger.info(f"Role {role_data['role_name']} already exists")
            continue

        role = Role(
            role_id=str(uuid.uuid4()),
            role_name=role_data["role_name"],
            description=role_data["description"],
            is_system_role=role_data["is_system_role"],
            permission_ids=role_data["permission_ids"]
        )
        db.add(role)
        logger.info(f"Created role: {role_data['role_name']}")

    db.commit()


def seed_default_users(db: Session) -> None:
    """Seed default users for testing"""
    logger.info("Seeding default users...")

    default_users = [
        {
            "user_id": str(uuid.uuid4()),
            "username": "admin",
            "email": "admin@warehouse.local",
            "full_name": "Administrator",
            "role": "admin",
            "is_active": True,
            "is_verified": True,
        },
        {
            "user_id": str(uuid.uuid4()),
            "username": "supervisor",
            "email": "supervisor@warehouse.local",
            "full_name": "Warehouse Supervisor",
            "role": "supervisor",
            "facility_id": "warehouse_a",
            "is_active": True,
            "is_verified": True,
        },
        {
            "user_id": str(uuid.uuid4()),
            "username": "operator1",
            "email": "operator1@warehouse.local",
            "full_name": "John Operator",
            "role": "operator",
            "facility_id": "warehouse_a",
            "is_active": True,
            "is_verified": True,
            "robot_ids_assigned": ["MAV-01", "MAiRA-01"],
        },
        {
            "user_id": str(uuid.uuid4()),
            "username": "operator2",
            "email": "operator2@warehouse.local",
            "full_name": "Jane Operator",
            "role": "operator",
            "facility_id": "warehouse_a",
            "is_active": True,
            "is_verified": True,
            "robot_ids_assigned": ["MAV-02"],
        },
    ]

    for user_data in default_users:
        existing = db.query(User).filter(
            User.username == user_data["username"]
        ).first()

        if existing:
            logger.info(f"User {user_data['username']} already exists")
            continue

        user = User(**user_data)
        db.add(user)
        logger.info(f"Created user: {user_data['username']}")

    db.commit()


def seed_basic_constraints(db: Session) -> None:
    """Seed basic safety constraints"""
    logger.info("Seeding basic constraints...")

    basic_constraints = [
        {
            "constraint_id": str(uuid.uuid4()),
            "constraint_type": "safety",
            "name": "Human Proximity Safety",
            "description": "Maintain minimum distance from humans (ISO/TS 15066)",
            "severity": "critical",
            "check_function": "check_human_distance",
            "parameters": {"min_distance_mm": 2000},
            "enforcement_mode": "hard",
            "failure_action": "abort",
            "applies_to": ["all"],
            "applies_at": "precondition",
        },
        {
            "constraint_id": str(uuid.uuid4()),
            "constraint_type": "resource",
            "name": "Minimum Battery Level",
            "description": "Robot must have at least 15% battery",
            "severity": "high",
            "check_function": "check_battery_level",
            "parameters": {"min_battery_percent": 15},
            "enforcement_mode": "hard",
            "failure_action": "abort",
            "applies_to": ["all"],
            "applies_at": "precondition",
        },
        {
            "constraint_id": str(uuid.uuid4()),
            "constraint_type": "mechanical",
            "name": "Payload Weight Limit",
            "description": "Do not exceed robot payload capacity",
            "severity": "critical",
            "check_function": "check_payload_weight",
            "parameters": {},
            "enforcement_mode": "hard",
            "failure_action": "abort",
            "applies_to": ["skill/pick_object"],
            "applies_at": "precondition",
        },
    ]

    for constraint_data in basic_constraints:
        existing = db.query(Constraint).filter(
            Constraint.constraint_id == constraint_data["constraint_id"]
        ).first()

        if existing:
            logger.info(f"Constraint {constraint_data['name']} already exists")
            continue

        constraint = Constraint(**constraint_data)
        db.add(constraint)
        logger.info(f"Created constraint: {constraint_data['name']}")

    db.commit()


def seed_all(db: Session) -> None:
    """Run all seeding operations"""
    logger.info("=" * 60)
    logger.info("Starting database seeding...")
    logger.info("=" * 60)

    try:
        seed_permissions(db)
        seed_roles(db)
        seed_robot_types(db)
        seed_robots(db)
        seed_skills(db)
        seed_robot_capabilities(db)
        seed_default_users(db)
        seed_basic_constraints(db)

        logger.info("=" * 60)
        logger.info("✅ Database seeding completed successfully!")
        logger.info("=" * 60)
    except Exception as e:
        logger.error(f"❌ Error during seeding: {e}", exc_info=True)
        db.rollback()
        raise


if __name__ == "__main__":
    from neuraflow.db.base import SessionLocal

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    db = SessionLocal()
    try:
        seed_all(db)
    finally:
        db.close()
