# RobotSkillOrchestrator - AWS AgentCore Architecture

## System Architecture Overview

```
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                          USER / FRONTEND                                ┃
┃                                                                         ┃
┃  "Have MAV-01 navigate to B3, pick a box, and place it at pallet-1"   ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
                                 │
                                 ▼
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃               AWS BEDROCK AGENTCORE - WORKFLOW RUNTIME                 ┃
┃                                                                         ┃
┃  ┌─────────────────────────────────────────────────────────────────┐  ┃
┃  │                  7-Agent LangGraph Workflow                     │  ┃
┃  │                                                                 │  ┃
┃  │  ┌───────────────┐   ┌───────────────┐   ┌──────────────┐    │  ┃
┃  │  │ 1.Orchestrator│ → │ 2.Perception  │ → │  3.Planner   │    │  ┃
┃  │  │  (Routing)    │   │ (Intent Parse)│   │ (Task Plan)  │    │  ┃
┃  │  └───────────────┘   └───────────────┘   └──────────────┘    │  ┃
┃  │           │                                      │             │  ┃
┃  │           ▼                                      ▼             │  ┃
┃  │  ┌───────────────┐   ┌───────────────┐   ┌──────────────┐    │  ┃
┃  │  │ 4.SkillDiscov │ → │  5.Safety     │ → │  6.Execution │    │  ┃
┃  │  │ (Match Skills)│   │ (Verify Plan) │   │ (Dispatch)   │    │  ┃
┃  │  └───────────────┘   └───────────────┘   └──────┬───────┘    │  ┃
┃  │                                                   │             │  ┃
┃  │                                                   ▼             │  ┃
┃  │                                           ┌──────────────┐     │  ┃
┃  │                                           │  7.Feedback  │     │  ┃
┃  │                                           │ (Store Trace)│     │  ┃
┃  │                                           └──────────────┘     │  ┃
┃  └─────────────────────────────────────────────────────────────────┘  ┃
┃                                                                         ┃
┃  Enhanced with Phase 3 Intelligence Modules:                           ┃
┃  • Constraint-based Planner (OR-Tools CP-SAT)                          ┃
┃  • Formal Safety Verifier (Z3 SMT Solver)                              ┃
┃  • Fleet Learning Pattern Miner (scikit-learn)                         ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
                                 │
                                 │ Calls MCP Tools
                                 ▼
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                    AWS BEDROCK AGENTCORE GATEWAY                       ┃
┃                                                                         ┃
┃  Tool Routing & Load Balancing:                                        ┃
┃  • navigate            → robot-navigate-mcp                            ┃
┃  • pick                → robot-pick-mcp                                ┃
┃  • place               → robot-place-mcp                               ┃
┃  • inspect             → robot-inspect-mcp                             ┃
┃  • load_machine        → robot-load-machine-mcp                        ┃
┃  • unload_machine      → robot-unload-machine-mcp                      ┃
┃  • store_trace         → aws-tools-mcp                                 ┃
┃  • get_robot_state     → aws-tools-mcp                                 ┃
┃  • update_robot_state  → aws-tools-mcp                                 ┃
┃                                                                         ┃
┃  Protocol: MCP (Model Context Protocol)                                ┃
┃  Transport: HTTP/SSE (Server-Sent Events)                              ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
                                 │
                ┌────────────────┼────────────────┐
                │                │                │
                ▼                ▼                ▼
┏━━━━━━━━━━━━━━━━━━━━┓  ┏━━━━━━━━━━━━━━━┓  ┏━━━━━━━━━━━━━━━┓
┃  ROBOT SKILL MCP   ┃  ┃  ROBOT SKILL  ┃  ┃  AWS TOOLS    ┃
┃      SERVERS       ┃  ┃  MCP SERVERS  ┃  ┃  MCP SERVER   ┃
┃                    ┃  ┃               ┃  ┃               ┃
┃ ┌────────────────┐ ┃  ┃ ┌───────────┐ ┃  ┃ ┌───────────┐ ┃
┃ │   navigate     │ ┃  ┃ │  inspect  │ ┃  ┃ │ store_    │ ┃
┃ │   (port 8001)  │ ┃  ┃ │(port 8004)│ ┃  ┃ │ trace     │ ┃
┃ └────────────────┘ ┃  ┃ └───────────┘ ┃  ┃ │           │ ┃
┃                    ┃  ┃               ┃  ┃ │ get_robot_│ ┃
┃ ┌────────────────┐ ┃  ┃ ┌───────────┐ ┃  ┃ │ state     │ ┃
┃ │     pick       │ ┃  ┃ │load_machine│ ┃  ┃ │           │ ┃
┃ │   (port 8002)  │ ┃  ┃ │(port 8005)│ ┃  ┃ │ update_   │ ┃
┃ └────────────────┘ ┃  ┃ └───────────┘ ┃  ┃ │ robot_    │ ┃
┃                    ┃  ┃               ┃  ┃ │ state     │ ┃
┃ ┌────────────────┐ ┃  ┃ ┌───────────┐ ┃  ┃ │           │ ┃
┃ │     place      │ ┃  ┃ │  unload_  │ ┃  ┃ │(port 8007)│ ┃
┃ │   (port 8003)  │ ┃  ┃ │  machine  │ ┃  ┃ └───────────┘ ┃
┃ └────────────────┘ ┃  ┃ │(port 8006)│ ┃  ┃               ┃
┃                    ┃  ┃ └───────────┘ ┃  ┃  Backend:     ┃
┃  FastMCP          ┃  ┃               ┃  ┃  • S3         ┃
┃  @mcp.tool()      ┃  ┃  FastMCP      ┃  ┃  • DynamoDB   ┃
┃  HTTP/SSE         ┃  ┃  @mcp.tool()  ┃  ┃               ┃
┗━━━━━━━━┳━━━━━━━━━━┛  ┗━━━━━━┳━━━━━━━━┛  ┗━━━━━━┳━━━━━━━━┛
         │                     │                  │
         ▼                     ▼                  ▼
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃             ROBOT SIMULATOR / REAL ROBOT FLEET              ┃
┃                                                             ┃
┃  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┃
┃  │  MAV-01  │  │  MAV-02  │  │ MAiRA-01 │  │ 4NE1-01  │  ┃
┃  │  Mobile  │  │  Mobile  │  │   Arm    │  │  Mobile  │  ┃
┃  │  Robot   │  │  Robot   │  │          │  │   Arm    │  ┃
┃  └──────────┘  └──────────┘  └──────────┘  └──────────┘  ┃
┃                                                             ┃
┃  Simulation Modes:                                          ┃
┃  • REALISTIC: Simulated physics, delays                     ┃
┃  • INSTANT: Immediate execution for testing                 ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛

┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃                      AWS STORAGE LAYER                      ┃
┃                                                             ┃
┃  ┌─────────────────────────┐  ┌──────────────────────────┐ ┃
┃  │      Amazon S3          │  │     Amazon DynamoDB      │ ┃
┃  │                         │  │                          │ ┃
┃  │  robot-orchestrator-   │  │  Table: robot-states     │ ┃
┃  │  traces/                │  │                          │ ┃
┃  │                         │  │  Schema:                 │ ┃
┃  │  execution-traces/      │  │  - robot_id (PK)         │ ┃
┃  │    2026/05/29/          │  │  - robot_type            │ ┃
┃  │      exec-001.json      │  │  - battery_percent       │ ┃
┃  │      exec-002.json      │  │  - location              │ ┃
┃  │      ...                │  │  - status                │ ┃
┃  │                         │  │  - last_updated          │ ┃
┃  │  Used for:              │  │                          │ ┃
┃  │  • Fleet learning       │  │  Used for:               │ ┃
┃  │  • Pattern mining       │  │  • Real-time state       │ ┃
┃  │  • Performance analysis │  │  • Fleet coordination    │ ┃
┃  └─────────────────────────┘  └──────────────────────────┘ ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
```

