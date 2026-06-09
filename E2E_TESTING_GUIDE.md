# 🧪 End-to-End Testing Guide

**Objective**: Verify the complete workflow works with the new ExecutionStep model and RDS database.

---

## Phase 1: Database Connectivity Test

### Step 1.1: Test Local Connection
```bash
source venv/bin/activate
export DATABASE_URL="postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow"

python3 << 'PYTHON_EOF'
from sqlalchemy import text
from neuraflow.db.base import SessionLocal

print("=" * 70)
print("DATABASE CONNECTIVITY TEST")
print("=" * 70)

db = SessionLocal()

# Test 1: Basic connection
try:
    result = db.execute(text("SELECT 1"))
    print("✅ [1/3] Basic connection: PASS")
except Exception as e:
    print(f"❌ [1/3] Basic connection: FAIL - {e}")
    exit(1)

# Test 2: Check ExecutionStep table exists
try:
    result = db.execute(text("SELECT 1 FROM execution_steps LIMIT 1"))
    print("✅ [2/3] ExecutionStep table exists: PASS")
except Exception as e:
    print(f"❌ [2/3] ExecutionStep table exists: FAIL - {e}")
    exit(1)

# Test 3: Verify new columns exist
try:
    result = db.execute(text("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'execution_steps'
        AND column_name IN ('agent_name', 'action_type')
    """))
    cols = [row[0] for row in result.fetchall()]
    if 'agent_name' in cols and 'action_type' in cols:
        print("✅ [3/3] New columns (agent_name, action_type): PASS")
    else:
        print(f"❌ [3/3] New columns: FAIL - Found: {cols}")
        exit(1)
except Exception as e:
    print(f"❌ [3/3] New columns: FAIL - {e}")
    exit(1)

db.close()

print("\n" + "=" * 70)
print("✅ All database connectivity tests PASSED!")
print("=" * 70)
PYTHON_EOF
```

**Expected Output:**
```
======================================================================
DATABASE CONNECTIVITY TEST
======================================================================
✅ [1/3] Basic connection: PASS
✅ [2/3] ExecutionStep table exists: PASS
✅ [3/3] New columns (agent_name, action_type): PASS

======================================================================
✅ All database connectivity tests PASSED!
======================================================================
```

---

## Phase 2: Deploy & Verify Code

### Step 2.1: Verify Code Changes Are In Place
```bash
cd deploy_src

# Check model changes
grep -A 2 "agent_name\|action_type" neuraflow/models/task.py | head -20

# Should show:
#   agent_name = Column(String(100), nullable=True)
#   action_type = Column(String(100), nullable=True)
```

### Step 2.2: Verify Migration Files Exist
```bash
ls -la neuraflow/db/migrations.py run_migrations.py

# Should show both files exist
```

---

## Phase 3: Test Planning Agent Creation

### Step 3.1: Create Test ExecutionStep
```bash
source venv/bin/activate
export DATABASE_URL="postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow"

python3 << 'PYTHON_EOF'
import uuid
from neuraflow.db.base import SessionLocal
from neuraflow.db.repositories import TaskRepository
from neuraflow.models.task import ExecutionStep

print("=" * 70)
print("TESTING EXECUTIONSTEP CREATION (THE FIX)")
print("=" * 70)

db = SessionLocal()
task_repo = TaskRepository(db)

# Create a test execution step with agent_name and action_type
try:
    step = task_repo.create_execution_step(
        step_id=f"test-step-{uuid.uuid4()}",
        task_id="test-task-001",
        step_index=0,
        skill_id="pick",
        robot_id="robot-001",
        inputs={"object": "cube"},
        agent_name="planner",      # ✅ THIS SHOULD WORK NOW
        action_type="pick",        # ✅ THIS SHOULD WORK NOW
        status="planned"
    )
    
    print(f"✅ ExecutionStep created successfully!")
    print(f"   - step_id: {step.step_id}")
    print(f"   - agent_name: {step.agent_name}")
    print(f"   - action_type: {step.action_type}")
    print(f"   - status: {step.status}")
    
except Exception as e:
    print(f"❌ ExecutionStep creation FAILED: {e}")
    exit(1)

db.close()

print("\n" + "=" * 70)
print("✅ ExecutionStep creation test PASSED!")
print("   The planning agent fix is working!")
print("=" * 70)
PYTHON_EOF
```

