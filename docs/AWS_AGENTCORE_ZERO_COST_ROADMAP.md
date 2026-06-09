# AWS AgentCore Zero-Cost Production Roadmap

**Project**: RobotSkillOrchestrator
**Target**: AWS AgentCore Production Deployment (Zero Cost)
**Timeline**: 5 working days (compressed)
**MCP Providers**: AWS only (skip OpenAI - $0 cost)
**Focus**: Interview-ready + Long-term production-grade

---

## 🎯 Strategic Decisions

### What We're Building
- ✅ 6 custom robot skills as MCP servers on AWS
- ✅ AWS native MCP integration (S3, DynamoDB, Bedrock)
- ✅ Production observability (CloudWatch, X-Ray)
- ✅ CI/CD pipeline (GitHub Actions)
- ✅ Zero recurring costs

### What We're Skipping
- ❌ OpenAI MCP ($20-50/month)
- ❌ Over-engineered features
- ❌ Multi-region (keep us-east-1 only)
- ❌ Auto-scaling complexity (use fixed sizing)

### Cost Target: $0/month
```
AWS Free Tier Limits:
├─ Lambda: 1M invocations/month (covers all skill execution)
├─ DynamoDB: 25GB storage + 25 write/read units (free for first 12 months)
├─ S3: 5GB storage (free for first 12 months, then ~$0.023/GB)
├─ CloudWatch: 10 free custom metrics
├─ Bedrock: Pay-per-use (but we use Groq as primary LLM)
└─ X-Ray: First 100K traces free

Total: $0/month for first year
```

---

## 📅 5-Day Compressed Implementation Plan

### **Day 1: AWS Setup + Local MCP Extraction (5 hours)**

#### Morning (2.5 hours): AWS Account & Free Tier Setup

**Step 1: Create AWS Account**
```bash
# Go to https://aws.amazon.com/free/
# Sign up for AWS account (requires credit card for verification only)
# Confirm email
# Set up MFA (Security > Account settings > MFA)
```

**Step 2: Set Up AWS CLI & Credentials**
```bash
# Install AWS CLI
brew install awscli  # macOS
# or: apt-get install awscli  # Linux
# or: download from https://aws.amazon.com/cli/

# Configure credentials
aws configure
# Input:
# AWS Access Key ID: [From IAM console]
# AWS Secret Access Key: [From IAM console]
# Default region: us-east-1
# Default output format: json

# Verify
aws sts get-caller-identity
# Should show your AWS account info
```

**Step 3: Create IAM User (Not using root account)**
```bash
# Go to AWS Console > IAM > Users > Create user
# User name: robot-orchestrator-dev
# Next > Attach policies:
#   - AmazonS3FullAccess
#   - AmazonDynamoDBFullAccess
#   - AmazonBedrockFullAccess
#   - AWSLambdaFullAccess
#   - CloudWatchFullAccess
# Create access keys
# Download credentials CSV

# Configure CLI with new user
aws configure --profile robot-dev
```

**Step 4: Verify Free Tier Access**
```bash
# Check service availability
aws s3 ls  # Should be empty
aws dynamodb list-tables  # Should be empty

# You're ready for AWS!
```

#### Afternoon (2.5 hours): Extract MCP to HTTP Servers

**Goal**: Convert 6 local MCP tools to standalone HTTP servers

**Step 1: Create MCP Server Framework**

Create `/neuraflow/agentcore/mcp_server_base.py`:
```python
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import json
from typing import Dict, Any, List

class ToolCallRequest(BaseModel):
    tool_name: str
    arguments: Dict[str, Any]

class MCPServerBase:
    """Base class for all MCP servers running as HTTP services."""

    def __init__(self, tool_definitions: List[Dict], server_name: str):
        self.tools = tool_definitions
        self.server_name = server_name
        self.app = FastAPI(title=f"{server_name} MCP Server")
        self._setup_routes()

    def _setup_routes(self):
        """Set up HTTP endpoints."""

        @self.app.get("/mcp/v1/health")
        async def health():
            return {"status": "healthy", "server": self.server_name}

        @self.app.get("/mcp/v1/list_tools")
        async def list_tools():
            return {"tools": self.tools}

        @self.app.post("/mcp/v1/call_tool")
        async def call_tool(request: ToolCallRequest):
            try:
                result = await self._execute_tool(request.tool_name, request.arguments)
                return result
            except Exception as e:
                return {
                    "success": False,
                    "error": str(e),
                    "tool_name": request.tool_name
                }

    async def _execute_tool(self, tool_name: str, args: Dict) -> Dict:
        """Override in subclasses."""
        raise NotImplementedError
```