---

## Execution Flow Example

### User Request: "Have MAV-01 navigate to B3, pick a box, and place it at pallet-1"

```
Step 1: User → Workflow Runtime
  Input: user_instruction + task_context
  ↓

Step 2: Orchestrator Agent
  Action: Routes to Perception Agent
  ↓

Step 3: Perception Agent
  Action: Parses intent into structured task
  Output: {
    "intent": "multi_step_manipulation",
    "entities": ["MAV-01", "B3", "box", "pallet-1"],
    "actions": ["navigate", "pick", "place"]
  }
  ↓

Step 4: Planning Agent (with Constraint Solver)
  Action: Creates execution plan using OR-Tools
  Output: {
    "steps": [
      {"action": "navigate", "robot": "MAV-01", "target": "B3"},
      {"action": "pick", "robot": "MAV-01", "object": "box"},
      {"action": "place", "robot": "MAV-01", "target": "pallet-1"}
    ],
    "estimated_time": 45.2s,
    "energy_usage": 3.5kWh
  }
  ↓

Step 5: Skill Discovery Agent
  Action: Matches skills to plan steps
  Output: {
    "step_1": ["navigate"],
    "step_2": ["pick"],
    "step_3": ["place"]
  }
  ↓

Step 6: Safety Agent (with Formal Verifier)
  Action: Verifies plan safety using Z3
  Output: {
    "passed": true,
    "collision_free": true,
    "constraints_satisfied": true
  }
  ↓

Step 7: Execution Agent → AgentCore Gateway
  ┌─────────────────────────────────────────┐
  │ For each step:                          │
  │                                         │
  │ Step 1:                                 │
  │   Gateway.call_tool("navigate", {...})  │
  │   ↓                                     │
  │   robot-navigate-mcp                    │
  │   ↓                                     │
  │   RobotSimulator.navigate()             │
  │   ✅ Success (12.5s)                    │
  │                                         │
  │ Step 2:                                 │
  │   Gateway.call_tool("pick", {...})      │
  │   ↓                                     │
  │   robot-pick-mcp                        │
  │   ↓                                     │
  │   RobotSimulator.pick()                 │
  │   ✅ Success (8.3s)                     │
  │                                         │
  │ Step 3:                                 │
  │   Gateway.call_tool("place", {...})     │
  │   ↓                                     │
  │   robot-place-mcp                       │
  │   ↓                                     │
  │   RobotSimulator.place()                │
  │   ✅ Success (6.1s)                     │
  └─────────────────────────────────────────┘
  ↓

Step 8: Feedback Agent
  Action: Store execution trace
  Gateway.call_tool("store_execution_trace", {
    "execution_id": "exec-001",
    "trace_data": {
      "task": "navigate-pick-place",
      "steps": [...],
      "total_duration": 26.9s,
      "success": true
    }
  })
  ↓
  S3: s3://robot-orchestrator-traces/execution-traces/2026/05/29/exec-001.json
  ✅ Stored for fleet learning
  ↓

Step 9: Return to User
  Response: {
    "success": true,
    "steps_completed": 3,
    "total_duration": 26.9s,
    "robot_id": "MAV-01",
    "trace_id": "exec-001"
  }
```

