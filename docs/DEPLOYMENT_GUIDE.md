# AWS Bedrock AgentCore Deployment Guide

**Tasks #5 & #6: Deploy and Configure AgentCore**

This guide walks you through deploying the RobotSkillOrchestrator to AWS Bedrock AgentCore.

---

## Prerequisites

### 1. AWS Account Setup

**Required AWS Services:**
- ✅ AWS Bedrock AgentCore (us-east-1)
- ✅ S3 (for execution traces)
- ✅ DynamoDB (for robot state)
- ✅ IAM (for permissions)

**AWS CLI Installation:**
```bash
# Install AWS CLI if not already installed
brew install awscli  # macOS
# or: pip install awscli

# Configure credentials
aws configure
# Enter:
#   AWS Access Key ID: [your-key]
#   AWS Secret Access Key: [your-secret]
#   Default region: us-east-1
#   Default output format: json

# Verify
aws sts get-caller-identity
```

### 2. Install AgentCore CLI

```bash
# Install bedrock-agentcore CLI
pip install bedrock-agentcore-cli

# Verify installation
agentcore --version

# Login to AWS
agentcore auth login --region us-east-1
```

### 3. Check Current Setup

```bash
# Verify MCP servers exist locally
ls -la neuraflow/agentcore/*_mcp_server.py

# Should show:
# - navigate_mcp_server.py
# - pick_mcp_server.py
# - place_mcp_server.py
# - inspect_mcp_server.py
# - load_machine_mcp_server.py
# - unload_machine_mcp_server.py
# - aws_tools_mcp_server.py
```

---

## Part 1: Create AWS Resources (30 minutes)

### Step 1.1: Create S3 Bucket for Traces

```bash
# Create bucket
aws s3 mb s3://robot-orchestrator-traces --region us-east-1

# Enable versioning
aws s3api put-bucket-versioning \
  --bucket robot-orchestrator-traces \
  --versioning-configuration Status=Enabled

# Add lifecycle policy (optional - delete old traces after 90 days)
aws s3api put-bucket-lifecycle-configuration \
  --bucket robot-orchestrator-traces \
  --lifecycle-configuration '{
    "Rules": [{
      "Id": "DeleteOldTraces",
      "Status": "Enabled",
      "Expiration": {"Days": 90},
      "Filter": {"Prefix": "execution-traces/"}
    }]
  }'

# Verify
aws s3 ls s3://robot-orchestrator-traces
```

### Step 1.2: Create DynamoDB Table for Robot State

```bash
# Create table
aws dynamodb create-table \
  --table-name robot-states \
  --attribute-definitions AttributeName=robot_id,AttributeType=S \
  --key-schema AttributeName=robot_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --region us-east-1

# Wait for table to become active
aws dynamodb wait table-exists \
  --table-name robot-states \
  --region us-east-1

# Verify
aws dynamodb describe-table \
  --table-name robot-states \
  --region us-east-1 \
  --query 'Table.TableStatus'

# Should output: "ACTIVE"
```

### Step 1.3: Seed Initial Robot State (Optional)

```bash
# Add test robot states
aws dynamodb put-item \
  --table-name robot-states \
  --item '{
    "robot_id": {"S": "MAV-01"},
    "robot_type": {"S": "mobile_robot"},
    "battery_percent": {"N": "85"},
    "location": {"S": "A1"},
    "status": {"S": "idle"},
    "last_updated": {"S": "2026-05-29T00:00:00Z"}
  }'

aws dynamodb put-item \
  --table-name robot-states \
  --item '{
    "robot_id": {"S": "MAiRA-01"},
    "robot_type": {"S": "industrial_robot_arm"},
    "battery_percent": {"N": "92"},
    "location": {"S": "cell-3"},
    "status": {"S": "idle"},
    "last_updated": {"S": "2026-05-29T00:00:00Z"}
  }'

# Verify
aws dynamodb scan --table-name robot-states --region us-east-1
```

### Step 1.4: Create IAM Role for MCP Servers