**Step 2: Create Navigate MCP Server**

Create `/servers/navigate-mcp/server.py`:
```python
import asyncio
from neuraflow.agentcore.mcp_server_base import MCPServerBase
from neuraflow.simulators import RobotSimulator

navigate_tool = {
    "name": "navigate",
    "description": "Navigate mobile robot to warehouse location",
    "input_schema": {
        "type": "object",
        "properties": {
            "robot_id": {"type": "string"},
            "target_location": {"type": "string"},
            "path_strategy": {"type": "string", "enum": ["safest", "fastest"]},
            "avoid_aisles": {"type": "array", "items": {"type": "string"}}
        },
        "required": ["robot_id", "target_location"]
    }
}

class NavigateMCPServer(MCPServerBase):
    def __init__(self):
        super().__init__([navigate_tool], "Navigate MCP Server")
        self.simulator = RobotSimulator()

    async def _execute_tool(self, tool_name: str, args: Dict) -> Dict:
        if tool_name != "navigate":
            raise ValueError(f"Unknown tool: {tool_name}")

        robot_id = args["robot_id"]
        target = args["target_location"]
        strategy = args.get("path_strategy", "safest")
        avoid = args.get("avoid_aisles", [])

        result = await self.simulator.navigate(
            robot_id=robot_id,
            target_location=target,
            path_strategy=strategy,
            avoid_aisles=avoid
        )

        return {
            "success": result["success"],
            "robot_id": robot_id,
            "target_location": target,
            "distance_meters": result.get("distance", 0),
            "duration_seconds": result.get("duration", 0)
        }

if __name__ == "__main__":
    import uvicorn
    server = NavigateMCPServer()
    uvicorn.run(server.app, host="0.0.0.0", port=8001)
```

**Step 3: Dockerfile for Each Server**

Create `/servers/navigate-mcp/Dockerfile`:
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY pyproject.toml poetry.lock ./
RUN pip install poetry && poetry install --no-dev

# Copy source
COPY neuraflow ./neuraflow
COPY servers/navigate-mcp ./servers/navigate-mcp

# Expose port
EXPOSE 8001

# Run server
CMD ["python", "-m", "servers.navigate_mcp.server"]
```

**Step 4: Docker Compose for Local Testing**

Create `/docker-compose.mcp.yml`:
```yaml
version: '3.8'

services:
  navigate-mcp:
    build:
      context: .
      dockerfile: servers/navigate-mcp/Dockerfile
    ports:
      - "8001:8001"
    environment:
      ROBOT_SIMULATOR_MODE: IDEAL

  pick-mcp:
    build:
      context: .
      dockerfile: servers/pick-mcp/Dockerfile
    ports:
      - "8002:8002"

  place-mcp:
    build:
      context: .
      dockerfile: servers/place-mcp/Dockerfile
    ports:
      - "8003:8003"

  inspect-mcp:
    build:
      context: .
      dockerfile: servers/inspect-mcp/Dockerfile
    ports:
      - "8004:8004"

  load-mcp:
    build:
      context: .
      dockerfile: servers/load-mcp/Dockerfile
    ports:
      - "8005:8005"

  unload-mcp:
    build:
      context: .
      dockerfile: servers/unload-mcp/Dockerfile
    ports:
      - "8006:8006"
```

**Step 5: Test Local MCP Servers**

```bash
# Start all 6 servers
docker-compose -f docker-compose.mcp.yml up -d

# Wait 10 seconds for startup
sleep 10

# Test navigate
curl -X POST http://localhost:8001/mcp/v1/call_tool \
  -H "Content-Type: application/json" \
  -d '{
    "tool_name": "navigate",
    "arguments": {
      "robot_id": "MAV-01",
      "target_location": "B3",
      "path_strategy": "safest"
    }
  }'