---

## Data Flow

### During Execution
```
User Input
  ↓
Workflow (7 Agents)
  ↓
Gateway (Tool Routing)
  ↓
MCP Servers (Skills)
  ↓
Robot Simulator/Fleet
  ↓
Results back through chain
```

### State Management
```
Execution Start
  ↓
get_robot_state(MAV-01) → DynamoDB
  {battery: 85%, location: "A1", status: "idle"}
  ↓
Execute Skills
  ↓
update_robot_state(MAV-01) → DynamoDB
  {battery: 82%, location: "pallet-1", status: "idle"}
```

### Learning Loop
```
Execution Complete
  ↓
store_execution_trace() → S3
  ↓
Pattern Miner (runs periodically)
  ↓
Analyze successful executions
  ↓
Extract optimal parameters
  ↓
Update skill defaults
  ↓
Future executions use optimized parameters
```

---

## Component Responsibilities

### Workflow Runtime (Main Application)
- **Hosts:** 7 LangGraph agents
- **Enhanced with:** Constraint solver, formal verifier, pattern miner
- **Responsibilities:** High-level task orchestration, planning, safety

### AgentCore Gateway
- **Routes:** Tool calls to appropriate MCP servers
- **Handles:** Load balancing, retries, monitoring
- **Protocol:** MCP over HTTP/SSE

### MCP Servers (7 total)
- **Robot Skills (6):** navigate, pick, place, inspect, load_machine, unload_machine
- **AWS Tools (1):** S3 traces, DynamoDB state
- **Each server:** Independent microservice with dedicated endpoint

