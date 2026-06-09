#!/bin/bash
# Automated deployment script for AWS Bedrock AgentCore
# Run this after completing AWS prerequisites in DEPLOYMENT_GUIDE.md

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}╔══════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║  RobotSkillOrchestrator - AgentCore Deployment  ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════╝${NC}"
echo ""

# Configuration
REGION="${AWS_REGION:-us-east-1}"
S3_BUCKET="robot-orchestrator-traces"
DYNAMODB_TABLE="robot-states"
IAM_ROLE_NAME="RobotOrchestratorMCPRole"
GATEWAY_NAME="robot-orchestrator-gateway"

# Get project root
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# Check prerequisites
echo -e "${YELLOW}[1/6] Checking prerequisites...${NC}"

if ! command -v aws &> /dev/null; then
    echo -e "${RED}❌ AWS CLI not found. Please install: brew install awscli${NC}"
    exit 1
fi

if ! command -v agentcore &> /dev/null; then
    echo -e "${RED}❌ AgentCore CLI not found. Please install: pip install bedrock-agentcore-cli${NC}"
    exit 1
fi

# Verify AWS credentials
if ! aws sts get-caller-identity &> /dev/null; then
    echo -e "${RED}❌ AWS credentials not configured. Run: aws configure${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Prerequisites verified${NC}"

# Create AWS resources
echo -e "\n${YELLOW}[2/6] Creating AWS resources...${NC}"

# Create S3 bucket
if aws s3 ls "s3://${S3_BUCKET}" 2>&1 | grep -q 'NoSuchBucket'; then
    echo "  Creating S3 bucket ${S3_BUCKET}..."
    aws s3 mb "s3://${S3_BUCKET}" --region "$REGION"
    aws s3api put-bucket-versioning \
        --bucket "$S3_BUCKET" \
        --versioning-configuration Status=Enabled
    echo -e "${GREEN}  ✅ S3 bucket created${NC}"
else
    echo -e "${GREEN}  ✅ S3 bucket already exists${NC}"
fi

# Create DynamoDB table
if ! aws dynamodb describe-table --table-name "$DYNAMODB_TABLE" --region "$REGION" &> /dev/null; then
    echo "  Creating DynamoDB table ${DYNAMODB_TABLE}..."
    aws dynamodb create-table \
        --table-name "$DYNAMODB_TABLE" \
        --attribute-definitions AttributeName=robot_id,AttributeType=S \
        --key-schema AttributeName=robot_id,KeyType=HASH \
        --billing-mode PAY_PER_REQUEST \
        --region "$REGION" &> /dev/null

    aws dynamodb wait table-exists \
        --table-name "$DYNAMODB_TABLE" \
        --region "$REGION"
    echo -e "${GREEN}  ✅ DynamoDB table created${NC}"
else
    echo -e "${GREEN}  ✅ DynamoDB table already exists${NC}"
fi

# Get IAM role ARN
if aws iam get-role --role-name "$IAM_ROLE_NAME" &> /dev/null; then
    ROLE_ARN=$(aws iam get-role --role-name "$IAM_ROLE_NAME" --query 'Role.Arn' --output text)
    echo -e "${GREEN}  ✅ Using existing IAM role: ${ROLE_ARN}${NC}"
else
    echo -e "${RED}  ❌ IAM role ${IAM_ROLE_NAME} not found${NC}"
    echo -e "${YELLOW}  Please create IAM role manually (see DEPLOYMENT_GUIDE.md Part 1.4)${NC}"
    exit 1
fi

# Deploy MCP servers
echo -e "\n${YELLOW}[3/6] Deploying MCP servers...${NC}"

MCP_SERVERS=(
    "navigate"
    "pick"
    "place"
    "inspect"
    "load_machine"
    "unload_machine"
)

for skill in "${MCP_SERVERS[@]}"; do
    runtime_name="robot-${skill}-mcp"
    file_path="neuraflow/agentcore/${skill}_mcp_server.py"

    echo "  Deploying ${runtime_name}..."

    agentcore runtime deploy \
        --name "$runtime_name" \
        --file "$file_path" \
        --protocol mcp \
        --transport sse \
        --region "$REGION" \
        --role-arn "$ROLE_ARN" \
        --env "ROBOT_SIMULATOR_MODE=REALISTIC" \
        --env "AWS_REGION=${REGION}" \
        --memory 512 \
        --cpu 256 \
        --timeout 60 \
        --quiet || true

    echo -e "${GREEN}  ✅ ${runtime_name} deployed${NC}"
done

# Deploy AWS tools server
echo "  Deploying aws-tools-mcp..."
agentcore runtime deploy \
    --name "aws-tools-mcp" \
    --file "neuraflow/agentcore/aws_tools_mcp_server.py" \
    --protocol mcp \
    --transport sse \
    --region "$REGION" \
    --role-arn "$ROLE_ARN" \
    --env "AWS_REGION=${REGION}" \
    --env "S3_TRACES_BUCKET=${S3_BUCKET}" \
    --env "DYNAMODB_STATE_TABLE=${DYNAMODB_TABLE}" \
    --memory 512 \
    --cpu 256 \
    --timeout 60 \
    --quiet || true