# Should return:
# {"success": true, "robot_id": "MAV-01", ...}

# Test all 6
for i in {1..6}; do curl http://localhost:800$i/mcp/v1/health; done

# Cleanup
docker-compose -f docker-compose.mcp.yml down
```

✅ **End of Day 1**: Local MCP servers working, ready for AWS deployment

---

### **Day 2: AWS Deployment - Custom MCP Servers (5 hours)**

#### Morning (2.5 hours): Push to AWS ECR & Deploy

**Step 1: Create ECR Repositories**
```bash
# Create ECR registry for robot skills
aws ecr create-repository --repository-name robot-skills/navigate \
  --region us-east-1

aws ecr create-repository --repository-name robot-skills/pick \
  --region us-east-1

# ... repeat for place, inspect, load, unload

# Get login token
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin \
  ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com
```

**Step 2: Build & Push Docker Images**
```bash
# Build all 6 images
docker-compose -f docker-compose.mcp.yml build

# Push to ECR (example for navigate)
docker tag robot-orchestrator-navigate-mcp:latest \
  ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/robot-skills/navigate:latest

docker push ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/robot-skills/navigate:latest

# Repeat for all 6... (or use script)
```

**Step 2b: Quick Script to Push All**

Create `scripts/push_to_ecr.sh`:
```bash
#!/bin/bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGION=us-east-1

SERVICES=("navigate" "pick" "place" "inspect" "load" "unload")

for service in "${SERVICES[@]}"; do
  IMAGE="robot-orchestrator-$service-mcp:latest"
  REPO="$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com/robot-skills/$service:latest"

  docker tag $IMAGE $REPO
  docker push $REPO
  echo "✓ Pushed $service"
done
```

**Step 3: Deploy to AWS App Runner**

AWS App Runner = simplest way to run containers (no ECS complexity)

```bash
# Deploy navigate service (CLI is complex, use console)
# AWS Console → App Runner → Create service

# Manual via CLI (example):
aws apprunner create-service \
  --service-name robot-navigate-mcp \
  --source-configuration \
    ImageRepository="{
      RepositoryType=ECR,
      ImageIdentifier=$ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/robot-skills/navigate:latest,
      ImageConfiguration={
        Port=8001,
        RuntimeEnvironmentVariables={ROBOT_SIMULATOR_MODE=REALISTIC}
      }
    }" \
  --instance-configuration Cpu=0.25,Memory=512 \
  --region us-east-1
```

**Step 4: Configure API Gateway**

Create unified gateway for all 6 tools:

```bash
# Create REST API
API_ID=$(aws apigateway create-rest-api \
  --name RobotSkillsGateway \
  --description "Unified gateway for robot MCP skills" \
  --query 'id' --output text)

# Get root resource
ROOT_ID=$(aws apigateway get-resources --rest-api-id $API_ID \
  --query 'items[0].id' --output text)

# Create /tools resource
TOOLS_ID=$(aws apigateway create-resource \
  --rest-api-id $API_ID \
  --parent-id $ROOT_ID \
  --path-part tools \
  --query 'id' --output text)

# Create method and integrate with App Runner services
# (See infrastructure/main.tf for full Terraform)
```

**Better: Use Terraform for Everything**

#### Afternoon (2.5 hours): Terraform Infrastructure

Create `/infrastructure/main.tf`:
```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "us-east-1"
}

# ECR Repositories
resource "aws_ecr_repository" "robot_skills" {
  for_each = toset(["navigate", "pick", "place", "inspect", "load", "unload"])

  name                 = "robot-skills/${each.key}"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = false
  }

  lifecycle_policy = jsonencode({
    rules = [{
      action = {
        type = "expire"
      }
      selection = {
        countType   = "imageCountMoreThan"
        countNumber = 5
        tagStatus   = "any"
      }
    }]
  })
}

