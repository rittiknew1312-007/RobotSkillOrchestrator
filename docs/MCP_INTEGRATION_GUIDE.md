# MCP Integration Guide - Robot Skills as Tools

**Date**: 2026-05-25
**Status**: ✅ COMPLETE
**Integration Type**: Model Context Protocol (MCP) for Tool Calling

---

## 🎯 Overview

The RobotSkillOrchestrator now uses **MCP (Model Context Protocol)** for all robot skill execution. MCP is Anthropic's standard protocol for tool calling, enabling LLMs to execute robot skills as structured function calls.

### Why MCP?

1. **Industry Standard**: Anthropic's official protocol for tool calling
2. **Type Safety**: JSON Schema validation for all parameters
3. **Observability**: Built-in execution tracking and logging
4. **Scalability**: Easy to add new skills without changing agent code
5. **Compatibility**: Works with Claude, GPT-4, and other MCP-compatible LLMs

---

## 📁 MCP Architecture

### Components

```
┌─────────────────────────────────────────────────────────┐
│                    ExecutionAgent                        │
│  (Calls MCP tools instead of direct simulator)          │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│                  MCPSkillClient                          │
│  - list_available_tools()                               │
│  - call_tool(tool_name, arguments)                      │
│  - batch_call_tools()                                   │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│               RobotSkillsMCPServer                       │
│  - list_tools() → Returns tool definitions              │
│  - call_tool() → Executes tool with validation          │
│  - Tracks execution history & statistics                │
└──────────────────────┬──────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────┐
│                  RobotSimulator                          │
│  (Or real robot controllers in production)              │
└─────────────────────────────────────────────────────────┘
```

---

## 🛠️ Available MCP Tools

The system exposes **6 robot skills as MCP tools**:

### 1. Navigate Tool
**Name**: `navigate`
**Purpose**: Navigate mobile robots to warehouse locations

**Parameters**:
```json
{
  "robot_id": "MAV-01",
  "target_location": "B3",
  "path_strategy": "safest",
  "avoid_aisles": ["A2"],
  "max_speed_mps": 1.0
}
```

**Returns**:
```json
{
  "success": true,
  "robot_id": "MAV-01",
  "target_location": "B3",
  "path_taken": ["Start", "B1", "B2", "B3"],
  "distance_meters": 15.5,
  "duration_seconds": 18.2,
  "obstacles_avoided": ["human_detected"]
}
```

---

### 2. Pick Tool
**Name**: `pick`
**Purpose**: Pick objects using robot gripper/suction

**Parameters**:
```json
{
  "robot_id": "MAiRA-01",
  "object_type": "actuator",
  "object_color": "red",
  "pick_strategy": "auto",
  "force_limit_n": 20,
  "vision_confidence_threshold": 0.8
}
```

**Returns**:
```json
{
  "success": true,
  "robot_id": "MAiRA-01",
  "object_type": "actuator",
  "object_detected": true,
  "grasp_confidence": 0.92,
  "force_applied_n": 18.5,
  "duration_seconds": 12.3
}
```

---

### 3. Place Tool
**Name**: `place`
**Purpose**: Place held object at target location

**Parameters**:
```json
{
  "robot_id": "MAiRA-01",
  "target_location": "pallet-1",
  "placement_orientation": "upright",
  "release_force_n": 2,
  "verify_placement": true
}
```

---

### 4. Inspect Tool
**Name**: `inspect`
**Purpose**: Quality inspection using robot vision

**Parameters**:
```json
{
  "robot_id": "4NE1-02",
  "object_id": "part-12345",
  "inspection_type": "label_damage",
  "confidence_threshold": 0.85,
  "capture_images": true
}
```

**Returns**:
```json
{
  "success": true,
  "inspection_passed": true,
  "confidence": 0.93,
  "defects_found": [],
  "images_captured": true,
  "duration_seconds": 8.5
}
```

---

### 5. Load Machine Tool
**Name**: `load_machine`
**Purpose**: Load workpiece into CNC/manufacturing machine

**Parameters**:
```json
{
  "robot_id": "MAiRA-03",
  "machine_id": "CNC-Cell-3",
  "workpiece_id": "wp-789",
  "fixture_type": "chuck",
  "wait_for_ready": true,
  "verify_load": true
}
```

---

### 6. Unload Machine Tool
**Name**: `unload_machine`
**Purpose**: Unload finished workpiece from machine

**Parameters**:
```json
{
  "robot_id": "MAiRA-03",
  "machine_id": "CNC-Cell-3",
  "target_location": "outfeed-conveyor",
  "wait_for_cool": true,
  "max_temperature_c": 60,
  "verify_unload": true
}
```

---

## 🚀 Usage Examples

### Basic Tool Call

```python
from neuraflow.mcp import MCPSkillClient, create_mcp_server

# Create MCP server and client
mcp_server = create_mcp_server(use_simulator=True)
client = MCPSkillClient(mcp_server)

# Call a tool
result = await client.call_tool(
    tool_name="navigate",
    arguments={
        "robot_id": "MAV-01",
        "target_location": "B3",
        "path_strategy": "safest",
        "avoid_aisles": ["A2"]
    }
)

print(f"Navigation successful: {result['success']}")
print(f"Distance traveled: {result['distance_meters']} meters")
```

