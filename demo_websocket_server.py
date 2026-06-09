#!/usr/bin/env python3
"""
WebSocket Server for NEURA Multi-Agent Robot Orchestration Demo
Real-time communication bridge between agents and React dashboard
"""

import asyncio
import json
import uuid
from datetime import datetime
from typing import Dict, List, Any
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
import sys
import os

# Add the project root to Python path
sys.path.append('/Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator')

# Import your existing agents and models
try:
    from neuraflow.agents import (
        create_initial_state,
        OrchestratorAgent,
        AgentFactory
    )
    from neuraflow.db.repositories import (
        RobotRepository, SkillRepository, TaskRepository,
        ConstraintRepository
    )
    from neuraflow.llm.unified_client import UnifiedLLMClient, unified_llm_client
    print("✅ Successfully imported neuraflow modules")
    
    # Initialize unified LLM client with automatic fallback
    llm_client = unified_llm_client
    if llm_client.is_available:
        print("✅ Unified LLM client initialized with fallback capability")
        print(f"📊 Client status: {llm_client.get_status()}")
        REAL_LLM_AVAILABLE = True
    else:
        print("⚠️ No LLM clients available")
        REAL_LLM_AVAILABLE = False
        
except ImportError as e:
    print(f"⚠️ Could not import neuraflow modules: {e}")
    print("Demo will run with mock data only")
    REAL_LLM_AVAILABLE = False

app = FastAPI(title="NEURA Robot Orchestration Demo API")

# Enable CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # React dev server
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# WebSocket connections manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.demo_state = {
            "robots": self._create_mock_robots(),
            "agents": self._create_mock_agents(),
            "task": None,
            "execution_steps": [],
            "llm_reasoning": [],
            "metrics": {
                "tasks_completed": 3,
                "success_rate": 85,
                "active_robots": 4,
                "avg_completion_time": 12
            }
        }
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        # Send initial state
        await self.send_personal_message(json.dumps({
            "type": "initial_state",
            "data": self.demo_state
        }), websocket)
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
    
    async def send_personal_message(self, message: str, websocket: WebSocket):
        try:
            await websocket.send_text(message)
        except:
            await self.disconnect(websocket)
    
    async def broadcast(self, message: str):
        for connection in self.active_connections:
            await self.send_personal_message(message, connection)
    
    def _create_mock_robots(self):
        return [
            {
                "id": "MAV-01",
                "name": "Navigator",
                "type": "mobile",
                "position": {"x": 2, "y": 3},
                "status": "idle",
                "battery": 85,
                "capabilities": ["navigate", "transport"],
                "current_task": None
            },
            {
                "id": "MAiRA-01", 
                "name": "Manipulator",
                "type": "cobot",
                "position": {"x": 5, "y": 2},
                "status": "idle",
                "battery": 92,
                "capabilities": ["pick", "place", "assemble"],
                "current_task": None
            },
            {
                "id": "TITAN-01",
                "name": "Heavy Lifter",
                "type": "mobile_manipulator",
                "position": {"x": 1, "y": 4},
                "status": "idle", 
                "battery": 78,
                "capabilities": ["heavy_lift", "navigate", "pick"],
                "current_task": None
            },
            {
                "id": "SENTINEL-01",
                "name": "Inspector",
                "type": "humanoid",
                "position": {"x": 6, "y": 1},
                "status": "patrol",
                "battery": 88,
                "capabilities": ["inspect", "monitor", "alert"],
                "current_task": "quality_check"
            }
        ]
    
    def _create_mock_agents(self):
        return [
            {
                "name": "Orchestrator",
                "status": "idle",
                "progress": 0,
                "reasoning": "Waiting for task input...",
                "confidence": 0.0,
                "processing_time": 0
            },
            {
                "name": "Perception", 
                "status": "idle",
                "progress": 0,
                "reasoning": "Ready to analyze environment",
                "confidence": 0.0,
                "processing_time": 0
            },
            {
                "name": "Planning",
                "status": "idle", 
                "progress": 0,
                "reasoning": "Constraint solver initialized",
                "confidence": 0.0,
                "processing_time": 0
            },
            {
                "name": "Skill Discovery",
                "status": "idle",
                "progress": 0,
                "reasoning": "Skill database ready",
                "confidence": 0.0,
                "processing_time": 0
            },
            {
                "name": "Safety",
                "status": "idle",
                "progress": 0,
                "reasoning": "Safety constraints loaded",
                "confidence": 0.0,
                "processing_time": 0
            },
            {
                "name": "Execution",
                "status": "idle",
                "progress": 0,
                "reasoning": "MCP gateway connected",
                "confidence": 0.0,
                "processing_time": 0
            },
            {
                "name": "Feedback",
                "status": "idle",
                "progress": 0,
                "reasoning": "Learning system ready",
                "confidence": 0.0,
                "processing_time": 0
            }
        ]