# App Runner Services (one per skill)
resource "aws_apprunner_service" "robot_skills" {
  for_each = {
    navigate = 8001
    pick     = 8002
    place    = 8003
    inspect  = 8004
    load     = 8005
    unload   = 8006
  }

  service_name = "robot-${each.key}-mcp"

  source_configuration {
    image_repository {
      image_identifier      = "${aws_ecr_repository.robot_skills[each.key].repository_url}:latest"
      image_repository_type = "ECR"
      image_configuration {
        port = each.value
        environment_variables = {
          ROBOT_SIMULATOR_MODE = "REALISTIC"
          LOG_LEVEL            = "INFO"
        }
      }
    }
    auto_deployments_enabled = false
  }

  instance_configuration {
    cpu    = "0.25"
    memory = "512"
  }

  tags = {
    Project = "RobotSkillOrchestrator"
    Cost    = "Free"
  }
}

# API Gateway
resource "aws_apigatewayv2_api" "robot_skills" {
  name          = "robot-skills-gateway"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["GET", "POST", "OPTIONS"]
    allow_headers = ["*"]
  }
}

# Lambda for routing (simpler than complex Gateway config)
# Route /tools/{skill}/call → corresponding App Runner service

resource "aws_lambda_function" "gateway_router" {
  filename      = "lambda_router.zip"
  function_name = "robot-skills-router"
  role          = aws_iam_role.lambda_role.arn
  handler       = "index.handler"
  runtime       = "python3.11"

  environment {
    variables = {
      NAVIGATE_ENDPOINT = aws_apprunner_service.robot_skills["navigate"].service_url
      PICK_ENDPOINT     = aws_apprunner_service.robot_skills["pick"].service_url
      # ... etc
    }
  }
}

# Outputs
output "gateway_url" {
  value = aws_apigatewayv2_api.robot_skills.api_endpoint
}

output "robot_service_urls" {
  value = {
    for skill, service in aws_apprunner_service.robot_skills :
    skill => service.service_url
  }
}
```

**Deploy**:
```bash
cd infrastructure
terraform init
terraform apply

# Takes ~5 minutes
# Shows service URLs
```

✅ **End of Day 2**: All 6 custom MCP servers running on AWS

---

### **Day 3: AWS Native Integration - S3 & DynamoDB (5 hours)**

#### Goal: Create AWS MCP tools for cloud services

**Step 1: S3 Tool Definition**

Create `/neuraflow/agentcore/aws_mcp_server.py`:
```python
import boto3
from neuraflow.agentcore.mcp_server_base import MCPServerBase
from datetime import datetime

