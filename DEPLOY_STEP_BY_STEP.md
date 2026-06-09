# Step-by-Step AgentCore Deployment Guide

**Complete walkthrough for deploying RobotSkillOrchestrator to AWS Bedrock AgentCore**

---

## 📋 Overview

**What we're deploying:**
- 7 MCP servers (robot skills + AWS tools)
- AgentCore Gateway
- Main workflow runtime
- S3 + DynamoDB storage

**What you need:**
- AWS account with credentials
- Terminal/command line
- ~2 hours of time

**Cost estimate:**
- ~$230/month for moderate usage

---

## PART 1: Prepare AWS Credentials (10 minutes)

### Step 1.1: Get Your AWS Credentials

You need:
- AWS Access Key ID
- AWS Secret Access Key
- (Optional) AWS Session Token if using temporary credentials

**Where to find them:**
1. Go to: https://console.aws.amazon.com/
2. Click your username (top right)
3. Select "Security Credentials"
4. Under "Access keys", click "Create New Access Key"
5. Copy the Access Key ID and Secret Access Key

### Step 1.2: Configure AWS CLI on Your Mac

```bash
aws configure

# When prompted, enter:
# AWS Access Key ID: [paste your access key ID]
# AWS Secret Access Key: [paste your secret access key]
# Default region: us-east-1
# Default output format: json

# Press Enter for region and format
```

### Step 1.3: Verify Credentials Work

```bash
aws sts get-caller-identity

# You should see output like:
# {
#     "UserId": "AIDAI...",
#     "Account": "123456789012",
#     "Arn": "arn:aws:iam::123456789012:user/your-username"
# }
```

**If it fails:**
- Check that you copied the access key correctly
- Make sure the access key is active (not disabled)
- Try creating a new access key

**✅ When you see the UserId/Account/Arn, move to Part 2**

---

## PART 2: Create AWS Resources (15 minutes)

### Step 2.1: Create S3 Bucket for Execution Traces

```bash
# Create bucket
aws s3 mb s3://robot-orchestrator-traces --region us-east-1

# Enable versioning (backup of old traces)
aws s3api put-bucket-versioning \
  --bucket robot-orchestrator-traces \
  --versioning-configuration Status=Enabled

# Verify it was created
aws s3 ls | grep robot-orchestrator-traces

# Output should show:
# 2026-05-29 10:30:45 robot-orchestrator-traces
```

**If you get "bucket already exists":**
- That's fine, it means someone already created it
- You can proceed to next step

### Step 2.2: Create DynamoDB Table for Robot State

```bash
# Create table
aws dynamodb create-table \
  --table-name robot-states \
  --attribute-definitions AttributeName=robot_id,AttributeType=S \
  --key-schema AttributeName=robot_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --region us-east-1

# Wait for it to be created (takes ~30 seconds)
aws dynamodb wait table-exists \
  --table-name robot-states \
  --region us-east-1

# Verify table status
aws dynamodb describe-table \
  --table-name robot-states \
  --region us-east-1 \
  --query 'Table.TableStatus'

# Output should be: "ACTIVE"
```

### Step 2.3: Add Test Robot Data to DynamoDB

```bash
# Add MAV-01 (mobile robot)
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

# Add MAiRA-01 (industrial arm)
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

# Verify data was added
aws dynamodb scan --table-name robot-states --region us-east-1

# Output should show both robots
```

**✅ When both S3 and DynamoDB are created, move to Part 3**

---

## PART 3: Create IAM Role (10 minutes)

### Step 3.1: Create IAM Role for MCP Servers

```bash
# Create trust policy file
cat > /tmp/agentcore-trust.json << 'EOF'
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

# Create the IAM role
aws iam create-role \
  --role-name RobotOrchestratorMCPRole \
  --assume-role-policy-document file:///tmp/agentcore-trust.json

# Output shows the role ARN, save it for later
# It looks like: arn:aws:iam::123456789012:role/RobotOrchestratorMCPRole
```

### Step 3.2: Add Permissions to the Role

```bash
# Create permissions policy file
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

# Attach permissions to the role
aws iam put-role-policy \
  --role-name RobotOrchestratorMCPRole \
  --policy-name MCPServerPermissions \
  --policy-document file:///tmp/mcp-permissions.json
```

