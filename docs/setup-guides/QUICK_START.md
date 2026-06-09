# NeuraFlow Quick Start Guide

## 5-Minute Setup for Development

### Prerequisites
- Python 3.11+
- Docker & Docker Compose
- Git
- Free accounts (all free tier):
  - Groq API: https://console.groq.com
  - Neon PostgreSQL: https://neon.tech
  - AWS: https://aws.amazon.com/free
  - Gemini API: https://ai.google.dev

---

## Step 1: Clone & Setup Local Environment

```bash
# Clone repository (or init new)
git clone <repo-url> neuraflow
cd neuraflow

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install poetry
poetry install

# Copy environment template
cp .env.example .env

# Edit .env with your API keys
nano .env
```

### Required .env Variables

```bash
# Groq LLM (Free Tier)
GROQ_API_KEY=your_groq_api_key

# Gemini Vision (Free Tier)
GEMINI_API_KEY=your_gemini_api_key

# PostgreSQL (Neon Free Tier)
DATABASE_URL=postgresql://user:password@neon.tech/neuraflow

# Neo4j (Local Docker)
NEO4J_URI=bolt://localhost:7687
NEO4J_AUTH=neo4j:password

# AWS (Free Tier)
AWS_ACCESS_KEY_ID=your_aws_key
AWS_SECRET_ACCESS_KEY=your_aws_secret
AWS_REGION=us-east-1

# Embeddings (Jina AI Free Tier)
JINA_API_KEY=your_jina_api_key

# Observability
LANGFUSE_PUBLIC_KEY=your_langfuse_key
LANGFUSE_SECRET_KEY=your_langfuse_secret
SENTRY_DSN=your_sentry_dsn

# Development
DEBUG=True
LOG_LEVEL=DEBUG
```

---

## Step 2: Start Database Services

```bash
# Start PostgreSQL + Neo4j locally (requires Docker)
docker-compose up -d postgres neo4j

# Verify services are running
docker-compose ps

# Expected output:
# postgres   running  Port 5432
# neo4j      running  Port 7474, 7687
```

---

## Step 3: Initialize Databases

```bash
# Run PostgreSQL migrations (creates tables + pgvector extension)
alembic upgrade head

# Load Neo4j knowledge graph schema
python -m neuraflow.knowledge_graph.loader

# Test PostgreSQL connection
psql $DATABASE_URL -c "SELECT version();"

# Test Neo4j connection (opens web UI)
open http://localhost:7474  # Username: neo4j, Password: password
```

---

## Step 4: Cache AWS Agent Registry Skills

```bash
# Fetch and cache available AWS AgentCore skills
python -m neuraflow.agentcore.skill_cache --refresh --verbose

# Verify skills cached
psql $DATABASE_URL -c "SELECT COUNT(*) FROM skill_cache;"
```

---

## Step 5: Run Backend API

```bash
# Start FastAPI server (development mode with auto-reload)
uvicorn neuraflow.orchestrator.main:app --reload --port 8000

# Expected output:
# Uvicorn running on http://127.0.0.1:8000
# Press CTRL+C to quit

# Test API is working
curl http://localhost:8000/health
# Expected: {"status": "healthy"}
```

---

## Step 6: Run Frontend (Separate Terminal)

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Start development server
npm run dev

# Expected output:
# ▲ Next.js 15.0.0
# ✓ Ready in 3.2s
# Open http://localhost:3000
```

---

## Step 7: Test End-to-End Flow

### Option A: Via cURL

```bash
# Send a task request
curl -X POST http://localhost:8000/orchestrate \
  -H "Content-Type: application/json" \
  -d '{
    "user_instruction": "Pick red actuator housings from shelf B3",
    "context": {
      "warehouse_layout": "standard_warehouse",
      "robot_fleet": ["MAV-01", "MAiRA-02"],
      "blocked_aisles": ["A2"]
    }
  }' \
  --stream

# Expected: Streaming JSON responses
# {"status": "planning", "message": "Understanding your request..."}
# {"status": "discovering_skills", ...}
# {"status": "executing", "current_step": "navigate", ...}
# {"status": "completed", "summary": "..."}
```

### Option B: Via Frontend UI

1. Open http://localhost:3000
2. Click "New Task"
3. Enter: "Pick red actuator housings from shelf B3"
4. Click "Submit"
5. Watch real-time progress stream

### Option C: Via Python Script

```python
# test_flow.py
import requests
import json

task = {
    "user_instruction": "Pick red actuator housings from shelf B3",
    "context": {
        "warehouse_layout": "standard_warehouse",
        "robot_fleet": ["MAV-01", "MAiRA-02"],
        "blocked_aisles": ["A2"]
    }
}

response = requests.post(
    "http://localhost:8000/orchestrate",
    json=task,
    stream=True
)

for line in response.iter_lines():
    if line:
        data = json.loads(line)
        print(f"[{data.get('status')}] {data.get('message')}")
```

Run: `python test_flow.py`

---

## Step 8: Monitor & Debug

### Langfuse (LLM Tracing)
```bash
# View all LLM calls and agent decisions
open https://cloud.langfuse.com

# Log in with your Langfuse credentials
# See every token generated, every function call
```

### Neo4j Browser (Knowledge Graph)
```bash
# View skill registry and relationships
open http://localhost:7474