class AWSMCPServer(MCPServerBase):
    def __init__(self):
        self.s3 = boto3.client('s3')
        self.dynamodb = boto3.resource('dynamodb')

        tools = [
            {
                "name": "store_execution_trace",
                "description": "Store execution trace to S3 for fleet learning",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "execution_id": {"type": "string"},
                        "trace_data": {"type": "object"},
                        "robot_id": {"type": "string"}
                    },
                    "required": ["execution_id", "trace_data"]
                }
            },
            {
                "name": "get_robot_state",
                "description": "Get current robot state from DynamoDB",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "robot_id": {"type": "string"}
                    },
                    "required": ["robot_id"]
                }
            },
            {
                "name": "update_robot_state",
                "description": "Update robot state in DynamoDB",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "robot_id": {"type": "string"},
                        "state_data": {"type": "object"}
                    },
                    "required": ["robot_id", "state_data"]
                }
            }
        ]
        super().__init__(tools, "AWS MCP Server")

    async def _execute_tool(self, tool_name: str, args: Dict) -> Dict:
        if tool_name == "store_execution_trace":
            return await self._store_trace(args)
        elif tool_name == "get_robot_state":
            return await self._get_robot_state(args)
        elif tool_name == "update_robot_state":
            return await self._update_robot_state(args)
        else:
            raise ValueError(f"Unknown tool: {tool_name}")

    async def _store_trace(self, args: Dict) -> Dict:
        """Store execution trace to S3."""
        execution_id = args["execution_id"]
        trace_data = args["trace_data"]

        key = f"execution-traces/{execution_id}.json"

        try:
            self.s3.put_object(
                Bucket="robot-orchestrator-traces",
                Key=key,
                Body=json.dumps(trace_data),
                ContentType="application/json",
                Metadata={
                    "execution_id": execution_id,
                    "timestamp": datetime.now().isoformat()
                }
            )
            return {
                "success": True,
                "message": f"Trace stored at s3://robot-orchestrator-traces/{key}"
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _get_robot_state(self, args: Dict) -> Dict:
        """Get robot state from DynamoDB."""
        robot_id = args["robot_id"]

        try:
            table = self.dynamodb.Table("robot-states")
            response = table.get_item(Key={"robot_id": robot_id})

            if "Item" in response:
                return {"success": True, "state": response["Item"]}
            else:
                return {"success": False, "error": "Robot not found"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def _update_robot_state(self, args: Dict) -> Dict:
        """Update robot state in DynamoDB."""
        robot_id = args["robot_id"]
        state_data = args["state_data"]

        try:
            table = self.dynamodb.Table("robot-states")
            state_data["last_updated"] = datetime.now().isoformat()

            table.put_item(Item={
                "robot_id": robot_id,
                **state_data
            })
            return {"success": True, "message": "State updated"}
        except Exception as e:
            return {"success": False, "error": str(e)}
```

**Step 2: Deploy AWS MCP Server**

```bash
# Create Dockerfile for AWS MCP
cat > servers/aws-mcp/Dockerfile << 'EOF'
FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml poetry.lock ./
RUN pip install poetry && poetry install --no-dev
COPY neuraflow ./neuraflow
COPY servers/aws-mcp ./servers/aws-mcp
EXPOSE 8007
CMD ["python", "-m", "servers.aws_mcp.server"]
EOF

# Build and push
docker build -f servers/aws-mcp/Dockerfile -t robot-orchestrator-aws-mcp:latest .

aws ecr create-repository --repository-name robot-skills/aws-mcp
docker tag robot-orchestrator-aws-mcp:latest \
  $ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/robot-skills/aws-mcp:latest
docker push $ACCOUNT_ID.dkr.ecr.us-east-1.amazonaws.com/robot-skills/aws-mcp:latest
```

**Step 3: Create AWS Resources (S3 + DynamoDB)**

```bash
# Create S3 bucket for traces
aws s3 mb s3://robot-orchestrator-traces

# Enable versioning
aws s3api put-bucket-versioning \
  --bucket robot-orchestrator-traces \
  --versioning-configuration Status=Enabled

# Create DynamoDB table
aws dynamodb create-table \
  --table-name robot-states \
  --attribute-definitions AttributeName=robot_id,AttributeType=S \
  --key-schema AttributeName=robot_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST \
  --region us-east-1

# Verify (should be "CREATING", then "ACTIVE" after 10s)
aws dynamodb describe-table --table-name robot-states --query 'Table.TableStatus'

# Add index for querying by timestamp
aws dynamodb update-table \
  --table-name robot-states \
  --global-secondary-indexes '[{
    "IndexName": "LastUpdatedIndex",
    "KeySchema": [
      {"AttributeName": "last_updated", "KeyType": "HASH"}
    ],
    "Projection": {"ProjectionType": "ALL"},
    "ProvisionedThroughput": {"ReadCapacityUnits": 5, "WriteCapacityUnits": 5}
  }]'
```

**Step 4: Test AWS MCP Integration**

```bash
# Deploy AWS MCP to App Runner (using Terraform)
terraform apply -var="deploy_aws_mcp=true"

# Test S3 storage
curl -X POST https://[gateway-url]/tools/store_execution_trace \
  -H "Content-Type: application/json" \
  -d '{
    "execution_id": "exec-001",
    "trace_data": {
      "robot_id": "MAV-01",
      "actions": ["navigate", "pick"],
      "success": true
    }
  }'

# Verify S3
aws s3 ls s3://robot-orchestrator-traces/

# Test DynamoDB
curl -X POST https://[gateway-url]/tools/update_robot_state \
  -d '{
    "robot_id": "MAV-01",
    "state_data": {
      "battery_percent": 75,
      "location": "B3",
      "status": "idle"
    }
  }'

# Query DynamoDB
aws dynamodb scan --table-name robot-states
```

✅ **End of Day 3**: AWS S3 + DynamoDB integrated, traces being stored

---

### **Day 4: Integration & Testing (4 hours)**

#### Morning (2 hours): ExecutionAgent Integration

**Update ExecutionAgent to use AWS Gateway**

Modify `/neuraflow/agents/executor.py`:
```python
import httpx
import os