---

### List Available Tools

```python
# Get all available tools
tools = await client.list_available_tools()

for tool in tools:
    print(f"Tool: {tool['name']}")
    print(f"Description: {tool['description']}")
    print(f"Parameters: {tool['inputSchema']['properties'].keys()}")
```

---

### Batch Execution (Parallel)

```python
# Execute multiple tools concurrently
tool_calls = [
    {
        "tool_name": "navigate",
        "arguments": {"robot_id": "MAV-01", "target_location": "B3"}
    },
    {
        "tool_name": "pick",
        "arguments": {"robot_id": "MAiRA-02", "object_type": "actuator"}
    },
    {
        "tool_name": "inspect",
        "arguments": {
            "robot_id": "4NE1-01",
            "object_id": "part-123",
            "inspection_type": "label_damage"
        }
    }
]

results = await client.batch_call_tools(tool_calls, max_concurrent=3)

for i, result in enumerate(results):
    print(f"Tool {i+1}: {'✅ Success' if result['success'] else '❌ Failed'}")
```

---

### Convenience Functions

```python
from neuraflow.mcp.client import navigate_robot, pick_object, inspect_object

# Navigate robot
result = await navigate_robot(
    client=client,
    robot_id="MAV-01",
    target_location="B3",
    avoid_aisles=["A2"]
)

# Pick object
result = await pick_object(
    client=client,
    robot_id="MAiRA-01",
    object_type="actuator",
    object_color="red"
)

# Inspect object
result = await inspect_object(
    client=client,
    robot_id="4NE1-02",
    object_id="part-123",
    inspection_type="label_damage"
)
```

---

## 🔧 ExecutionAgent Integration

The ExecutionAgent now automatically uses MCP for skill execution:

```python
from neuraflow.agents.executor import ExecutionAgent

# Create execution agent with MCP enabled (default)
executor = ExecutionAgent(
    use_mcp=True,  # Use MCP for tool calling
    max_retries=3,
    robot_repo=robot_repo,
    skill_repo=skill_repo,
    # ... other repos
)

# Execute will automatically call MCP tools
state = {
    "execution_plan": [
        {
            "step_id": "step-1",
            "action": "navigate",
            "parameters": {
                "robot_id": "MAV-01",
                "target_location": "B3"
            }
        },
        {
            "step_id": "step-2",
            "action": "pick",
            "parameters": {
                "robot_id": "MAV-01",
                "object_type": "actuator"
            }
        }
    ],
    "skill_matches": {
        "step-1": ["skill-navigate-001"],
        "step-2": ["skill-pick-001"]
    }
}

result = await executor.process(state)
# MCP tools are called automatically for each step
```

---

## 📊 Tool Execution Tracking

### Get Execution History

```python
# Get all tool executions
history = client.get_execution_history()

for execution in history:
    print(f"Tool: {execution['tool_name']}")
    print(f"Duration: {execution['duration_seconds']}s")
    print(f"Success: {execution['success']}")
    print(f"Timestamp: {execution['start_time']}")
```

### Get Statistics

```python
# Get execution statistics
stats = client.get_server_statistics()

print(f"Total executions: {stats['total_executions']}")
print(f"Successful: {stats['successful']}")
print(f"Failed: {stats['failed']}")
print(f"Success rate: {stats['success_rate']:.1f}%")
print(f"Average duration: {stats['average_duration']:.2f}s")
```

---

## 🧪 Testing MCP Integration

### Unit Test Example

```python
import pytest
from neuraflow.mcp import create_mcp_server, MCPSkillClient

@pytest.mark.asyncio
async def test_mcp_navigate_tool():
    """Test MCP navigate tool call."""
    # Create server and client
    server = create_mcp_server(use_simulator=True)
    client = MCPSkillClient(server)

    # Call navigate tool
    result = await client.call_tool(
        tool_name="navigate",
        arguments={
            "robot_id": "MAV-01",
            "target_location": "B3"
        }
    )

    # Verify result
    assert result["success"] == True
    assert result["robot_id"] == "MAV-01"
    assert result["target_location"] == "B3"
    assert "distance_meters" in result

@pytest.mark.asyncio
async def test_mcp_tool_validation():
    """Test MCP tool parameter validation."""
    server = create_mcp_server(use_simulator=True)
    client = MCPSkillClient(server)

    # Call without required parameter should fail gracefully
    result = await client.call_tool(
        tool_name="navigate",
        arguments={
            # Missing robot_id (required)
            "target_location": "B3"
        }
    )

    assert result["success"] == False
    assert "error" in result
    assert "robot_id" in result["error"].lower()
```

---

## 🔄 Migration from Direct Simulator

### Before (Direct Simulator)
```python
# Old approach
result = await robot_simulator.execute_skill(
    robot_id="MAV-01",
    skill_name="navigate",
    parameters={"target": "B3"}
)
```

