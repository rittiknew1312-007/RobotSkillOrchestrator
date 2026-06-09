#!/usr/bin/env python3
"""
Test script to verify ExecutionStep model fix works locally
"""
import os
import sys
sys.path.append('/Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator/RobotSkillOrch/deploy_src')

os.environ['DATABASE_URL'] = 'postgresql://postgres:RobotSkillOrch2026!@robotskillorch-db.cexgye800bgq.us-east-1.rds.amazonaws.com:5432/neuraflow'

from neuraflow.db.repositories import TaskRepository
from neuraflow.db.base import SessionLocal

def test_execution_step_fix():
    print('🧪 Testing Local ExecutionStep Model Fix')
    print('=' * 50)
    
    session = SessionLocal()
    task_repo = TaskRepository(session)
    
    try:
        print('Creating ExecutionStep with new columns...')
        import uuid
        unique_id = str(uuid.uuid4())[:8]
        step = task_repo.create_execution_step(
            step_id=f'local-test-{unique_id}',
            task_id=f'local-task-{unique_id}',
            step_index=0,
            agent_name='planner',
            action_type='pick',
            status='planned'
        )
        
        print('✅ LOCAL TEST PASSED: ExecutionStep created successfully!')
        print(f'   step_id: {step.step_id}')
        print(f'   agent_name: {step.agent_name}')
        print(f'   action_type: {step.action_type}')
        print(f'   status: {step.status}')
        print(f'   task_id: {step.task_id}')
        print('=' * 50)
        print('✅ The fix is working correctly in the local environment!')
        return True
        
    except Exception as e:
        print(f'❌ LOCAL TEST FAILED: {e}')
        print('=' * 50)
        print('❌ The fix is not working properly')
        return False
        
    finally:
        session.close()

if __name__ == '__main__':
    test_execution_step_fix()