```bash
# Create trust policy file
cat > /tmp/agentcore-trust-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Service": "agentcore.bedrock.amazonaws.com"
    },
    "Action": "sts:AssumeRole"
  }]
}
EOF

# Create IAM role
aws iam create-role \
  --role-name RobotOrchestratorMCPRole \
  --assume-role-policy-document file:///tmp/agentcore-trust-policy.json

# Create permissions policy
cat > /tmp/mcp-permissions.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:ListBucket"
      ],
      "Resource": [
        "arn:aws:s3:::robot-orchestrator-traces",
        "arn:aws:s3:::robot-orchestrator-traces/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:Query",
        "dynamodb:Scan"
      ],
      "Resource": "arn:aws:dynamodb:us-east-1:*:table/robot-states"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "arn:aws:logs:us-east-1:*:log-group:/aws/bedrock/agentcore/*"
    }
  ]
}
EOF

# Attach policy to role
aws iam put-role-policy \
  --role-name RobotOrchestratorMCPRole \
  --policy-name MCPServerPermissions \
  --policy-document file:///tmp/mcp-permissions.json

# Get role ARN (save this for deployment)
aws iam get-role \
  --role-name RobotOrchestratorMCPRole \
  --query 'Role.Arn' \
  --output text

# Example output: arn:aws:iam::123456789012:role/RobotOrchestratorMCPRole
```

---

## Part 2: Deploy MCP Servers to AgentCore (1 hour)

### Step 2.1: Package Dependencies

```bash
# Create requirements file for MCP servers
cat > neuraflow/agentcore/requirements.txt << 'EOF'
fastmcp>=0.1.0
boto3>=1.28.0
httpx>=0.25.0
EOF

# Zip dependencies (if needed for custom layers)
pip install -r neuraflow/agentcore/requirements.txt -t /tmp/mcp-layer/python
cd /tmp/mcp-layer && zip -r /tmp/mcp-dependencies.zip . && cd -
```

### Step 2.2: Deploy Navigate MCP Server

```bash
# Set environment variables
export ROLE_ARN=$(aws iam get-role --role-name RobotOrchestratorMCPRole --query 'Role.Arn' --output text)

# Deploy navigate server
agentcore runtime deploy \
  --name robot-navigate-mcp \
  --file neuraflow/agentcore/navigate_mcp_server.py \
  --protocol mcp \
  --transport sse \
  --region us-east-1 \
  --role-arn $ROLE_ARN \
  --env ROBOT_SIMULATOR_MODE=REALISTIC \
  --env AWS_REGION=us-east-1 \
  --memory 512 \
  --cpu 256 \
  --timeout 60

# Wait for deployment
agentcore runtime wait \
  --name robot-navigate-mcp \
  --region us-east-1 \
  --condition ACTIVE

# Get endpoint URL
agentcore runtime describe \
  --name robot-navigate-mcp \
  --region us-east-1 \
  --query 'endpoint_url'

# Example output: https://abc123.agentcore.us-east-1.amazonaws.com
```

### Step 2.3: Deploy Remaining Robot Skill Servers

```bash
# Deploy all 6 robot skill servers
for skill in pick place inspect load_machine unload_machine; do
  echo "Deploying robot-${skill}-mcp..."

  agentcore runtime deploy \
    --name robot-${skill}-mcp \
    --file neuraflow/agentcore/${skill}_mcp_server.py \
    --protocol mcp \
    --transport sse \
    --region us-east-1 \
    --role-arn $ROLE_ARN \
    --env ROBOT_SIMULATOR_MODE=REALISTIC \
    --env AWS_REGION=us-east-1 \
    --memory 512 \
    --cpu 256 \
    --timeout 60

  echo "✅ Deployed robot-${skill}-mcp"
done

# Wait for all to become active
agentcore runtime list --region us-east-1 | grep robot-
```

### Step 2.4: Deploy AWS Tools MCP Server