### Storage Layer
- **S3:** Execution traces for fleet learning
- **DynamoDB:** Real-time robot state for coordination

---

## Deployment Topology

```
AWS Region: us-east-1

┌─────────────────────────────────────────────────┐
│          AgentCore Control Plane                │
│  (Managed by AWS)                               │
│  • Runtime orchestration                        │
│  • Gateway management                           │
│  • Auto-scaling                                 │
│  • Health checks                                │
└─────────────────────────────────────────────────┘
                     │
    ┌────────────────┼────────────────┐
    │                │                │
    ▼                ▼                ▼
┌─────────┐    ┌─────────┐     ┌─────────┐
│ Runtime │    │ Runtime │ ... │ Runtime │
│    1    │    │    2    │     │    8    │
│         │    │         │     │         │
│ navigate│    │  pick   │     │workflow │
└─────────┘    └─────────┘     └─────────┘

Each runtime runs in isolated container with:
• Python 3.11+
• FastMCP framework
• Required dependencies
• CloudWatch logging
• X-Ray tracing
```

---

## Security Architecture

```
┌─────────────────────────────────────────────┐
│              IAM Role                       │
│    RobotOrchestratorMCPRole                 │
│                                             │
│  Permissions:                               │
│  • S3: Get/Put robot-orchestrator-traces    │
│  • DynamoDB: Get/Put/Query robot-states     │
│  • CloudWatch: Logs + Metrics               │
└─────────────────────────────────────────────┘
           │ Assumed by
           ▼
┌─────────────────────────────────────────────┐
│        All MCP Servers + Workflow           │
│  • No direct AWS credentials                │
│  • Use IAM role for AWS access              │
│  • Automatic credential rotation            │
└─────────────────────────────────────────────┘

Network Security:
• All endpoints HTTPS only
• AWS Private Link (optional)
• VPC integration (optional)
• API Gateway rate limiting
```

---

## Monitoring & Observability

```
┌─────────────────────────────────────────────┐
│           CloudWatch Logs                   │
│  /aws/bedrock/agentcore/                    │
│    ├─ robot-navigate-mcp/                   │
│    ├─ robot-pick-mcp/                       │
│    ├─ ...                                   │
│    └─ robot-orchestrator-workflow/          │
└─────────────────────────────────────────────┘

┌─────────────────────────────────────────────┐
│         CloudWatch Metrics                  │
│  • Runtime invocations                      │
│  • Gateway tool calls                       │
│  • Error rates                              │
│  • Latency (p50, p99)                       │
│  • Concurrency                              │
└─────────────────────────────────────────────┘

┌─────────────────────────────────────────────┐
│             X-Ray Tracing                   │
│  End-to-end trace visualization:            │
│  User → Workflow → Gateway → MCP → Robot    │
│  • Identify bottlenecks                     │
│  • Debug failures                           │
│  • Optimize performance                     │
└─────────────────────────────────────────────┘
```

---

## Scaling Characteristics

```
Horizontal Scaling (Automatic):
┌─────────────────────────────────────────────┐
│  Light Load:  1 container per MCP server    │
│  Medium Load: 3-5 containers per server     │
│  Heavy Load:  10+ containers per server     │
│                                             │
│  AgentCore auto-scales based on:           │
│  • Request rate                             │
│  • CPU utilization                          │
│  • Memory usage                             │
│  • Custom metrics                           │
└─────────────────────────────────────────────┘

Capacity:
• 1,000+ concurrent tool calls
• Sub-second tool invocation latency
• 10,000+ robot operations/day
• Scales elastically with demand
```

---

## This Architecture Provides

✅ **Modularity:** Each skill is independent microservice
✅ **Scalability:** Auto-scaling with AWS AgentCore
✅ **Reliability:** Built-in retries, health checks
✅ **Observability:** CloudWatch + X-Ray monitoring
✅ **Security:** IAM roles, HTTPS, no credential management
✅ **Intelligence:** Enhanced with OR-Tools, Z3, ML
✅ **Cost-efficient:** Pay only for actual usage
✅ **Production-ready:** Managed by AWS, enterprise-grade

🎉 **A truly production robotics orchestration platform!**