### Step 3.3: Verify Role Creation

```bash
# Get the role ARN (save this for deployment!)
aws iam get-role \
  --role-name RobotOrchestratorMCPRole \
  --query 'Role.Arn' \
  --output text

# Output: arn:aws:iam::123456789012:role/RobotOrchestratorMCPRole
# Save this value to use in Part 4
```

**✅ When you have the role ARN, move to Part 4**

---

## PART 4: Deploy MCP Servers to AgentCore (1 hour)

### Step 4.1: Install AgentCore CLI

```bash
# First check if bedrock-agentcore-cli is available
pip install bedrock-agentcore-cli

# Verify installation
agentcore --version

# If this fails with "No distribution found", AgentCore CLI might not be public yet
# In that case, see PART 5 for alternative deployment methods
```

### Step 4.2: Set Environment Variables

```bash
# Get your role ARN from Part 3
export ROLE_ARN="arn:aws:iam::YOUR_ACCOUNT_ID:role/RobotOrchestratorMCPRole"

# Example (replace YOUR_ACCOUNT_ID with your actual account ID):
# export ROLE_ARN="arn:aws:iam::123456789012:role/RobotOrchestratorMCPRole"

# Verify
echo $ROLE_ARN
# Should output your role ARN
```

### Step 4.3: Deploy Navigate MCP Server

```bash
# Change to project directory
cd /Users/rittik.basumerckgroup.com/Documents/My_Data/Topicforpost/RobotSkillOrchestrator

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

# Wait for deployment to complete
agentcore runtime wait \
  --name robot-navigate-mcp \
  --region us-east-1 \
  --condition ACTIVE

# Check deployment status
agentcore runtime describe \
  --name robot-navigate-mcp \
  --region us-east-1

# You should see status: ACTIVE
```

### Step 4.4: Deploy Remaining Robot Skill Servers

```bash
# Deploy pick server
agentcore runtime deploy \
  --name robot-pick-mcp \
  --file neuraflow/agentcore/pick_mcp_server.py \
  --protocol mcp \
  --transport sse \
  --region us-east-1 \
  --role-arn $ROLE_ARN \
  --env ROBOT_SIMULATOR_MODE=REALISTIC \
  --memory 512 \
  --cpu 256 \
  --timeout 60

agentcore runtime wait --name robot-pick-mcp --region us-east-1 --condition ACTIVE

# Deploy place server
agentcore runtime deploy \
  --name robot-place-mcp \
  --file neuraflow/agentcore/place_mcp_server.py \
  --protocol mcp \
  --transport sse \
  --region us-east-1 \
  --role-arn $ROLE_ARN \
  --env ROBOT_SIMULATOR_MODE=REALISTIC \
  --memory 512 \
  --cpu 256 \
  --timeout 60

agentcore runtime wait --name robot-place-mcp --region us-east-1 --condition ACTIVE

# Deploy inspect server
agentcore runtime deploy \
  --name robot-inspect-mcp \
  --file neuraflow/agentcore/inspect_mcp_server.py \
  --protocol mcp \
  --transport sse \
  --region us-east-1 \
  --role-arn $ROLE_ARN \
  --env ROBOT_SIMULATOR_MODE=REALISTIC \
  --memory 512 \
  --cpu 256 \
  --timeout 60

agentcore runtime wait --name robot-inspect-mcp --region us-east-1 --condition ACTIVE

# Deploy load_machine server
agentcore runtime deploy \
  --name robot-load-machine-mcp \
  --file neuraflow/agentcore/load_machine_mcp_server.py \
  --protocol mcp \
  --transport sse \
  --region us-east-1 \
  --role-arn $ROLE_ARN \
  --env ROBOT_SIMULATOR_MODE=REALISTIC \
  --memory 512 \
  --cpu 256 \
  --timeout 60

agentcore runtime wait --name robot-load-machine-mcp --region us-east-1 --condition ACTIVE

# Deploy unload_machine server
agentcore runtime deploy \
  --name robot-unload-machine-mcp \
  --file neuraflow/agentcore/unload_machine_mcp_server.py \
  --protocol mcp \
  --transport sse \
  --region us-east-1 \
  --role-arn $ROLE_ARN \
  --env ROBOT_SIMULATOR_MODE=REALISTIC \
  --memory 512 \
  --cpu 256 \
  --timeout 60

agentcore runtime wait --name robot-unload-machine-mcp --region us-east-1 --condition ACTIVE
```