```bash
# Deploy AWS tools server (S3 + DynamoDB operations)
agentcore runtime deploy \
  --name aws-tools-mcp \
  --file neuraflow/agentcore/aws_tools_mcp_server.py \
  --protocol mcp \
  --transport sse \
  --region us-east-1 \
  --role-arn $ROLE_ARN \
  --env AWS_REGION=us-east-1 \
  --env S3_TRACES_BUCKET=robot-orchestrator-traces \
  --env DYNAMODB_STATE_TABLE=robot-states \
  --memory 512 \
  --cpu 256 \
  --timeout 60

echo "✅ Deployed aws-tools-mcp"
```

### Step 2.5: Verify All Deployments

```bash
# List all deployed runtimes
agentcore runtime list --region us-east-1

# Expected output:
# NAME                      STATUS    PROTOCOL    ENDPOINT
# robot-navigate-mcp        ACTIVE    mcp         https://...
# robot-pick-mcp            ACTIVE    mcp         https://...
# robot-place-mcp           ACTIVE    mcp         https://...
# robot-inspect-mcp         ACTIVE    mcp         https://...
# robot-load-machine-mcp    ACTIVE    mcp         https://...
# robot-unload-machine-mcp  ACTIVE    mcp         https://...
# aws-tools-mcp             ACTIVE    mcp         https://...

# Count active servers
agentcore runtime list --region us-east-1 --filter 'Status=ACTIVE' | wc -l
# Should show: 7
```

---

## Part 3: Create and Configure AgentCore Gateway (1 hour)

### Step 3.1: Create Gateway

```bash
# Create AgentCore Gateway
agentcore gateway create \
  --name robot-orchestrator-gateway \
  --description "MCP Gateway for Robot Skill Orchestrator" \
  --region us-east-1

# Wait for gateway to become active
agentcore gateway wait \
  --name robot-orchestrator-gateway \
  --region us-east-1 \
  --condition ACTIVE

# Get gateway endpoint
export GATEWAY_URL=$(agentcore gateway describe \
  --name robot-orchestrator-gateway \
  --region us-east-1 \
  --query 'endpoint_url' \
  --output text)

echo "Gateway URL: $GATEWAY_URL"
# Example: https://xyz789.gateway.agentcore.us-east-1.amazonaws.com
```

### Step 3.2: Register MCP Tools with Gateway

```bash
# Register navigate tool
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name navigate \
  --runtime-name robot-navigate-mcp \
  --description "Navigate robot to warehouse location" \
  --region us-east-1

# Register pick tool
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name pick \
  --runtime-name robot-pick-mcp \
  --description "Pick object with robot gripper" \
  --region us-east-1

# Register place tool
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name place \
  --runtime-name robot-place-mcp \
  --description "Place object at target location" \
  --region us-east-1

# Register inspect tool
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name inspect \
  --runtime-name robot-inspect-mcp \
  --description "Inspect object quality with vision" \
  --region us-east-1

# Register load_machine tool
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name load_machine \
  --runtime-name robot-load-machine-mcp \
  --description "Load workpiece into CNC machine" \
  --region us-east-1

# Register unload_machine tool
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name unload_machine \
  --runtime-name robot-unload-machine-mcp \
  --description "Unload finished workpiece from machine" \
  --region us-east-1

# Register AWS tools (3 tools in one server)
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name store_execution_trace \
  --runtime-name aws-tools-mcp \
  --description "Store execution trace to S3" \
  --region us-east-1

agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name get_robot_state \
  --runtime-name aws-tools-mcp \
  --description "Get robot state from DynamoDB" \
  --region us-east-1

agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name update_robot_state \
  --runtime-name aws-tools-mcp \
  --description "Update robot state in DynamoDB" \
  --region us-east-1
```

### Step 3.3: Verify Gateway Registration