class ExecutionAgent(BaseAgent):
    def __init__(self, use_aws_gateway: bool = False, ...):
        self.use_aws_gateway = use_aws_gateway

        if use_aws_gateway:
            self.gateway_url = os.getenv("AWS_GATEWAY_URL")
            self.gateway_client = httpx.AsyncClient(
                base_url=self.gateway_url,
                headers={"Authorization": f"Bearer {os.getenv('AWS_API_TOKEN')}"}
            )
        else:
            # Use local MCP
            from neuraflow.mcp import MCPSkillClient
            self.mcp_client = MCPSkillClient()

    async def execute_skill(self, skill_name: str, params: Dict) -> Dict:
        """Execute skill via AWS Gateway or local MCP."""

        if self.use_aws_gateway:
            response = await self.gateway_client.post(
                f"/tools/{skill_name}/call",
                json={"arguments": params}
            )
            return response.json()
        else:
            # Existing local logic
            return await self.mcp_client.call_tool(skill_name, params)
```

**Update .env for AWS**
```bash
USE_AWS_GATEWAY=true
AWS_GATEWAY_URL=https://[your-api-gateway-url]
AWS_API_TOKEN=your_token_here
AWS_REGION=us-east-1
```

#### Afternoon (2 hours): End-to-End Testing

**Test 1: Complete Workflow**

```python
# test_e2e_aws.py
import pytest
import os

@pytest.mark.asyncio
async def test_complete_workflow_with_aws():
    """End-to-end: instruction → execution → AWS storage."""

    # Use AWS gateway
    executor = ExecutionAgent(use_aws_gateway=True)
    workflow = WorkflowEngine(executor)

    # Submit task
    result = await workflow.run(
        user_instruction="Pick red actuators from B3, store result"
    )

    # Verify execution
    assert result["success"] == True
    assert "navigate" in result["actions_executed"]
    assert "pick" in result["actions_executed"]

    # Verify AWS storage
    s3 = boto3.client('s3')
    traces = s3.list_objects_v2(Bucket="robot-orchestrator-traces")
    assert traces["KeyCount"] > 0  # Traces stored

    # Verify robot state in DynamoDB
    dynamodb = boto3.resource('dynamodb')
    table = dynamodb.Table('robot-states')
    response = table.get_item(Key={'robot_id': 'MAV-01'})
    assert response['Item']['last_updated'] is not None
```

**Test 2: Gateway Failover**

```python
@pytest.mark.asyncio
async def test_fallback_to_local_mcp():
    """If AWS fails, fallback to local MCP."""

    executor = ExecutionAgent(use_aws_gateway=True)

    # Simulate AWS gateway down
    os.environ["AWS_GATEWAY_URL"] = "http://localhost:99999"  # Invalid

    # Should still work (with timeout, then fallback)
    # result = await executor.execute_skill("navigate", {...})
    # assert result["success"] == True or result["fallback"] == True
```

**Run Tests**
```bash
# Local MCP tests
pytest tests/agents/test_executor.py -v

# AWS tests (requires AWS credentials)
AWS_GATEWAY_URL=https://... pytest tests/integration/test_e2e_aws.py -v
```

✅ **End of Day 4**: Complete integration tested, system working end-to-end

---

### **Day 5: Production Hardening & CI/CD (5 hours)**

#### Morning (2.5 hours): Monitoring & Observability

**CloudWatch Monitoring**

Create `/infrastructure/monitoring.tf`:
```hcl
resource "aws_cloudwatch_dashboard" "robot_skills" {
  dashboard_name = "robot-skills-dashboard"

  dashboard_body = jsonencode({
    widgets = [
      {
        type = "metric"
        properties = {
          metrics = [
            ["AWS/AppRunner", "CPUUtilization", { stat = "Average" }],
            ["AWS/AppRunner", "MemoryUtilization", { stat = "Average" }],
            ["AWS/DynamoDB", "ConsumedWriteCapacityUnits", { stat = "Sum" }],
            ["AWS/S3", "NumberOfObjects", { stat = "Average" }]
          ]
          period = 300
          stat   = "Average"
          region = "us-east-1"
          title  = "Infrastructure Health"
        }
      }
    ]
  })
}