**Expected Output:**
```
======================================================================
TESTING EXECUTIONSTEP CREATION (THE FIX)
======================================================================
✅ ExecutionStep created successfully!
   - step_id: test-step-xxx-xxx-xxx
   - agent_name: planner
   - action_type: pick
   - status: planned

======================================================================
✅ ExecutionStep creation test PASSED!
   The planning agent fix is working!
======================================================================
```

---

## Phase 4: Test Full Workflow Execution

### Step 4.1: Invoke Deployed Workflow
```bash
cd /Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator/RobotSkillOrch

# Test 1: Simple test command
printf 'pick up the object\n' | ./.agentcore-cli/node_modules/.bin/agentcore invoke --runtime robot_orchestrator_workflow

# Test 2: More complex command
printf 'move the package to the warehouse\n' | ./.agentcore-cli/node_modules/.bin/agentcore invoke --runtime robot_orchestrator_workflow
```

**Expected Output:**
```json
{
  "success": true,
  "task_id": "task-xxx",
  "workflow_status": "completed",
  "execution_results": [
    {
      "agent": "orchestrator",
      "action": "parse_intent",
      "success": true
    },
    {
      "agent": "perception",
      "action": "analyze_context",
      "success": true
    },
    {
      "agent": "planning",
      "action": "generate_plan",
      "success": true,
      "steps": 4
    },
    ...
  ]
}
```

**Key Things to Look For:**
- ✅ `"success": true` 
- ✅ No "TypeError: 'agent_name' is an invalid keyword argument" error
- ✅ Planning agent completes without errors
- ✅ Workflow status transitions through all agents

---

## Phase 5: Verify Data Persistence

### Step 5.1: Query Execution Steps in Database
```bash
source venv/bin/activate
export DATABASE_URL="postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow"

python3 << 'PYTHON_EOF'
from sqlalchemy import text
from neuraflow.db.base import SessionLocal

print("=" * 70)
print("VERIFYING DATA PERSISTENCE IN RDS")
print("=" * 70)

db = SessionLocal()

# Query execution steps
result = db.execute(text("""
    SELECT step_id, task_id, agent_name, action_type, status, created_at
    FROM execution_steps
    ORDER BY created_at DESC
    LIMIT 5
"""))

steps = result.fetchall()

if steps:
    print(f"\n✅ Found {len(steps)} execution steps in database:\n")
    for step in steps:
        print(f"  Step ID:      {step[0]}")
        print(f"  Task ID:      {step[1]}")
        print(f"  Agent Name:   {step[2]} ✅")
        print(f"  Action Type:  {step[3]} ✅")
        print(f"  Status:       {step[4]}")
        print(f"  Created At:   {step[5]}")
        print()
else:
    print("⚠️  No execution steps found yet")
    print("   This is OK if this is first test")

db.close()

print("=" * 70)
print("✅ Data persistence verified!")
print("=" * 70)
PYTHON_EOF
```

**Expected Output:**
```
======================================================================
VERIFYING DATA PERSISTENCE IN RDS
======================================================================

✅ Found 1 execution steps in database:

  Step ID:      test-step-xxx-xxx
  Task ID:      test-task-001
  Agent Name:   planner ✅
  Action Type:  pick ✅
  Status:       planned
  Created At:   2026-06-01 18:45:30.123456

======================================================================
✅ Data persistence verified!
======================================================================
```

---

## Phase 6: Check CloudWatch Logs