# Username: neo4j
# Password: password

# Example queries:
MATCH (s:Skill) RETURN s LIMIT 10;
MATCH (r:Robot)-[:SUPPORTS]->(s:Skill) RETURN r, s;
MATCH (s:Skill)-[:REQUIRES]->(constraint:Constraint) RETURN s, constraint;
```

### PostgreSQL (Execution Traces)
```bash
# Connect to database
psql $DATABASE_URL

# View recent tasks
SELECT task_id, user_instruction, status, created_at
FROM execution_traces
ORDER BY created_at DESC LIMIT 10;

# View task details
SELECT * FROM execution_traces WHERE task_id = 'task-123';

# View skill usage
SELECT skill_id, COUNT(*) as usage_count, AVG(success) as success_rate
FROM execution_logs
GROUP BY skill_id;
```

### Sentry (Error Tracking)
```bash
# View errors in production
open https://sentry.io

# Filter by service: "neuraflow"
# See stack traces, breadcrumbs, user context
```

---

## Step 9: Run Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific agent tests
pytest tests/agents/test_planner.py -v

# Run with coverage
pytest --cov=neuraflow tests/

# Run integration tests (requires docker-compose up)
pytest tests/integration/ -v

# Run single test
pytest tests/agents/test_executor.py::test_execute_skill_success -v
```

---

## Step 10: Deploy to Production (Zero-Cost)

### Deploy Backend to Railway/Render

**Railway:**
```bash
# Install Railway CLI
npm install -g @railway/cli

# Login
railway login

# Initialize project
railway init

# Set environment variables in Railway dashboard

# Deploy
railway up

# View logs
railway logs -f
```

**Render:**
```bash
# Push to GitHub
git add .
git commit -m "Initial commit"
git push origin main

# Connect GitHub repo to Render dashboard
# Set environment variables
# Render auto-deploys on push
```

### Deploy Frontend to Vercel

```bash
# Install Vercel CLI
npm install -g vercel

# Deploy
vercel

# Or auto-deploy from GitHub (recommended)
# Connect repo to vercel.com dashboard
# Auto-deploys on push to main
```

### Create Databases in Production

**PostgreSQL (Neon)**:
1. Create account: https://neon.tech
2. Create project
3. Copy connection string to `DATABASE_URL` env var

**Neo4j (Aura Free Tier)**:
1. Create account: https://neo4j.com/cloud/aura/
2. Create instance (3-month free trial)
3. Copy connection string to `NEO4J_URI` env var

### Verify Production Deployment

```bash
# Test backend
curl https://your-backend.railway.app/health

# Test frontend
open https://your-app.vercel.app

# Check logs in Railway/Render/Vercel dashboards

# Check monitoring in Langfuse & Sentry
open https://cloud.langfuse.com
open https://sentry.io
```

---

## Troubleshooting

### Issue: PostgreSQL Connection Error

```bash
# Verify DATABASE_URL is correct
echo $DATABASE_URL

# Test connection
psql $DATABASE_URL -c "SELECT 1;"

# If using Neon, ensure IP is allowed
# (Neon allows all IPs by default)
```

### Issue: Neo4j Connection Error

```bash
# Verify Neo4j is running
docker-compose ps neo4j

# Check logs
docker-compose logs neo4j

# If not running, start it
docker-compose up -d neo4j
```

### Issue: Groq API Rate Limited

```bash
# Check your usage
open https://console.groq.com/keys

# If exceeded free tier, wait for reset (usually daily)
# Or upgrade to paid tier
```

### Issue: Skills Not Discovered from AWS

```bash
# Verify AWS credentials
aws sts get-caller-identity

# Refresh skill cache
python -m neuraflow.agentcore.skill_cache --refresh --verbose

# Check cached skills
psql $DATABASE_URL -c "SELECT * FROM skill_cache LIMIT 5;"
```

### Issue: Frontend Won't Connect to Backend

```bash
# Verify backend is running
curl http://localhost:8000/health

# Check frontend .env.local
cat frontend/.env.local

# Should have: NEXT_PUBLIC_API_URL=http://localhost:8000

# Restart frontend
# (Kill npm server with Ctrl+C, run npm run dev again)
```

---

## Common Commands Reference

```bash
# Start everything
docker-compose up -d
uvicorn neuraflow.orchestrator.main:app --reload --port 8000 &
cd frontend && npm run dev

# Stop everything
docker-compose down
pkill -f uvicorn

# View logs
docker-compose logs -f
docker-compose logs -f postgres
docker-compose logs -f neo4j

# Reset databases (careful!)
docker-compose down -v
docker-compose up -d postgres neo4j
alembic upgrade head
python -m neuraflow.knowledge_graph.loader

# Run tests
pytest tests/ -v --tb=short

# Deploy
railway up  # or git push origin main (Render/Vercel auto-deploy)

# Monitor
open https://cloud.langfuse.com
open https://sentry.io
open http://localhost:7474  # Neo4j
```

---

## Next: Read Full Docs

- **CLAUDE.md**: Complete architecture guide
- **PRODUCTION_STACK_SUMMARY.md**: Stack details & cost analysis
- **IMPLEMENTATION_ROADMAP.md**: 4-week development plan

Happy building! 🚀