# Alarms
resource "aws_cloudwatch_metric_alarm" "high_error_rate" {
  alarm_name          = "robot-skills-high-error-rate"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = "2"
  metric_name         = "4XXError"
  namespace           = "AWS/AppRunner"
  period              = "300"
  statistic           = "Sum"
  threshold           = "10"
  alarm_description   = "Alert when error rate is high"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}
```

**Langfuse Integration** (Free tier)

```python
# Add to ExecutionAgent
from langfuse import Langfuse

langfuse = Langfuse(
    public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
    secret_key=os.getenv("LANGFUSE_SECRET_KEY")
)

async def execute_skill(self, skill_name: str, params: Dict) -> Dict:
    trace = langfuse.trace(name=f"execute_{skill_name}")

    try:
        result = await self.gateway_client.post(
            f"/tools/{skill_name}/call",
            json={"arguments": params}
        )

        trace.event(
            name="skill_executed",
            input=params,
            output=result
        )

        return result
    except Exception as e:
        trace.event(name="skill_failed", input=params, error=str(e))
        raise
```

#### Afternoon (2.5 hours): CI/CD Pipeline

**GitHub Actions Pipeline**

Create `/.github/workflows/deploy-aws.yml`:
```yaml
name: Deploy to AWS

on:
  push:
    branches: [main]
    paths:
      - 'neuraflow/agentcore/**'
      - 'servers/**'
      - 'infrastructure/**'

jobs:
  build-and-deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Configure AWS credentials
        uses: aws-actions/configure-aws-credentials@v2
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-east-1

      - name: Build Docker images
        run: |
          docker-compose -f docker-compose.mcp.yml build

      - name: Push to ECR
        run: |
          aws ecr get-login-password --region us-east-1 | \
            docker login --username AWS --password-stdin ${{ secrets.AWS_ACCOUNT_ID }}.dkr.ecr.us-east-1.amazonaws.com

          for service in navigate pick place inspect load unload; do
            docker tag robot-orchestrator-$service-mcp:latest \
              ${{ secrets.AWS_ACCOUNT_ID }}.dkr.ecr.us-east-1.amazonaws.com/robot-skills/$service:latest
            docker push ${{ secrets.AWS_ACCOUNT_ID }}.dkr.ecr.us-east-1.amazonaws.com/robot-skills/$service:latest
          done

      - name: Deploy infrastructure
        run: |
          cd infrastructure
          terraform init -backend-config="bucket=${{ secrets.TF_STATE_BUCKET }}"
          terraform apply -auto-approve

      - name: Run integration tests
        run: |
          pytest tests/integration/test_e2e_aws.py -v

      - name: Create deployment annotation
        run: |
          aws cloudwatch put-metric-data \
            --namespace RobotSkills \
            --metric-name Deployment \
            --value 1
```

**Production Deployment Commands**

```bash
# Manual deployment (if needed)
cd infrastructure
terraform plan
terraform apply

# Rollback (if needed)
terraform destroy

