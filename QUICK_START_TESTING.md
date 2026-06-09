# 🚀 Quick Start Testing (5 Minutes)

Run these commands in order to test the entire system.

---

## 1️⃣ Setup Environment (30 seconds)
```bash
cd /Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator
source venv/bin/activate
export DATABASE_URL="postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow"
```

---

## 2️⃣ Test Database Connection (1 minute)
```bash
cd RobotSkillOrch/deploy_src

python3 << 'PYEOF'
from sqlalchemy import text
from neuraflow.db.base import SessionLocal

db = SessionLocal()
result = db.execute(text("SELECT 1"))
print("✅ Database connected!")

# Check new columns
cols = db.execute(text("""
    SELECT column_name FROM information_schema.columns
    WHERE table_name = 'execution_steps'
    AND column_name IN ('agent_name', 'action_type')
""")).fetchall()

if len(cols) == 2:
    print("✅ New columns exist: agent_name, action_type")
else:
    print("❌ Columns missing!")

db.close()
PYEOF
```

**Expected**: ✅ Both messages

---

## 3️⃣ Test ExecutionStep Creation (1 minute)
```bash
python3 << 'PYEOF'
import uuid
from neuraflow.db.base import SessionLocal
from neuraflow.db.repositories import TaskRepository

db = SessionLocal()
repo = TaskRepository(db)

step = repo.create_execution_step(
    step_id=str(uuid.uuid4()),
    task_id="test-task",
    step_index=0,
    skill_id="pick",
    agent_name="planning",
    action_type="pick",
    status="planned"
)

print(f"✅ ExecutionStep created!")
print(f"   - agent_name: {step.agent_name}")
print(f"   - action_type: {step.action_type}")

db.close()
PYEOF
```

**Expected**: ✅ agent_name and action_type printed without errors

---

## 4️⃣ Test Full Workflow (2 minutes)
```bash
cd /Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator/RobotSkillOrch

printf 'pick up the object\n' | ./.agentcore-cli/node_modules/.bin/agentcore invoke --runtime robot_orchestrator_workflow
```

**Expected Output:**
- ✅ `"success": true`
- ✅ Workflow status: `"completed"`
- ✅ NO errors about `agent_name` or `action_type`
- ✅ All agents executed (orchestrator → perception → planning → ...)

---

## 5️⃣ Verify Data in Database (1 minute)
```bash
source venv/bin/activate
export DATABASE_URL="postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow"
cd RobotSkillOrch/deploy_src

python3 << 'PYEOF'
from sqlalchemy import text
from neuraflow.db.base import SessionLocal

db = SessionLocal()

# Count execution steps
result = db.execute(text("""
    SELECT COUNT(*) FROM execution_steps WHERE agent_name IS NOT NULL
"""))
count = result.scalar()

print(f"✅ Found {count} execution steps with agent_name in database")

# Show latest step
result = db.execute(text("""
    SELECT agent_name, action_type, status FROM execution_steps
    ORDER BY created_at DESC LIMIT 1
"""))
row = result.fetchone()
if row:
    print(f"✅ Latest step:")
    print(f"   - agent_name: {row[0]}")
    print(f"   - action_type: {row[1]}")
    print(f"   - status: {row[2]}")

db.close()
PYEOF
```

**Expected**: ✅ Data persisted in RDS

---

## Summary Checklist

- [ ] Database connection: ✅
- [ ] New columns exist: ✅
- [ ] ExecutionStep creation works: ✅
- [ ] Workflow executes without errors: ✅
- [ ] Data persists in RDS: ✅

**If all checks pass → System is ready! 🚀**

---

## Database Credentials Reference

```
Host: robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com
Port: 5432
Username: postgres
Password: RobotSkillOrch2026!
Database: neuraflow

Connection String:
postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Connection timeout | Check RDS security group allows 5432 |
| Columns not found | Verify deploy_src/models/task.py has columns |
| TypeError on workflow | Code may not have been redeployed |
| No data in database | Verify DATABASE_URL environment variable |

---

**Total Time: ~5 minutes** ⏱️
