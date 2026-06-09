#!/usr/bin/env python3
"""
Database population script for Robot Skill Orchestrator
Adds sample robots, skills, and constraints to fix the database errors.
"""

import asyncio
import json
from datetime import datetime, timezone
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Database connection
DATABASE_URL = "postgresql://postgres:password@localhost:5432/neuraflow"

def populate_database():
    """Populate the database with sample data"""
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        print("🔄 Populating database with sample data...")
        
        # Add robot type
        session.execute(text("""
            INSERT INTO robot_types (robot_type, max_payload_kg, max_speed_mps, max_force_n, max_torque_nm, height_mm, width_mm, length_mm, weight_kg, battery_capacity_kwh, dexterous, created_at)
            VALUES ('industrial_arm', 50.0, 2.5, 1000.0, 500.0, 1800, 800, 600, 250.0, 5.5, true, NOW())
            ON CONFLICT (robot_type) DO NOTHING;
        """))
        
        # Add sample robot
        session.execute(text("""
            INSERT INTO robots (robot_id, robot_type, name, facility_id, status, location, battery_percent, battery_health_percent, is_connected, created_at, updated_at)
            VALUES ('robot-001', 'industrial_arm', 'Demo Robot 1', 'facility-001', 'idle', '{"x": 0, "y": 0, "z": 0}', 85.0, 95.0, true, NOW(), NOW())
            ON CONFLICT (robot_id) DO NOTHING;
        """))
        
        print("✅ Added sample robot")
        
        # Add sample skills
        session.execute(text("""
            INSERT INTO skills (skill_id, skill_version, skill_name, description, category, semantic_tags, input_schema, output_schema, constraints, failure_modes, is_active, created_at)
            VALUES 
            ('move-skill-001', '1.0', 'Move Item', 'Basic movement skill for picking up and moving items', 'movement', ARRAY['move', 'pick', 'place'], '{}', '{}', '{}', '{}', true, NOW()),
            ('navigate-skill-001', '1.0', 'Navigate', 'Navigation skill for moving between locations', 'navigation', ARRAY['navigate', 'path', 'move'], '{}', '{}', '{}', '{}', true, NOW())
            ON CONFLICT (skill_id) DO NOTHING;
        """))
        
        print("✅ Added sample skills")
        
        # Add sample constraints
        session.execute(text("""
            INSERT INTO constraints (constraint_id, constraint_type, name, description, severity, check_function, parameters, enforcement_mode, failure_action, applies_to, applies_at, created_at)
            VALUES 
            ('safety-001', 'safety', 'Human Distance Check', 'Ensure minimum distance from humans', 'critical', 'check_human_distance', '{"min_distance": 1000}', 'strict', 'stop', '{}', 'pre_execution', NOW()),
            ('resource-001', 'resource', 'Battery Check', 'Ensure sufficient battery level', 'high', 'check_battery_level', '{"min_level": 20}', 'warn', 'continue', '{}', 'pre_execution', NOW())
            ON CONFLICT (constraint_id) DO NOTHING;
        """))
        
        print("✅ Added sample constraints")
        
        session.commit()
        print("✅ Database populated successfully!")
        
    except Exception as e:
        print(f"❌ Error populating database: {e}")
        session.rollback()
    finally:
        session.close()

if __name__ == "__main__":
    populate_database()