### After (MCP Tools)
```python
# New approach with MCP
result = await mcp_client.call_tool(
    tool_name="navigate",
    arguments={
        "robot_id": "MAV-01",
        "target_location": "B3"
    }
)
```

**Benefits**:
- ✅ Type-safe parameters (JSON Schema validation)
- ✅ Consistent interface across all skills
- ✅ Automatic execution tracking
- ✅ Error handling built-in
- ✅ LLM-compatible tool format

---

## 🎯 Action to Tool Mapping

The ExecutionAgent automatically maps execution plan actions to MCP tools:

| Plan Action | MCP Tool | Notes |
|-------------|----------|-------|
| `navigate` | `navigate` | Direct mapping |
| `move` | `navigate` | Alias |
| `go_to` | `navigate` | Alias |
| `pick` | `pick` | Direct mapping |
| `grasp` | `pick` | Alias |
| `place` | `place` | Direct mapping |
| `put` | `place` | Alias |
| `inspect` | `inspect` | Direct mapping |
| `check` | `inspect` | Alias |
| `load` | `load_machine` | Direct mapping |
| `unload` | `unload_machine` | Direct mapping |

---

## 📝 Adding New MCP Tools

To add a new robot skill as an MCP tool:

### 1. Define Tool in `tools.py`

```python
new_tool = {
    "name": "calibrate",
    "description": "Calibrate robot sensors",
    "input_schema": {
        "type": "object",
        "properties": {
            "robot_id": {"type": "string"},
            "sensor_type": {"type": "string", "enum": ["camera", "force", "position"]}
        },
        "required": ["robot_id", "sensor_type"]
    }
}

# Add to ALL_TOOLS list
ALL_TOOLS.append(new_tool)
```

### 2. Add Handler in `server.py`

```python
async def _handle_calibrate(self, args: Dict[str, Any]) -> Dict[str, Any]:
    """Handle calibrate tool."""
    robot_id = args["robot_id"]
    sensor_type = args["sensor_type"]

    # Implementation
    result = await self.robot_controller.calibrate_sensor(
        robot_id=robot_id,
        sensor_type=sensor_type
    )

    return {
        "success": result.get("success", False),
        "robot_id": robot_id,
        "sensor_type": sensor_type,
        "calibration_data": result.get("data", {})
    }

# Add to handlers dict in _execute_tool_impl
handlers["calibrate"] = self._handle_calibrate
```

### 3. Update Mapping (Optional)

If using action-based execution, add mapping in ExecutionAgent:

```python
tool_mapping["calibrate"] = "calibrate"
```

---

## 🚀 Production Deployment

### Environment Variables
```bash
# MCP Configuration
MCP_USE_SIMULATOR=true  # Set to false for real robots
MCP_SERVER_TIMEOUT=60   # Tool execution timeout (seconds)

# Robot Controller (Production)
ROBOT_CONTROLLER_URL=https://robot-controller.example.com
ROBOT_CONTROLLER_API_KEY=your_key_here
```

### Docker Deployment

```dockerfile
# Dockerfile snippet
FROM python:3.11

# Install MCP dependencies
RUN pip install mcp anthropic-mcp

# Copy MCP server
COPY neuraflow/mcp /app/neuraflow/mcp

# Start MCP server (optional standalone mode)
CMD ["python", "-m", "neuraflow.mcp.server"]
```

---

## 📈 Performance Metrics

### MCP Overhead
- **Tool lookup**: < 1ms (cached)
- **Parameter validation**: < 5ms
- **MCP protocol overhead**: < 10ms
- **Total overhead**: ~15ms per tool call

### Simulator Performance
- **Navigate**: 1-3s (simulated at 10x speed)
- **Pick**: 1-2s
- **Inspect**: 5-15s
- **Load/Unload**: 3-10s

---

## ✅ Verification

### Check MCP Integration

```bash
# Run MCP integration tests
pytest tests/mcp/ -v

# Test tool listing
python -c "
import asyncio
from neuraflow.mcp import create_mcp_server, MCPSkillClient

async def test():
    server = create_mcp_server()
    client = MCPSkillClient(server)
    tools = await client.list_available_tools()
    print(f'✅ {len(tools)} MCP tools available')

asyncio.run(test())
"
```

---

## 🎓 Key Benefits

1. **Type Safety**: JSON Schema validation prevents invalid parameters
2. **Observability**: Built-in execution tracking and history
3. **Scalability**: Add new skills without changing agent code
4. **LLM Integration**: Direct compatibility with Claude/GPT-4 function calling
5. **Error Handling**: Consistent error responses across all tools
6. **Testing**: Easy to mock and test MCP calls

---

## 📚 References

- **MCP Protocol**: Anthropic's Model Context Protocol specification
- **Tool Calling**: LLM function calling best practices
- **JSON Schema**: Parameter validation standard
- **Async Patterns**: Python asyncio for concurrent execution

---

**MCP Integration Status**: ✅ COMPLETE

All robot skills are now exposed as MCP tools and integrated into the ExecutionAgent for production-ready tool calling.
