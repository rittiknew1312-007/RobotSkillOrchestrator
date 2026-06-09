#!/bin/bash

# RobotSkillOrchestrator Startup Script

echo "🚀 RobotSkillOrchestrator Startup"
echo "================================"
echo ""

# 1. Check Docker
echo "1️⃣  Checking Docker..."
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker Desktop"
    exit 1
fi

# Check if Docker daemon is running
if ! docker ps &> /dev/null; then
    echo "⚠️  Docker daemon not running. Please start Docker Desktop."
    echo "   On macOS: open /Applications/Docker.app"
    exit 1
fi
echo "✅ Docker is running"
echo ""

# 2. Start services
echo "2️⃣  Starting Docker services..."
docker-compose up -d
sleep 10

echo "✅ Docker services started"
echo ""

# 3. Check services
echo "3️⃣  Checking services..."
docker-compose ps
echo ""

# 4. Test database
echo "4️⃣  Testing PostgreSQL..."
if psql postgresql://postgres:password@localhost:5432/neuraflow -c "SELECT 1" &> /dev/null; then
    echo "✅ PostgreSQL connected"
else
    echo "⚠️  PostgreSQL not ready yet, waiting..."
    sleep 5
fi
echo ""

# 5. Test Redis
echo "5️⃣  Testing Redis..."
if redis-cli ping &> /dev/null; then
    echo "✅ Redis connected"
else
    echo "⚠️  Redis not ready yet"
fi
echo ""

# 6. Activate venv
echo "6️⃣  Activating Python environment..."
source venv/bin/activate
echo "✅ venv activated"
echo ""

# 7. Start backend
echo "7️⃣  Starting backend (Ctrl+C to stop)..."
echo "================================"
echo ""
uvicorn neuraflow.orchestrator.main:app --reload --port 8000
