#!/bin/bash
# Script to refresh AWS credentials and create resources

set -e

echo "=== RobotSkillOrchestrator Deployment ==="
echo ""

# Step 1: Check AWS credentials
echo "[1/5] Checking AWS credentials..."
if aws sts get-caller-identity &> /dev/null; then
    echo "✅ AWS credentials valid"
    ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
    echo "   Account ID: $ACCOUNT_ID"
else
    echo "❌ AWS credentials expired or not configured"
    echo ""
    echo "Please refresh your AWS credentials:"
    echo "  Option 1: aws configure"
    echo "  Option 2: aws sso login --profile your-profile"
    echo "  Option 3: export AWS_ACCESS_KEY_ID=... && export AWS_SECRET_ACCESS_KEY=..."
    exit 1
fi

# Step 2: Create S3 bucket
echo ""
echo "[2/5] Creating S3 bucket for execution traces..."
if aws s3 ls s3://robot-orchestrator-traces 2>&1 | grep -q 'NoSuchBucket'; then
    aws s3 mb s3://robot-orchestrator-traces --region us-east-1
    aws s3api put-bucket-versioning \
        --bucket robot-orchestrator-traces \
        --versioning-configuration Status=Enabled
    echo "✅ S3 bucket created: robot-orchestrator-traces"
else
    echo "✅ S3 bucket already exists"
fi

# Step 3: Create DynamoDB table
echo ""
echo "[3/5] Creating DynamoDB table for robot state..."
if ! aws dynamodb describe-table --table-name robot-states --region us-east-1 &> /dev/null; then
    aws dynamodb create-table \
        --table-name robot-states \
        --attribute-definitions AttributeName=robot_id,AttributeType=S \
        --key-schema AttributeName=robot_id,KeyType=HASH \
        --billing-mode PAY_PER_REQUEST \
        --region us-east-1 &> /dev/null
    
    echo "   Waiting for table to become active..."
    aws dynamodb wait table-exists --table-name robot-states --region us-east-1
    echo "✅ DynamoDB table created: robot-states"
else
    echo "✅ DynamoDB table already exists"
fi

# Step 4: Seed robot data
echo ""
echo "[4/5] Seeding initial robot data..."
aws dynamodb put-item \
    --table-name robot-states \
    --item '{
        "robot_id": {"S": "MAV-01"},
        "robot_type": {"S": "mobile_robot"},
        "battery_percent": {"N": "85"},
        "location": {"S": "A1"},
        "status": {"S": "idle"},
        "last_updated": {"S": "2026-05-29T00:00:00Z"}
    }' &> /dev/null

aws dynamodb put-item \
    --table-name robot-states \
    --item '{
        "robot_id": {"S": "MAiRA-01"},
        "robot_type": {"S": "industrial_robot_arm"},
        "battery_percent": {"N": "92"},
        "location": {"S": "cell-3"},
        "status": {"S": "idle"},
        "last_updated": {"S": "2026-05-29T00:00:00Z"}
    }' &> /dev/null

echo "✅ Seeded robot data (MAV-01, MAiRA-01)"

# Step 5: Verify resources
echo ""
echo "[5/5] Verifying AWS resources..."
echo ""
echo "S3 Bucket:"
aws s3 ls s3://robot-orchestrator-traces
echo ""
echo "DynamoDB Table:"
aws dynamodb scan --table-name robot-states --region us-east-1 --query 'Items[].robot_id.S' --output table

echo ""
echo "========================================="
echo "✅ AWS Resources Created Successfully!"
echo "========================================="
echo ""
echo "Next steps:"
echo "  1. Test MCP servers locally: ./scripts/start_mcp_servers.sh"
echo "  2. Run integration tests: pytest tests/agentcore/ -v"
echo "  3. Deploy to Lambda/ECS when ready"
echo ""