```bash
# List all registered tools
agentcore gateway list-tools \
  --gateway-name robot-orchestrator-gateway \
  --region us-east-1

# Expected output (9 tools):
# TOOL NAME               RUNTIME NAME              STATUS
# navigate                robot-navigate-mcp        ACTIVE
# pick                    robot-pick-mcp            ACTIVE
# place                   robot-place-mcp           ACTIVE
# inspect                 robot-inspect-mcp         ACTIVE
# load_machine            robot-load-machine-mcp    ACTIVE
# unload_machine          robot-unload-machine-mcp  ACTIVE
# store_execution_trace   aws-tools-mcp             ACTIVE
# get_robot_state         aws-tools-mcp             ACTIVE
# update_robot_state      aws-tools-mcp             ACTIVE

# Count registered tools
agentcore gateway list-tools \
  --gateway-name robot-orchestrator-gateway \
  --region us-east-1 | wc -l
# Should show: 9
```

### Step 3.4: Test Gateway Invocation

```bash
# Test navigate tool through gateway
agentcore gateway invoke-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name navigate \
  --input '{
    "robot_id": "MAV-01",
    "target_location": "B3",
    "path_strategy": "safest"
  }' \
  --region us-east-1

# Expected output:
# {
#   "success": true,
#   "robot_id": "MAV-01",
#   "target_location": "B3",
#   "distance_meters": 15.3,
#   "duration_seconds": 12.5,
#   "path_taken": ["A1", "A2", "B2", "B3"],
#   "battery_used_percent": 2.1
# }

# Test AWS tools - store trace
agentcore gateway invoke-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name store_execution_trace \
  --input '{
    "execution_id": "test-001",
    "trace_data": {
      "task": "Navigate to B3",
      "robot_id": "MAV-01",
      "success": true,
      "duration": 12.5
    }
  }' \
  --region us-east-1

# Verify trace in S3
aws s3 ls s3://robot-orchestrator-traces/execution-traces/ --recursive
```

---

## Part 4: Update Local Code to Use Gateway (30 minutes)

### Step 4.1: Configure Environment Variables

```bash
# Add to .env file
cat >> .env << EOF

# AgentCore Gateway Configuration
USE_MCP_GATEWAY=true
MCP_GATEWAY_URL=$GATEWAY_URL
AWS_REGION=us-east-1
S3_TRACES_BUCKET=robot-orchestrator-traces
DYNAMODB_STATE_TABLE=robot-states
EOF

# Load environment
source .env
```

### Step 4.2: Test ExecutionAgent with Gateway

```bash
# Create test script
cat > test_gateway_integration.py << 'EOF'
import asyncio
import os
from neuraflow.agents.executor import ExecutionAgent
from neuraflow.agents.state import OrchestratorState

async def test_gateway():
    """Test ExecutionAgent with AgentCore Gateway"""

    # Initialize with gateway mode
    agent = ExecutionAgent(
        use_mcp=True,
        use_gateway=True
    )

    print(f"✅ ExecutionAgent initialized with gateway")
    print(f"Gateway URL: {os.getenv('MCP_GATEWAY_URL')}")

    # Create test state
    state = OrchestratorState(
        task_id="test-gateway-001",
        user_instruction="Navigate MAV-01 to location B3",
        execution_plan=[
            {
                "step_id": "step_1",
                "action": "navigate",
                "parameters": {
                    "robot_id": "MAV-01",
                    "target_location": "B3",
                    "path_strategy": "safest"
                }
            }
        ],
        skill_matches={"step_1": ["navigate"]},
        safety_validation={"passed": True}
    )

    # Execute
    print("\n🚀 Executing test plan through gateway...")
    result_state = await agent.process(state)

    # Check results
    if result_state.get("execution_results"):
        for i, result in enumerate(result_state["execution_results"]):
            print(f"\nStep {i+1}: {result.get('data', {}).get('tool_name')}")
            print(f"  Success: {result['success']}")
            print(f"  Duration: {result.get('data', {}).get('duration_seconds', 0):.2f}s")

    print("\n✅ Gateway integration test complete!")

if __name__ == "__main__":
    asyncio.run(test_gateway())
EOF

# Run test
python test_gateway_integration.py
```

