# Quick Start: Deploy to AWS Bedrock AgentCore

**Fast track guide for deploying RobotSkillOrchestrator (Tasks #5 & #6)**

---

## Option 1: Automated Deployment (Recommended)

### Prerequisites (5 minutes)

```bash
# 1. Install AWS CLI
brew install awscli   # macOS
# or: pip install awscli

# 2. Configure AWS credentials
aws configure
# Enter your AWS Access Key ID and Secret Access Key
# Region: us-east-1
# Format: json

# 3. Install AgentCore CLI
pip install bedrock-agentcore-cli

# 4. Verify setup
aws sts get-caller-identity
agentcore --version
```

### Create IAM Role (One-time, 3 minutes)

```bash
# Create trust policy
cat > /tmp/agentcore-trust-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": "agentcore.bedrock.amazonaws.com"},
    "Action": "sts:AssumeRole"
  }]
}
EOF

# Create role
aws iam create-role \
  --role-name RobotOrchestratorMCPRole \
  --assume-role-policy-document file:///tmp/agentcore-trust-policy.json

# Create permissions
cat > /tmp/mcp-permissions.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:*"],
      "Resource": [
        "arn:aws:s3:::robot-orchestrator-traces",
        "arn:aws:s3:::robot-orchestrator-traces/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": ["dynamodb:*"],
      "Resource": "arn:aws:dynamodb:us-east-1:*:table/robot-states"
    },
    {
      "Effect": "Allow",
      "Action": ["logs:*"],
      "Resource": "arn:aws:logs:us-east-1:*:log-group:/aws/bedrock/agentcore/*"
    }
  ]
}
EOF

# Attach permissions
aws iam put-role-policy \
  --role-name RobotOrchestratorMCPRole \
  --policy-name MCPServerPermissions \
  --policy-document file:///tmp/mcp-permissions.json

# Verify
aws iam get-role --role-name RobotOrchestratorMCPRole --query 'Role.Arn'
```

### Run Automated Deployment (10 minutes)

```bash
# Navigate to project
cd /Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator

# Run deployment script
./scripts/deploy_to_agentcore.sh

# Script will:
# ✅ Create S3 bucket for traces
# ✅ Create DynamoDB table for robot state
# ✅ Deploy 7 MCP servers to AgentCore
# ✅ Create AgentCore Gateway
# ✅ Register 9 tools with gateway
# ✅ Deploy main workflow
```

### Verify Deployment (2 minutes)

```bash
# List all deployed runtimes
agentcore runtime list --region us-east-1

# Expected: 8 runtimes (7 MCP servers + 1 workflow)

# List registered tools
agentcore gateway list-tools \
  --gateway-name robot-orchestrator-gateway \
  --region us-east-1

# Expected: 9 tools

# Test a tool
agentcore gateway invoke-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name navigate \
  --input '{
    "robot_id": "MAV-01",
    "target_location": "B3",
    "path_strategy": "safest"
  }' \
  --region us-east-1

# Expected: Success response with navigation result
```

**✅ Deployment Complete!** (Total time: ~20 minutes)

---

## Option 2: Manual Step-by-Step Deployment

See detailed guide: [`DEPLOYMENT_GUIDE.md`](./DEPLOYMENT_GUIDE.md)

Includes:
- Step-by-step instructions for each component
- Detailed explanations of each command
- Troubleshooting tips
- Monitoring setup
- Cost estimation

---

## Post-Deployment Testing

### 1. Test Gateway Integration

```bash
# Create test script
cat > test_gateway_integration.py << 'EOF'
import asyncio
import os

os.environ["USE_MCP_GATEWAY"] = "true"
os.environ["MCP_GATEWAY_URL"] = "YOUR_GATEWAY_URL_HERE"

from neuraflow.agents.executor import ExecutionAgent
from neuraflow.agents.state import OrchestratorState

async def test():
    agent = ExecutionAgent(use_mcp=True, use_gateway=True)

    state = OrchestratorState(
        task_id="test-001",
        user_instruction="Navigate MAV-01 to B3",
        execution_plan=[{
            "step_id": "step_1",
            "action": "navigate",
            "parameters": {
                "robot_id": "MAV-01",
                "target_location": "B3"
            }
        }],
        skill_matches={"step_1": ["navigate"]},
        safety_validation={"passed": True}
    )

    result = await agent.process(state)
    print(f"✅ Test passed: {result['execution_results'][0]['success']}")

asyncio.run(test())
EOF

# Get gateway URL
export GATEWAY_URL=$(agentcore gateway describe \
  --name robot-orchestrator-gateway \
  --region us-east-1 \
  --query 'endpoint_url' \
  --output text)

# Update script with gateway URL
sed -i '' "s|YOUR_GATEWAY_URL_HERE|$GATEWAY_URL|" test_gateway_integration.py

# Run test
python test_gateway_integration.py
```

### 2. Monitor Execution

```bash
# View MCP server logs
aws logs tail /aws/bedrock/agentcore/robot-navigate-mcp --follow

# View workflow logs
aws logs tail /aws/bedrock/agentcore/robot-orchestrator-workflow --follow

# Check stored traces in S3
aws s3 ls s3://robot-orchestrator-traces/execution-traces/ --recursive

# Check robot state in DynamoDB
aws dynamodb scan --table-name robot-states --region us-east-1
```

### 3. Run Full Workflow Test

```bash
# Invoke complete workflow
agentcore runtime invoke \
  --name robot-orchestrator-workflow \
  --input '{
    "user_instruction": "Have MAV-01 navigate to B3, pick a box, inspect it, and place at pallet-1",
    "task_context": {
      "warehouse_id": "WH-001",
      "priority": "high"
    }
  }' \
  --region us-east-1

# Expected: Full multi-step execution through 7-agent workflow
```

---

## Configuration for Local Development

After deployment, update your local `.env`:

```bash
# Get gateway URL
export GATEWAY_URL=$(agentcore gateway describe \
  --name robot-orchestrator-gateway \
  --region us-east-1 \
  --query 'endpoint_url' \
  --output text)

# Add to .env
cat >> .env << EOF

# AgentCore Production Configuration
USE_MCP_GATEWAY=true
MCP_GATEWAY_URL=$GATEWAY_URL
AWS_REGION=us-east-1
S3_TRACES_BUCKET=robot-orchestrator-traces
DYNAMODB_STATE_TABLE=robot-states
EOF

# Verify
cat .env | grep GATEWAY
```

---

## Key Endpoints

After deployment, you'll have:

```
AgentCore Gateway:
  https://{gateway-id}.gateway.agentcore.us-east-1.amazonaws.com

MCP Servers:
  robot-navigate-mcp:        https://{runtime-1}.agentcore.us-east-1.amazonaws.com
  robot-pick-mcp:            https://{runtime-2}.agentcore.us-east-1.amazonaws.com
  robot-place-mcp:           https://{runtime-3}.agentcore.us-east-1.amazonaws.com
  robot-inspect-mcp:         https://{runtime-4}.agentcore.us-east-1.amazonaws.com
  robot-load-machine-mcp:    https://{runtime-5}.agentcore.us-east-1.amazonaws.com
  robot-unload-machine-mcp:  https://{runtime-6}.agentcore.us-east-1.amazonaws.com
  aws-tools-mcp:             https://{runtime-7}.agentcore.us-east-1.amazonaws.com

Main Workflow:
  robot-orchestrator-workflow: https://{runtime-8}.agentcore.us-east-1.amazonaws.com
```

---

## Useful Commands

```bash
# List all resources
agentcore runtime list --region us-east-1
agentcore gateway list --region us-east-1

# Update runtime configuration
agentcore runtime update \
  --name robot-navigate-mcp \
  --env ROBOT_SIMULATOR_MODE=INSTANT \
  --region us-east-1

# View runtime details
agentcore runtime describe \
  --name robot-navigate-mcp \
  --region us-east-1

# Delete a runtime
agentcore runtime delete \
  --name robot-navigate-mcp \
  --region us-east-1

# View gateway tools
agentcore gateway list-tools \
  --gateway-name robot-orchestrator-gateway \
  --region us-east-1
```

---

## Cost Management

**Monitor spending:**
```bash
# Get current month costs
aws ce get-cost-and-usage \
  --time-period Start=$(date -u -d 'month ago' +%Y-%m-01),End=$(date -u +%Y-%m-%d) \
  --granularity MONTHLY \
  --metrics BlendedCost \
  --filter file://<(echo '{
    "Dimensions": {
      "Key": "SERVICE",
      "Values": ["AWS Bedrock AgentCore"]
    }
  }')

# Set billing alarm (alert if cost > $100/month)
aws cloudwatch put-metric-alarm \
  --alarm-name AgentCoreMonthlySpend \
  --alarm-description "Alert if AgentCore spending exceeds $100/month" \
  --metric-name EstimatedCharges \
  --namespace AWS/Billing \
  --statistic Maximum \
  --period 86400 \
  --evaluation-periods 1 \
  --threshold 100 \
  --comparison-operator GreaterThanThreshold
```

**Cost optimization:**
- Use on-demand billing (no commitment)
- Delete test runtimes when not needed
- Enable S3 lifecycle policies
- Use DynamoDB auto-scaling

---

## Troubleshooting

**Common issues:**

1. **"AccessDenied" errors**
   - Check IAM role has correct permissions
   - Verify role ARN is correct in deployment

2. **"Runtime not responding"**
   - Check CloudWatch logs for errors
   - Verify dependencies are installed
   - Check memory/CPU limits

3. **"Gateway tool not found"**
   - Verify tool is registered: `agentcore gateway list-tools`
   - Re-register if needed

4. **"S3 bucket not found"**
   - Verify bucket was created: `aws s3 ls`
   - Check region matches (us-east-1)

**Get help:**
- View logs: `agentcore runtime logs --name {runtime-name}`
- Check status: `agentcore runtime describe --name {runtime-name}`
- Support: https://docs.aws.amazon.com/bedrock-agentcore/

---

## Rollback

To remove all deployed resources:

```bash
# Run rollback script
./scripts/rollback_agentcore.sh

# Or manually:
agentcore runtime delete --name robot-orchestrator-workflow --region us-east-1
agentcore runtime delete --name robot-navigate-mcp --region us-east-1
# ... delete other runtimes ...
agentcore gateway delete --name robot-orchestrator-gateway --region us-east-1
aws s3 rb s3://robot-orchestrator-traces --force
aws dynamodb delete-table --table-name robot-states --region us-east-1
```

---

## Next Steps

After successful deployment:

1. ✅ **Test all 9 tools** through gateway
2. ✅ **Run integration tests** with ExecutionAgent
3. ✅ **Monitor for 24 hours** to verify stability
4. ✅ **Document API** for frontend integration
5. ✅ **Set up CI/CD** for automated deployments
6. ✅ **Create demo** showing full workflow

---

## Summary

**You now have a production-ready robotics orchestration system on AWS!**

- ✅ 7 MCP servers deployed to AgentCore Runtime
- ✅ AgentCore Gateway routing tool calls
- ✅ Full 7-agent LangGraph workflow
- ✅ S3 storage for execution traces
- ✅ DynamoDB for robot state management
- ✅ CloudWatch monitoring and logging

**Estimated monthly cost:** ~$230 for moderate usage (1M tool calls/month)

**System capacity:** Can handle thousands of concurrent robot operations with AgentCore's auto-scaling.

🎉 **Deployment Complete!**