manager = ConnectionManager()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            message = json.parse(data)
            await handle_message(message)
    except WebSocketDisconnect:
        manager.disconnect(websocket)

@app.websocket("/ws/tasks/{task_id}")
async def websocket_task_endpoint(websocket: WebSocket, task_id: str):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message["type"] == "start_demo":
                await handle_demo_start(message["data"])
            elif message["type"] == "task_input":
                await handle_task_input(message["data"])
    except WebSocketDisconnect:
        manager.disconnect(websocket)

async def get_real_agent_reasoning(agent_name: str, task_instruction: str, context: str = "") -> Dict[str, Any]:
    """Get real LLM reasoning for agent"""
    if not REAL_LLM_AVAILABLE:
        # Fallback to simulation
        fallback_reasoning = {
            "Orchestrator": f"Parsing task: '{task_instruction}' - Identifying key components and robot requirements",
            "Perception": f"Analyzing factory environment - Detected shelves, stations, and robot positions for: {task_instruction}",
            "Planning": f"Computing optimal path for: {task_instruction} - Considering robot capabilities and constraints",
            "Skill Discovery": f"Matching required skills for: {task_instruction} - Found navigation, manipulation, and transport skills",
            "Safety": f"Validating safety protocols for: {task_instruction} - All constraints satisfied, safe to proceed",
            "Execution": f"Dispatching commands for: {task_instruction} - Coordinating robot fleet execution",
            "Feedback": f"Learning from execution: {task_instruction} - Updating performance models and success patterns"
        }
        return {
            "reasoning": fallback_reasoning.get(agent_name, f"Processing {task_instruction}..."),
            "confidence": min(0.95, 0.6 + (hash(agent_name) % 4) * 0.08)
        }
    
    # Real LLM prompts for each agent
    agent_prompts = {
        "Orchestrator": f"""You are the Orchestrator Agent in a multi-robot factory system. 
Task: {task_instruction}
Context: Factory has shelves (A1-A4), pack stations (1-3), QC stations, assembly areas, and conveyor belts.
Available robots: Navigator (MAV-01), Manipulator (MAiRA-01), Heavy Lifter (TITAN-01), Inspector (SENTINEL-01).

Analyze this task and provide your reasoning in 1-2 sentences about how to orchestrate the robots.""",

        "Perception": f"""You are the Perception Agent analyzing the factory environment.
Task: {task_instruction}
Your role: Analyze the environment, detect objects, and understand spatial relationships.

Provide your analysis reasoning in 1-2 sentences about what you perceive for this task.""",

        "Planning": f"""You are the Planning Agent creating optimal execution paths.
Task: {task_instruction}
Your role: Create efficient plans considering robot capabilities, obstacles, and constraints.

Provide your planning reasoning in 1-2 sentences about the optimal approach.""",

        "Skill Discovery": f"""You are the Skill Discovery Agent finding the best robot capabilities.
Task: {task_instruction}
Available skills: navigate, transport, pick, place, assemble, inspect, heavy_lift, monitor.

Provide reasoning in 1-2 sentences about which skills are needed and which robots to use.""",

        "Safety": f"""You are the Safety Agent ensuring secure operations.
Task: {task_instruction}
Your role: Validate safety constraints, collision avoidance, and operational limits.

Provide safety reasoning in 1-2 sentences about validation and risk assessment.""",

        "Execution": f"""You are the Execution Agent coordinating robot actions.
Task: {task_instruction}
Your role: Send commands to robots and coordinate their movements.

Provide execution reasoning in 1-2 sentences about robot coordination and dispatch.""",

        "Feedback": f"""You are the Feedback Agent learning from operations.
Task: {task_instruction}
Your role: Analyze performance, store traces, and improve future operations.

Provide learning reasoning in 1-2 sentences about performance analysis and improvements."""
    }
    
    try:
        prompt = agent_prompts.get(agent_name, f"Analyze this robotics task: {task_instruction}")
        
        response = await llm_client.generate_async(
            system_prompt="You are a specialized AI agent in a multi-robot factory system.",
            user_message=prompt,
            temperature=0.7
        )
        
        return {
            "reasoning": response["response"].strip() if response.get("response") else "Processing completed",
            "confidence": min(0.95, 0.65 + (len(response.get("response", "")) / 200) * 0.25)  # Confidence based on response quality
        }
    except Exception as e:
        print(f"⚠️ LLM call failed for {agent_name}: {e}")
        # Fallback to enhanced simulation
        return {
            "reasoning": f"[LLM Processing] {agent_name} analyzing: {task_instruction}",
            "confidence": 0.8
        }

