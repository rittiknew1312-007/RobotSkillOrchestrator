"""
Local HTTP/SSE-compatible gateway for MCP skill smoke tests.

This is intentionally small: it mirrors the subset of the AgentCore Gateway
contract that MCPGatewayClient uses locally, then delegates tool execution to
the in-process RobotSkillsMCPServer.
"""

import argparse
from typing import Any, Dict

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

from neuraflow.mcp.server import create_mcp_server


class JsonRpcRequest(BaseModel):
    jsonrpc: str = "2.0"
    id: int | str | None = None
    method: str
    params: Dict[str, Any] = {}


def create_app() -> FastAPI:
    app = FastAPI(title="Local MCP Gateway")
    mcp_server = create_mcp_server(use_simulator=True)

    @app.get("/health")
    async def health() -> Dict[str, str]:
        return {"status": "healthy"}

    @app.post("/sse")
    async def sse(request: JsonRpcRequest) -> Dict[str, Any]:
        if request.method != "tools/call":
            return {
                "jsonrpc": "2.0",
                "id": request.id,
                "error": {"message": f"Unsupported method: {request.method}"},
            }

        params = request.params or {}
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        result = await mcp_server.call_tool(tool_name, arguments)

        if result.get("isError"):
            return {
                "jsonrpc": "2.0",
                "id": request.id,
                "error": {"message": result["content"][0]["text"]},
            }

        return {
            "jsonrpc": "2.0",
            "id": request.id,
            "result": result,
        }

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a local MCP gateway server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()

    uvicorn.run(create_app(), host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
