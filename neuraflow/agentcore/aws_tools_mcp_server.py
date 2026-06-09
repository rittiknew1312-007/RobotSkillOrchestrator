"""
MCP Server for AWS cloud operations (S3, DynamoDB).

Provides tools for:
- Storing execution traces to S3
- Getting/updating robot state in DynamoDB
"""

from fastmcp import FastMCP
import boto3
import json
from datetime import datetime
import os
import logging

logger = logging.getLogger(__name__)

mcp = FastMCP("aws-tools")

# Initialize AWS clients
s3_client = boto3.client('s3', region_name=os.getenv("AWS_REGION", "us-east-1"))
dynamodb = boto3.resource('dynamodb', region_name=os.getenv("AWS_REGION", "us-east-1"))

S3_TRACES_BUCKET = os.getenv("S3_TRACES_BUCKET", "robot-orchestrator-traces")
DYNAMODB_STATE_TABLE = os.getenv("DYNAMODB_STATE_TABLE", "robot-states")


@mcp.tool()
async def store_execution_trace(
    execution_id: str,
    trace_data: dict
) -> dict:
    """
    Store execution trace to S3 for fleet learning.

    Args:
        execution_id: Unique execution ID
        trace_data: Complete trace data including task, plan, results, duration

    Returns:
        dict with:
            - success: bool
            - s3_key: str (S3 object key)
            - bucket: str
    """
    logger.info(f"Tool called: store_execution_trace({execution_id})")

    try:
        # Add metadata
        trace_data["stored_at"] = datetime.now().isoformat()
        trace_data["execution_id"] = execution_id

        # Generate S3 key
        date_prefix = datetime.now().strftime("%Y/%m/%d")
        s3_key = f"execution-traces/{date_prefix}/{execution_id}.json"

        # Store to S3
        s3_client.put_object(
            Bucket=S3_TRACES_BUCKET,
            Key=s3_key,
            Body=json.dumps(trace_data, indent=2),
            ContentType="application/json",
            Metadata={
                "execution_id": execution_id,
                "timestamp": datetime.now().isoformat()
            }
        )

        logger.info(f"Stored trace to s3://{S3_TRACES_BUCKET}/{s3_key}")

        return {
            "success": True,
            "s3_key": s3_key,
            "bucket": S3_TRACES_BUCKET
        }

    except Exception as e:
        logger.error(f"Failed to store trace: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def get_robot_state(robot_id: str) -> dict:
    """
    Get current robot state from DynamoDB.

    Args:
        robot_id: Robot identifier (e.g., "MAV-01")

    Returns:
        dict with:
            - success: bool
            - robot_id: str
            - state: dict (battery, location, status, etc.)
    """
    logger.info(f"Tool called: get_robot_state({robot_id})")

    try:
        table = dynamodb.Table(DYNAMODB_STATE_TABLE)
        response = table.get_item(Key={"robot_id": robot_id})

        if "Item" in response:
            return {
                "success": True,
                "robot_id": robot_id,
                "state": dict(response["Item"])
            }
        else:
            return {
                "success": False,
                "error": f"Robot {robot_id} not found"
            }

    except Exception as e:
        logger.error(f"Failed to get robot state: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@mcp.tool()
async def update_robot_state(
    robot_id: str,
    state_data: dict
) -> dict:
    """
    Update robot state in DynamoDB.

    Args:
        robot_id: Robot identifier (e.g., "MAV-01")
        state_data: State updates (battery, location, status, gripper_state, etc.)

    Returns:
        dict with:
            - success: bool
            - robot_id: str
            - message: str
    """
    logger.info(f"Tool called: update_robot_state({robot_id})")

    try:
        table = dynamodb.Table(DYNAMODB_STATE_TABLE)

        # Add timestamp
        state_data["last_updated"] = datetime.now().isoformat()
        state_data["robot_id"] = robot_id

        # Update DynamoDB
        table.put_item(Item=state_data)

        logger.info(f"Updated state for {robot_id}")

        return {
            "success": True,
            "robot_id": robot_id,
            "message": "State updated successfully"
        }

    except Exception as e:
        logger.error(f"Failed to update robot state: {e}")
        return {
            "success": False,
            "error": str(e)
        }


if __name__ == "__main__":
    mcp.run(transport="sse", port=8007)