async def handle_task_input(task_data: Dict):
    """Handle new task input with real LLM agent processing"""
    task_instruction = task_data.get("instruction", "")
    
    # Create task
    task_id = f"task-{int(datetime.now().timestamp() * 1000)}"
    manager.demo_state["task"] = {
        "id": task_id,
        "instruction": task_instruction,
        "status": "processing",
        "created_at": datetime.now().isoformat(),
        "progress": 0
    }
    
    await manager.broadcast(json.dumps({
        "type": "task_created",
        "data": manager.demo_state["task"]
    }))
    
    # Real LLM agent processing workflow
    agents = manager.demo_state["agents"]
    agent_sequence = [
        "Orchestrator", "Perception", "Planning", 
        "Skill Discovery", "Safety", "Execution", "Feedback"
    ]
    
    for i, agent_name in enumerate(agent_sequence):
        # Update agent status to processing
        agent = next(a for a in agents if a["name"] == agent_name)
        agent["status"] = "processing"
        agent["reasoning"] = f"🧠 Calling LLM for {agent_name} analysis..."
        
        # Broadcast processing start
        await manager.broadcast(json.dumps({
            "type": "agent_update",
            "data": {"agent": agent_name, "state": agent}
        }))
        
        # Get real LLM reasoning
        llm_result = await get_real_agent_reasoning(agent_name, task_instruction)
        
        # Update with real reasoning
        agent["reasoning"] = llm_result["reasoning"]
        agent["confidence"] = llm_result["confidence"]
        agent["status"] = "processing"
        
        # Broadcast real LLM result
        await manager.broadcast(json.dumps({
            "type": "agent_update",
            "data": {"agent": agent_name, "state": agent}
        }))
        
        # Simulate processing completion time
        await asyncio.sleep(2.0)
        
        # Complete agent processing
        agent["status"] = "completed"
        agent["progress"] = 100
        
        await manager.broadcast(json.dumps({
            "type": "agent_complete", 
            "data": {"agent": agent_name, "state": agent}
        }))
        
        # Update task progress
        manager.demo_state["task"]["progress"] = int((i + 1) / len(agent_sequence) * 100)
        
        await manager.broadcast(json.dumps({
            "type": "task_progress",
            "data": manager.demo_state["task"]
        }))
        
        await asyncio.sleep(0.5)
    
    # Simulate robot movements
    await simulate_robot_execution(task_instruction)
    
    # Complete task
    manager.demo_state["task"]["status"] = "completed"
    manager.demo_state["metrics"]["tasks_completed"] += 1
    
    await manager.broadcast(json.dumps({
        "type": "task_completed",
        "data": manager.demo_state["task"]
    }))