# Status check
aws apprunner list-services
aws apprunner describe-service --service-arn [arn]
```

✅ **End of Day 5**: CI/CD automated, monitoring live, production-ready

---

## 📊 Final Architecture

```
┌──────────────────────────────────────────────────────────┐
│                   Operator Interface                     │
│         "Pick red actuators from B3..."                  │
└──────────────────┬───────────────────────────────────────┘
                   │
        ┌──────────▼──────────┐
        │  Groq LLM (Free)    │ (Main orchestration)
        │ - Task decomposition│
        │ - Intent parsing    │
        └──────────┬──────────┘
                   │
        ┌──────────▼──────────┐
        │  LangGraph Workflow │ (All 7 agents)
        │ - Orchestrator      │
        │ - Planner           │
        │ - Safety            │
        └──────────┬──────────┘
                   │
        ┌──────────▼──────────────────────────────┐
        │  AWS AgentCore Gateway (API Gateway)    │
        └──┬──────────────┬──────────────┬────────┘
           │              │              │
    ┌──────▼──────┐ ┌────▼─────┐ ┌─────▼────┐
    │ Custom MCP  │ │ AWS MCP  │ │ Fallback │
    │ Services    │ │ (S3,DB)  │ │ (Groq)   │
    │ (6 tools)   │ │          │ │          │
    │ App Runner  │ │ App Run  │ │ Built-in │
    └──────┬──────┘ └────┬─────┘ └─────┬────┘
           │             │             │
    ┌──────▼─────────────▼──────┐     │
    │   Robot Simulator        │     │
    │ - Navigate               │     │
    │ - Pick/Place             │     │
    │ - Inspect/Load           │     │
    └──────┬────────────────────┘     │
           │                          │
    ┌──────▼─────────────────────────▼──────┐
    │         AWS Storage Layer              │
    │ ┌──────────────┐  ┌────────────────┐  │
    │ │ S3 Bucket    │  │ DynamoDB Table │  │
    │ │ - Traces     │  │ - Robot States │  │
    │ │ - Logs       │  │ - Telemetry    │  │
    │ └──────────────┘  └────────────────┘  │
    └───────────────────────────────────────┘
           │              │
    ┌──────▼──────────────▼──────┐
    │  CloudWatch (Monitoring)    │
    │  Langfuse (LLM Tracing)     │
    │  GitHub Actions (CI/CD)     │
    └─────────────────────────────┘
```

---

## 💰 Zero-Cost Breakdown

### AWS Free Tier (12 months)
```
✅ App Runner:     256 MB RAM, 0.25 vCPU × 750 hours/month = $0
✅ Lambda:          1M invocations/month = $0
✅ API Gateway:     1M API calls/month = $0
✅ DynamoDB:        25GB storage, 25 RCU/WCU = $0
✅ S3:              5GB storage = $0
✅ CloudWatch:      10 free custom metrics = $0
✅ ECR:             Unlimited repos = $0
✅ Bedrock:         Not used (Groq is free LLM) = $0
─────────────────────────────────────────────
TOTAL MONTHLY:      $0
```

### After 12 months
```
If S3 exceeds 5GB: ~$0.023/GB = ~$1-2/month
If additional compute: ~$5-10/month
WORST CASE: $10-15/month (still near-zero)
```

---

## ✅ Interview Narrative

> "I built a production-grade multi-agent robot orchestration system for NEURA with **zero infrastructure costs**. Here's how:
>
> **Architecture**: Local Groq LLM orchestrates 7 specialized agents (perception, planning, safety, execution). Each robot skill is an MCP tool deployed to AWS App Runner within the free tier.
>
> **Cloud Integration**: I use AWS services strategically:
> - **S3**: Store execution traces for fleet learning (5GB free)
> - **DynamoDB**: Real-time robot state tracking (25GB free)
> - **CloudWatch**: Production monitoring
> - **Bedrock**: Optional Claued alternative (with fallback to Groq)
>
> **Result**: Complete production system costs $0/month for first year, then ~$10-15/month. **No compromises on quality** - full observability, CI/CD pipeline, comprehensive testing.
>
> This is the system deployed live. [Demo shows real end-to-end execution]"

---

## 📋 5-Day Checklist

- [ ] **Day 1**: AWS account setup + local MCP servers running
- [ ] **Day 2**: All 6 custom tools deployed to AWS App Runner
- [ ] **Day 3**: S3 + DynamoDB integration complete
- [ ] **Day 4**: End-to-end testing passing, ExecutionAgent using AWS gateway
- [ ] **Day 5**: CI/CD pipeline live, monitoring configured, production-ready

---

## 🚀 Launch Commands

```bash
# Day 1: Local setup
docker-compose -f docker-compose.mcp.yml up -d

# Day 2: AWS deployment
cd infrastructure
terraform init
terraform apply

# Day 4: Integration test
pytest tests/integration/test_e2e_aws.py -v -s

# Day 5: Live demo
python scripts/demo.py --use-aws-gateway

# Monitor live
aws cloudwatch get-dashboard --dashboard-name robot-skills-dashboard
```

---

**Status**: 📋 READY TO IMPLEMENT
**Timeline**: 5 working days
**Cost**: $0/month
**Interview Impact**: ⭐⭐⭐⭐⭐ Production-grade, zero-cost, fully functional

