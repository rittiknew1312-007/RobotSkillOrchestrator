#!/bin/bash

# NEURA Multi-Agent Robot Orchestration Demo Launcher
# For NEURA Robotics Interview - Live Demo

echo "🚀 Starting NEURA Multi-Agent Robot Orchestration Demo"
echo "======================================================="

# Set environment
export NODE_ENV=development
export DEMO_MODE=true

# Check if Python virtual environment is activated
if [[ "$VIRTUAL_ENV" != "" ]]; then
    echo "✅ Python virtual environment detected: $VIRTUAL_ENV"
else
    echo "⚠️  Activating Python virtual environment..."
    source venv/bin/activate
fi

# Install Python dependencies for FastAPI backend
echo "📦 Installing Python dependencies..."
pip install uvicorn fastapi python-multipart websockets sqlalchemy psycopg2-binary alembic > /dev/null 2>&1

# Start the Production FastAPI backend server
echo "🔧 Starting NEURA Production FastAPI Backend on port 8000..."
python -m neuraflow.orchestrator.main &
BACKEND_PID=$!
echo "✅ Production FastAPI server started (PID: $BACKEND_PID)"

# Wait a moment for backend to initialize
sleep 2

# Start the React frontend
echo "🎨 Starting React Dashboard on port 5173..."
cd neura-dashboard
npm run dev &
FRONTEND_PID=$!
echo "✅ Frontend server started (PID: $FRONTEND_PID)"

echo ""
echo "🎉 NEURA Demo is now running!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📊 Dashboard URL:    http://localhost:5173"
echo "🔌 WebSocket API:    http://localhost:8000"
echo "📝 Simple Test:      http://localhost:8000"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "🎯 Demo Features:"
echo "   • Interactive Factory Floor with Robot Fleet"
echo "   • Real-time Agent Pipeline Visualization"
echo "   • Natural Language Task Input"
echo "   • Live LLM Reasoning Chain Display"
echo "   • Production Metrics Dashboard"
echo ""
echo "📝 Sample Commands to Test:"
echo '   "Move item from shelf A3 to packing station 2"'
echo '   "Pick up the red object and place it on conveyor belt"'
echo '   "Navigate to quality control station"'
echo ""
echo "Press Ctrl+C to stop both servers..."

# Wait for user interrupt
trap 'echo ""; echo "🛑 Stopping servers..."; kill $BACKEND_PID $FRONTEND_PID; exit 0' INT

# Keep script running
wait