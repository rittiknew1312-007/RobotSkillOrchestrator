#!/bin/bash
# Start all local MCP gateway servers for smoke testing

set -e

echo "Starting local MCP gateway servers..."

# Set environment variables
export ROBOT_SIMULATOR_MODE="${ROBOT_SIMULATOR_MODE:-IDEAL}"
export AWS_REGION="us-east-1"
export S3_TRACES_BUCKET="robot-orchestrator-traces"
export DYNAMODB_STATE_TABLE="robot-states"

# Get project root directory
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# Function to start a server in background
start_server() {
    local name=$1
    local port=$2

    echo "Starting $name on port $port..."
    "$PYTHON_BIN" -m neuraflow.agentcore.local_gateway_server --port "$port" > "logs/${name}.log" 2>&1 &
    echo $! > "logs/${name}.pid"
    echo "  → PID: $(cat logs/${name}.pid)"
}

# Create logs directory
mkdir -p logs
PYTHON_BIN="${PYTHON_BIN:-venv/bin/python}"

# Start all MCP servers
start_server "navigate-skill" 8001
start_server "pick-skill" 8002
start_server "place-skill" 8003
start_server "inspect-skill" 8004
start_server "load-machine-skill" 8005
start_server "unload-machine-skill" 8006
start_server "aws-tools" 8007

echo ""
echo "All local MCP gateway servers started successfully!"
echo ""
echo "Server status:"
echo "  - navigate:      http://localhost:8001"
echo "  - pick:          http://localhost:8002"
echo "  - place:         http://localhost:8003"
echo "  - inspect:       http://localhost:8004"
echo "  - load_machine:  http://localhost:8005"
echo "  - unload_machine: http://localhost:8006"
echo "  - aws_tools:     http://localhost:8007"
echo ""
echo "Logs are in: $PROJECT_ROOT/logs/"
echo ""
echo "To stop all servers, run: ./scripts/stop_mcp_servers.sh"