async def simulate_robot_execution(instruction: str):
    """Simulate robot movements based on task"""
    robots = manager.demo_state["robots"]
    
    if "move" in instruction.lower() or "transport" in instruction.lower():
        # Use mobile robot
        robot = next(r for r in robots if r["id"] == "MAV-01")
        robot["status"] = "moving"
        robot["current_task"] = "navigation"
        
        await manager.broadcast(json.dumps({
            "type": "robot_update",
            "data": {"robot_id": robot["id"], "state": robot}
        }))
        
        # Animate movement (A3 to Packing Station 2)
        waypoints = [
            {"x": 2, "y": 3},  # Start
            {"x": 2, "y": 5},  # To shelf A3
            {"x": 4, "y": 5},  # At shelf A3
            {"x": 4, "y": 2},  # Moving to packing
            {"x": 6, "y": 2}   # Packing station 2
        ]
        
        for waypoint in waypoints:
            robot["position"] = waypoint
            await manager.broadcast(json.dumps({
                "type": "robot_position",
                "data": {"robot_id": robot["id"], "position": waypoint}
            }))
            await asyncio.sleep(1.0)
        
        robot["status"] = "idle"
        robot["current_task"] = None
        
    if "pick" in instruction.lower():
        # Use cobot
        robot = next(r for r in robots if r["id"] == "MAiRA-01")
        robot["status"] = "picking"
        robot["current_task"] = "manipulation"
        
        await manager.broadcast(json.dumps({
            "type": "robot_update", 
            "data": {"robot_id": robot["id"], "state": robot}
        }))
        
        await asyncio.sleep(2.0)
        
        robot["status"] = "idle"
        robot["current_task"] = None

@app.post("/api/v1/tasks")
async def create_task(task_data: dict):
    """REST API endpoint to create a new task"""
    task_instruction = task_data.get("instruction", "")
    
    # Create task ID
    task_id = f"task-{int(datetime.now().timestamp() * 1000)}"
    
    # Process the task (trigger the same workflow as WebSocket)
    await handle_task_input({"instruction": task_instruction})
    
    return {
        "task_id": task_id,
        "instruction": task_instruction,
        "status": "submitted",
        "created_at": datetime.now().isoformat()
    }

@app.get("/")
async def get_dashboard():
    """Serve a simple dashboard for testing"""
    return HTMLResponse("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>NEURA Robot Orchestration Demo</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 20px; }
            .container { max-width: 800px; margin: 0 auto; }
            .status { padding: 10px; margin: 10px 0; border-radius: 5px; }
            .idle { background-color: #e3f2fd; }
            .processing { background-color: #fff3e0; }
            .completed { background-color: #e8f5e8; }
            input, button { padding: 10px; margin: 5px; }
            #messages { height: 400px; overflow-y: scroll; border: 1px solid #ccc; padding: 10px; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🤖 NEURA Multi-Agent Robot Orchestration</h1>
            <div>
                <input type="text" id="taskInput" placeholder="Enter task instruction..." style="width: 60%;">
                <button onclick="sendTask()">Execute Task</button>
            </div>
            <div id="messages"></div>
        </div>
        
        <script>
            const ws = new WebSocket('ws://localhost:8000/ws');
            const messages = document.getElementById('messages');
            
            ws.onmessage = function(event) {
                const data = JSON.parse(event.data);
                const messageDiv = document.createElement('div');
                messageDiv.className = 'status ' + (data.data?.status || 'idle');
                messageDiv.innerHTML = `<strong>${data.type}:</strong> ${JSON.stringify(data.data, null, 2)}`;
                messages.appendChild(messageDiv);
                messages.scrollTop = messages.scrollHeight;
            };
            
            function sendTask() {
                const instruction = document.getElementById('taskInput').value;
                if (instruction) {
                    ws.send(JSON.stringify({
                        type: 'task_input',
                        data: { instruction: instruction }
                    }));
                    document.getElementById('taskInput').value = '';
                }
            }
            
            document.getElementById('taskInput').addEventListener('keypress', function(e) {
                if (e.key === 'Enter') {
                    sendTask();
                }
            });
        </script>
    </body>
    </html>
    """)

async def handle_demo_start(demo_data: Dict):
    """Handle demo start event"""
    await manager.broadcast(json.dumps({
        "type": "demo_started",
        "data": {"message": "Multi-agent orchestration demo initialized"}
    }))

if __name__ == "__main__":
    print("🚀 Starting NEURA Robot Orchestration Demo Server")
    print("📊 Dashboard: http://localhost:8000")
    print("🔌 WebSocket: ws://localhost:8000/ws")
    
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info"
    )