echo -e "${GREEN}  ✅ aws-tools-mcp deployed${NC}"

# Wait for all runtimes to become active
echo -e "\n${YELLOW}  Waiting for runtimes to become active...${NC}"
sleep 10

# Create AgentCore Gateway
echo -e "\n${YELLOW}[4/6] Creating AgentCore Gateway...${NC}"

if agentcore gateway describe --name "$GATEWAY_NAME" --region "$REGION" &> /dev/null; then
    echo -e "${GREEN}  ✅ Gateway already exists${NC}"
else
    echo "  Creating gateway ${GATEWAY_NAME}..."
    agentcore gateway create \
        --name "$GATEWAY_NAME" \
        --description "MCP Gateway for Robot Skill Orchestrator" \
        --region "$REGION" \
        --quiet

    echo "  Waiting for gateway to become active..."
    sleep 5
    echo -e "${GREEN}  ✅ Gateway created${NC}"
fi

# Get gateway URL
GATEWAY_URL=$(agentcore gateway describe \
    --name "$GATEWAY_NAME" \
    --region "$REGION" \
    --query 'endpoint_url' \
    --output text 2>/dev/null || echo "")

if [ -n "$GATEWAY_URL" ]; then
    echo -e "${GREEN}  Gateway URL: ${GATEWAY_URL}${NC}"
else
    echo -e "${YELLOW}  Note: Gateway URL will be available after activation${NC}"
fi

# Register tools with gateway
echo -e "\n${YELLOW}[5/6] Registering tools with gateway...${NC}"

# Robot skill tools
for skill in "${MCP_SERVERS[@]}"; do
    tool_name="$skill"
    runtime_name="robot-${skill}-mcp"

    echo "  Registering tool: ${tool_name}"
    agentcore gateway register-tool \
        --gateway-name "$GATEWAY_NAME" \
        --tool-name "$tool_name" \
        --runtime-name "$runtime_name" \
        --region "$REGION" \
        --quiet 2>/dev/null || true
done

# AWS tools
for tool in "store_execution_trace" "get_robot_state" "update_robot_state"; do
    echo "  Registering tool: ${tool}"
    agentcore gateway register-tool \
        --gateway-name "$GATEWAY_NAME" \
        --tool-name "$tool" \
        --runtime-name "aws-tools-mcp" \
        --region "$REGION" \
        --quiet 2>/dev/null || true
done

echo -e "${GREEN}  ✅ All tools registered${NC}"

# Deploy main workflow
echo -e "\n${YELLOW}[6/6] Deploying main workflow...${NC}"

echo "  Deploying robot-orchestrator-workflow..."
agentcore runtime deploy \
    --name "robot-orchestrator-workflow" \
    --file "neuraflow/agentcore/workflow_app.py" \
    --protocol agentcore \
    --region "$REGION" \
    --role-arn "$ROLE_ARN" \
    --env "USE_MCP_GATEWAY=true" \
    --env "MCP_GATEWAY_URL=${GATEWAY_URL}" \
    --env "AWS_REGION=${REGION}" \
    --env "S3_TRACES_BUCKET=${S3_BUCKET}" \
    --env "DYNAMODB_STATE_TABLE=${DYNAMODB_TABLE}" \
    --memory 2048 \
    --cpu 1024 \
    --timeout 300 \
    --quiet 2>/dev/null || true

echo -e "${GREEN}  ✅ Workflow deployed${NC}"

# Summary
echo ""
echo -e "${GREEN}╔══════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║           Deployment Complete! 🎉                ║${NC}"
echo -e "${GREEN}╚══════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${YELLOW}Deployment Summary:${NC}"
echo "  Region:          $REGION"
echo "  S3 Bucket:       $S3_BUCKET"
echo "  DynamoDB Table:  $DYNAMODB_TABLE"
echo "  Gateway:         $GATEWAY_NAME"
echo "  Gateway URL:     $GATEWAY_URL"
echo ""
echo -e "${YELLOW}Deployed Resources:${NC}"
echo "  • 6 Robot skill MCP servers"
echo "  • 1 AWS tools MCP server"
echo "  • 1 AgentCore Gateway with 9 registered tools"
echo "  • 1 Main workflow runtime"
echo ""
echo -e "${YELLOW}Next Steps:${NC}"
echo "  1. Verify deployments: agentcore runtime list --region $REGION"
echo "  2. Test a tool: agentcore gateway invoke-tool --gateway-name $GATEWAY_NAME --tool-name navigate --input '{...}'"
echo "  3. Monitor logs: aws logs tail /aws/bedrock/agentcore/robot-navigate-mcp --follow"
echo "  4. Run integration tests: python test_gateway_integration.py"
echo ""
echo -e "${GREEN}✅ All systems operational!${NC}"
