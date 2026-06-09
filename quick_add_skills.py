#!/usr/bin/env python3
"""
Quick script to add missing skills using the existing populate script approach
"""

import asyncio
import asyncpg
import os
import json
from datetime import datetime

async def add_missing_skills():
    """Add missing skills directly to PostgreSQL."""
    
    # Database connection
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:password@localhost:5432/neuraflow")
    
    try:
        conn = await asyncpg.connect(DATABASE_URL)
        
        # Check if VerifyPickUp skill exists
        result = await conn.fetchrow("SELECT skill_id FROM skills WHERE skill_name = 'Verify PickUp' AND is_active = true")
        if not result:
            # Add VerifyPickUp skill
            await conn.execute("""
                INSERT INTO skills (skill_id, skill_version, skill_name, description, category, semantic_tags, 
                                  input_schema, output_schema, constraints, failure_modes, performance_profile, 
                                  safety_metadata, capability_mapping, is_active, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
            """, 
                "skill/verify_pickup", "1.0.0", "Verify PickUp", 
                "Verify that an object has been successfully picked up by the robot", 
                "verification",
                ["verify", "pickup", "confirmation", "sensor", "validation"],
                json.dumps({
                    "type": "object",
                    "properties": {
                        "object": {"type": "string", "description": "Object to verify"},
                        "sensor": {"type": "string", "description": "Sensor type to use"}
                    },
                    "required": ["object"]
                }),
                json.dumps({
                    "type": "object",
                    "properties": {
                        "verified": {"type": "boolean"},
                        "confidence": {"type": "number", "minimum": 0, "maximum": 1}
                    }
                }),
                json.dumps({}),
                json.dumps(["sensor_failure", "false_positive", "false_negative"]),
                json.dumps({"avg_duration_ms": 500, "success_rate": 0.95}),
                json.dumps({"risk_level": "low", "safety_checks": ["object_detection"]}),
                json.dumps({"actions": ["VerifyPickUp", "Verify"]}),
                True, datetime.utcnow(), datetime.utcnow()
            )
            print("✅ Added VerifyPickUp skill")
        else:
            print("VerifyPickUp skill already exists")
            
        # Check if MonitorHazards skill exists  
        result = await conn.fetchrow("SELECT skill_id FROM skills WHERE skill_name = 'Monitor Hazards' AND is_active = true")
        if not result:
            # Add MonitorHazards skill
            await conn.execute("""
                INSERT INTO skills (skill_id, skill_version, skill_name, description, category, semantic_tags, 
                                  input_schema, output_schema, constraints, failure_modes, performance_profile, 
                                  safety_metadata, capability_mapping, is_active, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
            """, 
                "skill/monitor_hazards", "1.0.0", "Monitor Hazards", 
                "Monitor the environment for potential hazards and safety issues", 
                "safety",
                ["monitor", "hazards", "safety", "detection", "surveillance"],
                json.dumps({
                    "type": "object",
                    "properties": {
                        "hazards": {"type": "array", "items": {"type": "string"}},
                        "sensor": {"type": "string", "description": "Sensor type to use"}
                    },
                    "required": ["hazards"]
                }),
                json.dumps({
                    "type": "object",
                    "properties": {
                        "detected_hazards": {"type": "array", "items": {"type": "string"}},
                        "safety_status": {"type": "string", "enum": ["safe", "warning", "danger"]}
                    }
                }),
                json.dumps({}),
                json.dumps(["sensor_malfunction", "false_alarm", "missed_detection"]),
                json.dumps({"avg_duration_ms": 1000, "success_rate": 0.98}),
                json.dumps({"risk_level": "critical", "safety_checks": ["hazard_detection", "emergency_stop"]}),
                json.dumps({"actions": ["MonitorHazards", "Monitor"]}),
                True, datetime.utcnow(), datetime.utcnow()
            )
            print("✅ Added MonitorHazards skill")
        else:
            print("MonitorHazards skill already exists")
            
        # Add a generic fallback skill for any unmatched actions
        result = await conn.fetchrow("SELECT skill_id FROM skills WHERE skill_name = 'Generic Action' AND is_active = true")
        if not result:
            await conn.execute("""
                INSERT INTO skills (skill_id, skill_version, skill_name, description, category, semantic_tags, 
                                  input_schema, output_schema, constraints, failure_modes, performance_profile, 
                                  safety_metadata, capability_mapping, is_active, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16)
            """, 
                "skill/generic_action", "1.0.0", "Generic Action", 
                "Handle generic robotic actions and tasks as a fallback skill", 
                "generic",
                ["generic", "action", "fallback", "universal", "report"],
                json.dumps({
                    "type": "object",
                    "properties": {
                        "action": {"type": "string", "description": "Action to perform"},
                        "parameters": {"type": "object", "description": "Action parameters"}
                    },
                    "required": ["action"]
                }),
                json.dumps({
                    "type": "object",
                    "properties": {
                        "completed": {"type": "boolean"},
                        "result": {"type": "string"}
                    }
                }),
                json.dumps({}),
                json.dumps(["execution_error", "invalid_parameters"]),
                json.dumps({"avg_duration_ms": 2000, "success_rate": 0.85}),
                json.dumps({"risk_level": "medium", "safety_checks": ["parameter_validation"]}),
                json.dumps({"actions": ["Report", "Action", "Execute", "Perform", "Generic"]}),
                True, datetime.utcnow(), datetime.utcnow()
            )
            print("✅ Added Generic Action skill")
        else:
            print("Generic Action skill already exists")
            
        await conn.close()
        print("\n🎉 Skills database updated! The demo should now have much better skill matching.")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    asyncio.run(add_missing_skills())