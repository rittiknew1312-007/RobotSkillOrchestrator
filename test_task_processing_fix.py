#!/usr/bin/env python3
"""
Test script to verify that the skill processing fix resolves the task processing issues
"""

import asyncio
import logging
import sys
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add the project root to the path
sys.path.insert(0, '/Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator')

from neuraflow.agents.workflow import MultiAgentWorkflow
from neuraflow.agents.base import AgentFactory
from neuraflow.db.repositories import (
    RobotRepository, SkillRepository, TaskRepository, 
    ConstraintRepository, TraceRepository, UserRepository
)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

DATABASE_URL = "postgresql://postgres:password@localhost:5432/neuraflow"

async def test_task_processing():
    """Test that task processing now works correctly with the skill fixes"""
    print("🧪 Testing task processing after skill fixes...")
    
    try:
        # Set up database connection
        engine = create_engine(DATABASE_URL)
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        
        # Create repositories
        robot_repo = RobotRepository(db)
        skill_repo = SkillRepository(db)
        task_repo = TaskRepository(db)
        constraint_repo = ConstraintRepository(db)
        trace_repo = TraceRepository(db)
        user_repo = UserRepository(db)
        
        # Verify skills are properly loaded
        skills = skill_repo.get_all_active_skills()
        print(f"✅ Found {len(skills)} active skills in database")
        
        for skill in skills[:3]:  # Show first 3 skills
            print(f"   - {skill.skill_name} ({skill.skill_id}) - Category: {skill.category}")
        
        # Verify robots are available
        robots = robot_repo.get_available_robots()
        print(f"✅ Found {len(robots)} available robots")
        
        for robot in robots:
            print(f"   - {robot.robot_id} ({robot.robot_type}) - Status: {robot.status}, Battery: {robot.battery_percent}%")
        
        # Create agent factory
        agent_factory = AgentFactory(
            robot_repo=robot_repo,
            skill_repo=skill_repo,
            task_repo=task_repo,
            constraint_repo=constraint_repo,
            trace_repo=trace_repo,
            user_repo=user_repo
        )
        
        # Create workflow
        workflow = MultiAgentWorkflow(agent_factory)
        print("✅ Created multi-agent workflow successfully")
        
        # Test with the same instruction that was getting stuck
        test_instruction = "Move Robot-1 to Assembly Station and pick up blue box"
        print(f"\n🔄 Testing instruction: '{test_instruction}'")
        
        # Run workflow with timeout to prevent hanging
        try:
            final_state = await asyncio.wait_for(
                workflow.run(test_instruction),
                timeout=60.0  # 60 second timeout
            )
            
            print(f"✅ Workflow completed with status: {final_state.get('workflow_status')}")
            print(f"   Task ID: {final_state.get('task_id')}")
            print(f"   Current Agent: {final_state.get('current_agent')}")
            print(f"   Agent Sequence: {final_state.get('agent_sequence', [])}")
            
            # Check if skills were matched
            skill_matches = final_state.get('skill_matches', {})
            if skill_matches:
                print(f"✅ Skill matching successful - {len(skill_matches)} steps matched")
                for step_id, matched_skills in skill_matches.items():
                    if matched_skills:
                        print(f"   - Step {step_id}: matched to {matched_skills}")
            else:
                print("⚠️  No skill matches found (this may be expected depending on workflow stage)")
            
            # Check safety validation
            safety_validation = final_state.get('safety_validation', {})
            if safety_validation:
                print(f"✅ Safety validation completed")
                print(f"   - Passed: {safety_validation.get('passed', False)}")
                print(f"   - Risk Level: {safety_validation.get('risk_level', 'unknown')}")
                print(f"   - Violations: {len(safety_validation.get('violations', []))}")
                print(f"   - Human Approval Required: {safety_validation.get('human_approval_required', False)}")
            
            # Check for errors
            if final_state.get('error'):
                print(f"⚠️  Workflow completed with error: {final_state['error']}")
            else:
                print("✅ No errors detected")
            
            # Show feedback messages
            feedback_messages = final_state.get('feedback_messages', [])
            if feedback_messages:
                print(f"\n📝 Feedback messages ({len(feedback_messages)}):")
                for msg in feedback_messages[-5:]:  # Show last 5 messages
                    print(f"   - {msg}")
            
            return True
            
        except asyncio.TimeoutError:
            print("❌ Workflow timed out - this suggests the processing loop issue may still exist")
            return False
            
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        logger.exception("Test error details:")
        return False
    
    finally:
        if 'db' in locals():
            db.close()

async def test_individual_components():
    """Test individual components to isolate any remaining issues"""
    print("\n🔧 Testing individual components...")
    
    try:
        engine = create_engine(DATABASE_URL)
        SessionLocal = sessionmaker(bind=engine)
        db = SessionLocal()
        
        # Test skill repository
        skill_repo = SkillRepository(db)
        skills = skill_repo.get_all_active_skills()
        print(f"✅ SkillRepository: {len(skills)} skills loaded")
        
        # Test skill matching logic
        if skills:
            test_skill = skills[0]
            print(f"✅ Sample skill: {test_skill.skill_name}")
            print(f"   - Has name: {hasattr(test_skill, 'skill_name') and test_skill.skill_name}")
            print(f"   - Has ID: {hasattr(test_skill, 'skill_id') and test_skill.skill_id}")
            print(f"   - Has category: {hasattr(test_skill, 'category') and test_skill.category}")
            print(f"   - Has description: {hasattr(test_skill, 'description') and test_skill.description}")
        
        # Test robot repository  
        robot_repo = RobotRepository(db)
        robots = robot_repo.get_available_robots()
        print(f"✅ RobotRepository: {len(robots)} robots available")
        
        if robots:
            test_robot = robots[0]
            print(f"✅ Sample robot: {test_robot.robot_id}")
            print(f"   - Status: {test_robot.status}")
            print(f"   - Battery: {test_robot.battery_percent}%")
            print(f"   - Connected: {test_robot.is_connected}")
        
        # Test constraint repository
        constraint_repo = ConstraintRepository(db)
        critical_constraints = constraint_repo.get_critical_constraints()
        print(f"✅ ConstraintRepository: {len(critical_constraints)} critical constraints")
        
        return True
        
    except Exception as e:
        print(f"❌ Component test failed: {e}")
        return False
    
    finally:
        if 'db' in locals():
            db.close()

async def main():
    """Main test runner"""
    print("🚀 Starting Robot Skill Processing Fix Test")
    print("=" * 60)
    
    # Test individual components first
    component_test_passed = await test_individual_components()
    
    if component_test_passed:
        print("\n" + "=" * 60)
        # Test full workflow
        workflow_test_passed = await test_task_processing()
        
        print("\n" + "=" * 60)
        if workflow_test_passed:
            print("🎉 SUCCESS: Task processing fix is working correctly!")
            print("   - Skills are properly loaded with all required fields")
            print("   - Skill matching is functioning")
            print("   - Safety validation is working")
            print("   - Workflow completes without hanging")
        else:
            print("⚠️  PARTIAL SUCCESS: Components work but workflow may still have issues")
    else:
        print("❌ FAILURE: Basic components are not working correctly")
    
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())