### Step 4.5: Deploy AWS Tools MCP Server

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

agentcore runtime wait --name aws-tools-mcp --region us-east-1 --condition ACTIVE
```

### Step 4.6: Verify All Deployments

```bash
# List all deployed runtimes
agentcore runtime list --region us-east-1

# You should see 7 runtimes, all with status ACTIVE:
# NAME                      STATUS    ENDPOINT
# robot-navigate-mcp        ACTIVE    https://...
# robot-pick-mcp            ACTIVE    https://...
# robot-place-mcp           ACTIVE    https://...
# robot-inspect-mcp         ACTIVE    https://...
# robot-load-machine-mcp    ACTIVE    https://...
# robot-unload-machine-mcp  ACTIVE    https://...
# aws-tools-mcp             ACTIVE    https://...
```

**✅ When all 7 runtimes show ACTIVE, move to Part 5**

---

## PART 5: Create and Configure AgentCore Gateway (30 minutes)

### Step 5.1: Create Gateway

```bash
# Create the gateway
agentcore gateway create \
  --name robot-orchestrator-gateway \
  --description "MCP Gateway for Robot Skill Orchestrator" \
  --region us-east-1

# Wait for gateway to become active
agentcore gateway wait \
  --name robot-orchestrator-gateway \
  --region us-east-1 \
  --condition ACTIVE

# Get gateway endpoint URL
export GATEWAY_URL=$(agentcore gateway describe \
  --name robot-orchestrator-gateway \
  --region us-east-1 \
  --query 'endpoint_url' \
  --output text)

echo "Gateway URL: $GATEWAY_URL"
# Save this URL for later use
```

### Step 5.2: Register Navigate Tool with Gateway

```bash
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name navigate \
  --runtime-name robot-navigate-mcp \
  --description "Navigate robot to warehouse location" \
  --region us-east-1
```

### Step 5.3: Register Other Robot Skills

```bash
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
```

### Step 5.4: Register AWS Tools

```bash
# Register store_execution_trace
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name store_execution_trace \
  --runtime-name aws-tools-mcp \
  --description "Store execution trace to S3" \
  --region us-east-1

# Register get_robot_state
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name get_robot_state \
  --runtime-name aws-tools-mcp \
  --description "Get robot state from DynamoDB" \
  --region us-east-1

# Register update_robot_state
agentcore gateway register-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name update_robot_state \
  --runtime-name aws-tools-mcp \
  --description "Update robot state in DynamoDB" \
  --region us-east-1
```

### Step 5.5: Verify Gateway Configuration

```bash
# List all registered tools
agentcore gateway list-tools \
  --gateway-name robot-orchestrator-gateway \
  --region us-east-1

# You should see 9 tools, all ACTIVE:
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
```

**✅ When all 9 tools are registered, move to Part 6**

---

## PART 6: Deploy Main Workflow (15 minutes)

### Step 6.1: Deploy Workflow Runtime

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

# Verify deployment
agentcore runtime describe \
  --name robot-orchestrator-workflow \
  --region us-east-1
```

### Step 6.2: Test the Deployment

```bash
# Test a single tool call through the gateway
agentcore gateway invoke-tool \
  --gateway-name robot-orchestrator-gateway \
  --tool-name navigate \
  --input '{
    "robot_id": "MAV-01",
    "target_location": "B3",
    "path_strategy": "safest"
  }' \
  --region us-east-1

# You should get a response with navigation result:
# {
#   "success": true,
#   "robot_id": "MAV-01",
#   "target_location": "B3",
#   "distance_meters": 15.3,
#   "duration_seconds": 12.5,
#   ...
# }
```

### Step 6.3: Test Full Workflow Execution