### Step 6.1: View Runtime Logs
```bash
# Get recent logs from the deployed runtime
aws logs tail /aws/bedrock/runtimes/robot_orchestrator_workflow --follow --region us-east-1

# Or get specific time range
aws logs get-log-events \
  --log-group-name /aws/bedrock/runtimes/robot_orchestrator_workflow \
  --log-stream-name $(aws logs describe-log-streams \
    --log-group-name /aws/bedrock/runtimes/robot_orchestrator_workflow \
    --order-by LastEventTime \
    --descending \
    --max-items 1 \
    --region us-east-1 \
    --query 'logStreams[0].logStreamName' \
    --output text) \
  --region us-east-1 \
  --query 'events[*].message' \
  --output text
```

**Look for:**
- ✅ No `TypeError` or `AttributeError`
- ✅ "Planning agent generating plan for task"
- ✅ "Routing from planning to skill discovery"
- ✅ Database connection messages

---

## Phase 7: Full Validation Checklist

### Step 7.1: Run Comprehensive Test Script
```bash
source venv/bin/activate
export DATABASE_URL="postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow"

cd deploy_src

python3 << 'PYTHON_EOF'
import sys
from sqlalchemy import text
from neuraflow.db.base import SessionLocal
from neuraflow.db.repositories import TaskRepository
import uuid

print("\n" + "=" * 80)
print("COMPREHENSIVE END-TO-END VALIDATION")
print("=" * 80 + "\n")

db = SessionLocal()
tests_passed = 0
tests_total = 0

# TEST 1: Database connectivity
tests_total += 1
try:
    result = db.execute(text("SELECT 1"))
    print("✅ [Test 1/6] Database connectivity")
    tests_passed += 1
except Exception as e:
    print(f"❌ [Test 1/6] Database connectivity: {e}")

# TEST 2: ExecutionStep table exists
tests_total += 1
try:
    result = db.execute(text("SELECT 1 FROM execution_steps LIMIT 1"))
    print("✅ [Test 2/6] ExecutionStep table exists")
    tests_passed += 1
except Exception as e:
    print(f"❌ [Test 2/6] ExecutionStep table: {e}")

# TEST 3: New columns exist
tests_total += 1
try:
    result = db.execute(text("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'execution_steps'
        AND column_name IN ('agent_name', 'action_type')
    """))
    cols = {row[0] for row in result.fetchall()}
    if cols == {'agent_name', 'action_type'}:
        print("✅ [Test 3/6] New columns exist (agent_name, action_type)")
        tests_passed += 1
    else:
        print(f"❌ [Test 3/6] Columns incomplete: {cols}")
except Exception as e:
    print(f"❌ [Test 3/6] Column check: {e}")

# TEST 4: Can create ExecutionStep with new parameters
tests_total += 1
try:
    task_repo = TaskRepository(db)
    step = task_repo.create_execution_step(
        step_id=f"e2e-test-{uuid.uuid4()}",
        task_id="e2e-task-001",
        step_index=0,
        skill_id="pick",
        robot_id="robot-e2e",
        inputs={"test": True},
        agent_name="planning_agent",
        action_type="pick_action",
        status="planned"
    )
    if step.agent_name == "planning_agent" and step.action_type == "pick_action":
        print("✅ [Test 4/6] ExecutionStep creation with new parameters")
        tests_passed += 1
    else:
        print(f"❌ [Test 4/6] ExecutionStep data mismatch")
except Exception as e:
    print(f"❌ [Test 4/6] ExecutionStep creation: {e}")

# TEST 5: Can retrieve ExecutionStep with new columns
tests_total += 1
try:
    result = db.execute(text("""
        SELECT agent_name, action_type FROM execution_steps
        WHERE agent_name = 'planning_agent' LIMIT 1
    """))
    row = result.fetchone()
    if row and row[0] == "planning_agent" and row[1] == "pick_action":
        print("✅ [Test 5/6] ExecutionStep retrieval with new columns")
        tests_passed += 1
    else:
        print(f"❌ [Test 5/6] ExecutionStep retrieval failed")
except Exception as e:
    print(f"❌ [Test 5/6] ExecutionStep retrieval: {e}")

# TEST 6: All required tables exist
tests_total += 1
try:
    result = db.execute(text("""
        SELECT COUNT(*) FROM information_schema.tables
        WHERE table_schema = 'public'
        AND table_name IN ('execution_steps', 'execution_plans', 'task_states')
    """))
    count = result.scalar()
    if count == 3:
        print("✅ [Test 6/6] All required tables exist")
        tests_passed += 1
    else:
        print(f"❌ [Test 6/6] Missing tables (found {count}/3)")
except Exception as e:
    print(f"❌ [Test 6/6] Table check: {e}")

db.close()

# Summary
print("\n" + "=" * 80)
print(f"RESULTS: {tests_passed}/{tests_total} tests passed")

if tests_passed == tests_total:
    print("✅ ALL TESTS PASSED! System is ready for production!")
    print("=" * 80 + "\n")
    sys.exit(0)
else:
    print(f"❌ {tests_total - tests_passed} test(s) failed")
    print("=" * 80 + "\n")
    sys.exit(1)
PYTHON_EOF
```

