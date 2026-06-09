#!/bin/bash
# Stop all running MCP servers

set -e

echo "Stopping MCP servers..."

# Get project root directory
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# Stop all servers
for pidfile in logs/*.pid; do
    if [ -f "$pidfile" ]; then
        pid=$(cat "$pidfile")
        server_name=$(basename "$pidfile" .pid)

        if ps -p $pid > /dev/null 2>&1; then
            echo "Stopping $server_name (PID: $pid)..."
            kill $pid
        else
            echo "$server_name (PID: $pid) already stopped"
        fi

        rm "$pidfile"
    fi
done

echo ""
echo "All MCP servers stopped."