```bash
# Invoke the complete multi-step workflow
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

# You should see the workflow:
# 1. Parse instruction (Orchestrator → Perception)
# 2. Create plan (Planner)
# 3. Match skills (SkillDiscovery)
# 4. Validate safety (Safety)
# 5. Execute steps (Execution → Gateway → MCP servers → Robots)
# 6. Store trace (Feedback)
```

**✅ When both tests pass, your deployment is complete!**

---

## PART 7: Verification & Monitoring (10 minutes)

### Step 7.1: Check All Deployments

```bash
# List everything
agentcore runtime list --region us-east-1
agentcore gateway list --region us-east-1

# You should have:
# - 7 MCP servers (ACTIVE)
# - 1 gateway (ACTIVE)
# - 1 workflow (ACTIVE)
```

### Step 7.2: View Logs

```bash
# View MCP server logs
aws logs tail /aws/bedrock/agentcore/robot-navigate-mcp --follow

# View workflow logs
aws logs tail /aws/bedrock/agentcore/robot-orchestrator-workflow --follow
```

### Step 7.3: Check S3 for Stored Traces

```bash
# List execution traces
aws s3 ls s3://robot-orchestrator-traces/execution-traces/ --recursive

# You should see trace files like:
# 2026/05/29/exec-001.json
# 2026/05/29/exec-002.json
```

### Step 7.4: Check DynamoDB for Updated State

```bash
# View robot states
aws dynamodb scan --table-name robot-states --region us-east-1

# You should see updated battery levels and locations
```

---

## 🎉 Deployment Complete!

You now have:
- ✅ 7 MCP servers deployed to AgentCore
- ✅ Gateway routing 9 tools
- ✅ Main workflow running
- ✅ S3 storing execution traces
- ✅ DynamoDB tracking robot state
- ✅ CloudWatch monitoring everything

---

## 🔧 Common Issues & Solutions

### Issue: "bedrock-agentcore-cli not found"

**Cause:** Package might not be publicly available yet

**Solution:** Use AWS CLI with bedrock commands instead:
```bash
aws bedrock agent create-agent ...
aws bedrock agent runtime invoke-agent ...
```

---

### Issue: "AccessDenied" errors

**Cause:** IAM role doesn't have proper permissions

**Solution:**
```bash
# Verify role permissions
aws iam get-role-policy \
  --role-name RobotOrchestratorMCPRole \
  --policy-name MCPServerPermissions

# If missing, re-run Part 3.2
```

---

### Issue: "Runtime not responding"

**Cause:** Server crashed or timeout

**Solution:**
```bash
# Check logs
agentcore runtime logs --name robot-navigate-mcp --tail 50

# Redeploy if needed
agentcore runtime delete --name robot-navigate-mcp
# Then re-run Part 4.3
```

---

## 📊 Cost Tracking

```bash
# Monitor spending
aws ce get-cost-and-usage \
  --time-period Start=$(date -u -d 'month ago' +%Y-%m-01),End=$(date -u +%Y-%m-%d) \
  --granularity MONTHLY \
  --metrics BlendedCost \
  --filter '{"Dimensions": {"Key": "SERVICE", "Values": ["AWS Bedrock AgentCore"]}}'
```

---

## ✅ Completion Checklist

After completing all parts:

- [ ] AWS credentials configured
- [ ] S3 bucket created
- [ ] DynamoDB table created
- [ ] IAM role created with permissions
- [ ] 7 MCP servers deployed
- [ ] Gateway created
- [ ] 9 tools registered
- [ ] Workflow deployed
- [ ] Single tool test passing
- [ ] Full workflow test passing
- [ ] Logs visible in CloudWatch
- [ ] Traces in S3
- [ ] States in DynamoDB

**When all checkboxes are checked, you're done! 🎉**

---

## 📞 Need Help?

**AWS Support:**
- AWS Support Center: https://console.aws.amazon.com/support/
- Bedrock Documentation: https://docs.aws.amazon.com/bedrock/

**Project Documentation:**
- Architecture: `docs/ARCHITECTURE_DIAGRAM.md`
- Troubleshooting: `docs/DEPLOYMENT_GUIDE.md`
- Practical options: `docs/PRACTICAL_DEPLOYMENT.md`