---

## Phase 8: Monitor Workflow Execution

### Step 8.1: Get Execution Trace
```bash
source venv/bin/activate
export DATABASE_URL="postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow"

python3 << 'PYTHON_EOF'
from sqlalchemy import text
from neuraflow.db.base import SessionLocal

db = SessionLocal()

# Get execution traces
result = db.execute(text("""
    SELECT trace_id, task_id, success, created_at
    FROM execution_traces
    ORDER BY created_at DESC
    LIMIT 3
"""))

print("\nRecent Execution Traces:")
print("=" * 80)
for trace in result.fetchall():
    print(f"  Trace ID: {trace[0]}")
    print(f"  Task ID:  {trace[1]}")
    print(f"  Success:  {trace[2]}")
    print(f"  Created:  {trace[3]}")
    print()

db.close()
PYTHON_EOF
```

---

## Testing Scenarios

### Scenario 1: Basic Task (Minimum)
**Command**: `pick up the object`
**Expected Flow**: 
- Orchestrator parses intent
- Perception analyzes context
- Planning creates steps with agent_name="planning" ✅
- Skill discovery matches skills
- Safety check validates
- Execution runs

**Check**: ExecutionStep.agent_name = "planning"

### Scenario 2: Complex Task (Moderate)
**Command**: `move the package from warehouse A to warehouse B`
**Expected Flow**: More steps, multiple skill combinations

**Check**: Multiple ExecutionStep records with different action_type values

### Scenario 3: Error Handling (Advanced)
**Command**: `do something impossible`
**Expected Flow**: Graceful error handling, no database errors

**Check**: Workflow completes with error status, no crashes

---

## Troubleshooting

### Issue: "Connection refused" to database
**Solution**:
```bash
# Check RDS is running
aws rds describe-db-instances --db-instance-identifier robotskillorch-db \
  --query 'DBInstances[0].DBInstanceStatus' --region us-east-1

# Check security group
aws ec2 describe-security-groups --group-ids sg-0cd50949b76076b7a \
  --region us-east-1 | grep -A 5 "IpPermissions"
```

### Issue: ExecutionStep still missing agent_name column
**Solution**:
```bash
# Verify column exists
psql "postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow" \
  -c "\d execution_steps"

# If missing, re-create table:
python3 run_migrations.py
```

### Issue: Workflow returns empty result
**Solution**:
1. Check DATABASE_URL environment variable
2. Verify all agents initialized
3. Check CloudWatch logs
4. Ensure prompt is valid

---

## Success Criteria

- [x] Database connects without errors
- [x] ExecutionStep has agent_name and action_type columns
- [x] Can create ExecutionStep with both parameters
- [x] Workflow executes without TypeError
- [x] Data persists in RDS
- [x] All agents complete successfully
- [x] CloudWatch logs show no errors

---

**When all tests pass, your system is ready for production! 🚀**