### Step 4.3: Verify End-to-End Flow

```bash
# Check CloudWatch logs for MCP server invocations
aws logs tail /aws/bedrock/agentcore/robot-navigate-mcp \
  --region us-east-1 \
  --follow

# Check S3 for stored traces
aws s3 ls s3://robot-orchestrator-traces/execution-traces/ --recursive

# Check DynamoDB for robot state updates
aws dynamodb scan \
  --table-name robot-states \
  --region us-east-1
```

---

## Part 5: Deploy Main Workflow App (30 minutes)

### Step 5.1: Deploy LangGraph Workflow to AgentCore

```bash
# Deploy the main 7-agent workflow
agentcore runtime deploy \
  --name robot-orchestrator-workflow \
  --file neuraflow/agentcore/workflow_app.py \
  --protocol agentcore \
  --region us-east-1 \
  --role-arn $ROLE_ARN \
  --env USE_MCP_GATEWAY=true \
  --env MCP_GATEWAY_URL=$GATEWAY_URL \
  --env AWS_REGION=us-east-1 \
  --env S3_TRACES_BUCKET=robot-orchestrator-traces \
  --env DYNAMODB_STATE_TABLE=robot-states \
  --memory 2048 \
  --cpu 1024 \
  --timeout 300

# Wait for deployment
agentcore runtime wait \
  --name robot-orchestrator-workflow \
  --region us-east-1 \
  --condition ACTIVE
```

### Step 5.2: Test Full Workflow

```bash
# Invoke workflow with user instruction
agentcore runtime invoke \
  --name robot-orchestrator-workflow \
  --input '{
    "user_instruction": "Have MAV-01 navigate to B3, pick a box, and place it at pallet-1",
    "task_context": {
      "warehouse_id": "WH-001",
      "priority": "normal"
    }
  }' \
  --region us-east-1

# Should execute full 7-agent workflow:
# 1. Orchestrator → routes task
# 2. Perception → understands intent
# 3. Planner → creates execution plan
# 4. SkillDiscovery → matches skills
# 5. Safety → validates plan
# 6. Execution → calls MCP tools via gateway
# 7. Feedback → stores trace to S3
```

---

## Monitoring and Observability

### CloudWatch Logs

```bash
# View MCP server logs
aws logs tail /aws/bedrock/agentcore/robot-navigate-mcp --follow

# View workflow logs
aws logs tail /aws/bedrock/agentcore/robot-orchestrator-workflow --follow

# Search for errors
aws logs filter-pattern /aws/bedrock/agentcore/ \
  --filter-pattern "ERROR" \
  --start-time $(date -u -d '10 minutes ago' +%s)000
```

### CloudWatch Metrics

```bash
# Get runtime invocation count
aws cloudwatch get-metric-statistics \
  --namespace AWS/BedrockAgentCore \
  --metric-name Invocations \
  --dimensions Name=RuntimeName,Value=robot-navigate-mcp \
  --start-time $(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Sum

# Get gateway tool invocations
aws cloudwatch get-metric-statistics \
  --namespace AWS/BedrockAgentCore \
  --metric-name GatewayToolInvocations \
  --dimensions Name=GatewayName,Value=robot-orchestrator-gateway \
  --start-time $(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%S) \
  --end-time $(date -u +%Y-%m-%dT%H:%M:%S) \
  --period 300 \
  --statistics Sum
```

### X-Ray Tracing

```bash
# Enable X-Ray for all runtimes
for runtime in robot-navigate-mcp robot-pick-mcp robot-place-mcp robot-inspect-mcp robot-load-machine-mcp robot-unload-machine-mcp aws-tools-mcp robot-orchestrator-workflow; do
  agentcore runtime update \
    --name $runtime \
    --enable-xray \
    --region us-east-1
done

# View traces in AWS Console
# https://console.aws.amazon.com/xray/home?region=us-east-1#/traces
```

---

## Cost Estimation

**Monthly costs (estimated):**

