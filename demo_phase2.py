#!/usr/bin/env python3
"""
PHASE 2 Demo - Advanced Multi-Agent Orchestration

Demonstrates the implemented PHASE 2 features:
- Latest LangGraph StateGraph workflow
- Groq LLM with function calling
- Gemini vision analysis
- Advanced state management
- Error handling and recovery
"""

import asyncio
import uuid
from datetime import datetime
from typing import Dict, Any

from neuraflow.agents import (
    create_initial_state,
    OrchestratorAgent,
    AgentFactory
)
from neuraflow.db.repositories import (
    RobotRepository, SkillRepository, TaskRepository,
    ConstraintRepository
)
from neuraflow.llm.groq_client import GroqClient
from neuraflow.llm.gemini_client import GeminiClient


async def demo_phase2():
    """Demonstrate PHASE 2 capabilities."""
    print("🤖 PHASE 2 Demo - Advanced Multi-Agent Orchestration")
    print("=" * 60)
    
    try:
        # Initialize repositories (mock for demo)
        print("📊 Initializing system components...")
        
        # Create mock repositories
        robot_repo = MockRobotRepository()
        skill_repo = MockSkillRepository() 
        task_repo = MockTaskRepository()
        constraint_repo = MockConstraintRepository()
        
        # Initialize LLM clients (will use environment variables)
        try:
            groq_client = GroqClient()
            print("✅ Groq client initialized")
        except Exception as e:
            print(f"⚠️  Groq client initialization failed: {e}")
            groq_client = None
            
        try:
            gemini_client = GeminiClient()
            print("✅ Gemini client initialized")
        except Exception as e:
            print(f"⚠️  Gemini client initialization failed: {e}")
            gemini_client = None
        
        # Create agent factory
        agent_factory = AgentFactory(
            robot_repo=robot_repo,
            skill_repo=skill_repo,
            task_repo=task_repo,
            constraint_repo=constraint_repo,
            groq_client=groq_client,
            gemini_client=gemini_client
        )
        
        # Create orchestrator agent
        orchestrator = OrchestratorAgent(
            robot_repo=robot_repo,
            skill_repo=skill_repo,
            task_repo=task_repo,
            constraint_repo=constraint_repo,
            groq_client=groq_client,
            gemini_client=gemini_client
        )
        
        print("✅ Agent system initialized")
        print()
        
        # Demo scenario
        print("🎯 Demo Scenario: Warehouse Task Orchestration")
        print("-" * 40)
        
        task_id = str(uuid.uuid4())
        user_instruction = "Move boxes from shelf A3 to packing station 2"
        context = {
            "warehouse_layout": {
                "shelves": ["A1", "A2", "A3", "B1", "B2"],
                "packing_stations": [1, 2, 3],
                "current_inventory": {"A3": 15}
            },
            "robot_fleet": {
                "mobile_robots": 2,
                "cobot_arms": 1,
                "total_available": 3
            }
        }
        
        print(f"Task ID: {task_id}")
        print(f"Instruction: {user_instruction}")
        print(f"Context: {context}")
        print()
        
        # Create initial state
        print("🚀 Creating initial orchestration state...")
        initial_state = create_initial_state(
            task_id=task_id,
            user_instruction=user_instruction,
            context=context
        )
        
        print(f"✅ Initial state created with status: {initial_state['workflow_status']}")
        print()
        
        # Process with orchestrator
        print("🧠 Processing with Orchestrator Agent...")
        result_state = await orchestrator.process_with_error_handling(initial_state)
        
        print(f"✅ Processing complete!")
        print(f"Final status: {result_state['workflow_status']}")
        print(f"Next agent: {result_state.get('next_agent', 'None')}")
        
        if result_state.get('parsed_intent'):
            intent = result_state['parsed_intent']
            print(f"Parsed intent: {intent.get('intent', 'unknown')}")
            print(f"Confidence: {intent.get('confidence', 0.0)}")
        
        if result_state.get('feedback_messages'):
            print("Feedback messages:")
            for msg in result_state['feedback_messages']:
                print(f"  - {msg}")
        
        print()
        print("🎉 PHASE 2 Demo Complete!")
        print("=" * 60)
        
        return result_state
        
    except Exception as e:
        print(f"❌ Demo failed: {e}")
        raise


# Mock repositories for demo
class MockRobotRepository:
    def get_available_robots(self):
        return [MockRobot("robot_1", "mobile"), MockRobot("robot_2", "cobot")]
    
    def get_robot_by_id(self, robot_id):
        return MockRobot(robot_id, "mobile")

class MockSkillRepository:
    def get_all_active_skills(self):
        return [MockSkill("move", "Move objects"), MockSkill("pick", "Pick items")]
    
    def get_skill_by_id(self, skill_id):
        return MockSkill("test_skill", "Test skill")

class MockTaskRepository:
    def create_task_state(self, **kwargs):
        return MockTask("task_1")
    
    def create_execution_step(self, **kwargs):
        return MockExecutionStep("step_1")

class MockConstraintRepository:
    def get_constraints_by_type(self, constraint_type):
        return [MockConstraint("safety_1", "No human collision")]

class MockRobot:
    def __init__(self, robot_id, robot_type):
        self.robot_id = robot_id
        self.robot_type = robot_type
        self.capabilities = {"max_payload": 10}
        self.current_location = "home"
        self.status = "idle"
        self.battery_percent = 85
    
    def is_available(self):
        return self.status == "idle"

class MockSkill:
    def __init__(self, name, description):
        self.skill_id = f"skill_{name}"
        self.name = name
        self.description = description
        self.category = "movement"
        self.parameters = {}
        self.constraints = []
        self.success_rate = 0.95

class MockTask:
    def __init__(self, task_id):
        self.task_id = task_id

class MockExecutionStep:
    def __init__(self, step_id):
        self.step_id = step_id

class MockConstraint:
    def __init__(self, constraint_id, description):
        self.constraint_id = constraint_id
        self.description = description


if __name__ == "__main__":
    asyncio.run(demo_phase2())