| Service | Usage | Cost/Month |
|---------|-------|------------|
| AgentCore Runtime (7 MCP servers) | 1M invocations | $70 |
| AgentCore Gateway | 1M tool calls | $50 |
| AgentCore Workflow | 100K executions | $100 |
| S3 (traces) | 10GB storage, 1M writes | $5 |
| DynamoDB (robot state) | 1M reads, 100K writes | $2 |
| CloudWatch Logs | 5GB ingestion | $3 |
| **TOTAL** | | **~$230/month** |

**Cost optimization tips:**
- Use on-demand billing (no upfront commitment)
- Set DynamoDB to auto-scaling
- Enable S3 lifecycle policies to delete old traces
- Use AWS Cost Explorer to monitor spending

---

## Troubleshooting

### Common Issues

**Issue: "Runtime deployment failed"**
```bash
# Check deployment logs
agentcore runtime logs \
  --name robot-navigate-mcp \
  --region us-east-1 \
  --tail 100

# Common causes:
# - Missing IAM permissions
# - Syntax error in Python code
# - Missing dependencies
```

**Issue: "Gateway tool not found"**
```bash
# Verify tool registration
agentcore gateway list-tools \
  --gateway-name robot-orchestrator-gateway \
  --region us-east-1

# Re-register if needed
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name navigate \
  --runtime-name robot-navigate-mcp \
  --region us-east-1
```

**Issue: "S3 access denied"**
```bash
# Check IAM role permissions
aws iam get-role-policy \
  --role-name RobotOrchestratorMCPRole \
  --policy-name MCPServerPermissions

# Verify bucket exists
aws s3 ls s3://robot-orchestrator-traces
```

---

## Next Steps

After deployment is complete:

1. ✅ Run integration tests (`test_gateway_integration.py`)
2. ✅ Monitor CloudWatch metrics for 24 hours
3. ✅ Test failure scenarios and retry logic
4. ✅ Document API endpoints for frontend integration
5. ✅ Set up CI/CD pipeline for automated deployments
6. ✅ Create demo video showing full workflow

---

## Rollback Procedure

If issues arise, rollback with:

```bash
# Delete all runtimes
for runtime in robot-navigate-mcp robot-pick-mcp robot-place-mcp robot-inspect-mcp robot-load-machine-mcp robot-unload-machine-mcp aws-tools-mcp robot-orchestrator-workflow; do
  agentcore runtime delete --name $runtime --region us-east-1
done

# Delete gateway
agentcore gateway delete \
  --name robot-orchestrator-gateway \
  --region us-east-1

# Optionally delete AWS resources
aws s3 rb s3://robot-orchestrator-traces --force
aws dynamodb delete-table --table-name robot-states --region us-east-1
aws iam delete-role-policy --role-name RobotOrchestratorMCPRole --policy-name MCPServerPermissions
aws iam delete-role --role-name RobotOrchestratorMCPRole
```

---

## Summary Checklist

**Part 1: AWS Resources** ✅
- [ ] S3 bucket created
- [ ] DynamoDB table created
- [ ] IAM role created with permissions

**Part 2: MCP Servers** ✅
- [ ] 6 robot skill servers deployed
- [ ] 1 AWS tools server deployed
- [ ] All servers showing ACTIVE status

**Part 3: Gateway** ✅
- [ ] Gateway created
- [ ] 9 tools registered
- [ ] Test invocation successful

**Part 4: Integration** ✅
- [ ] Environment variables configured
- [ ] ExecutionAgent updated
- [ ] Gateway integration tested

**Part 5: Workflow** ✅
- [ ] Main workflow deployed
- [ ] End-to-end test successful
- [ ] Monitoring enabled

🎉 **Deployment Complete!**

Your RobotSkillOrchestrator is now running on AWS Bedrock AgentCore with:
- 7 MCP servers for robot skills and AWS operations
- AgentCore Gateway routing tool calls
- Full 7-agent LangGraph workflow
- Production monitoring and observability
