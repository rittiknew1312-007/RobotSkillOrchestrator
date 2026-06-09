"""
MCP Tool Definitions for Robot Skills

Each tool follows the MCP standard with:
- name: Unique identifier
- description: Clear purpose
- input_schema: JSON Schema for parameters
- handler: Async function implementing the skill
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


# ============================================================================
# Navigation Tools
# ============================================================================

navigate_tool = {
    "name": "navigate",
    "description": """
    Navigate a mobile robot to a specific warehouse location.

    Supports:
    - Shelf locations (e.g., "B3", "A1")
    - Station names (e.g., "CNC-Cell-3", "Inspection-Station-1")
    - Coordinates (x, y)

    The robot will automatically:
    - Find optimal path avoiding obstacles
    - Reroute if aisles are blocked
    - Respect safety zones
    """,
    "input_schema": {
        "type": "object",
        "properties": {
            "robot_id": {
                "type": "string",
                "description": "ID of the mobile robot to navigate (e.g., MAV-01, LARA-02)"
            },
            "target_location": {
                "type": "string",
                "description": "Target location name or coordinates (e.g., 'B3', 'CNC-Cell-3')"
            },
            "path_strategy": {
                "type": "string",
                "enum": ["shortest", "safest", "energy_efficient"],
                "description": "Path optimization strategy",
                "default": "safest"
            },
            "avoid_aisles": {
                "type": "array",
                "items": {"type": "string"},
                "description": "List of aisles to avoid (e.g., ['A2', 'B1'])",
                "default": []
            },
            "max_speed_mps": {
                "type": "number",
                "description": "Maximum speed in meters per second",
                "minimum": 0.1,
                "maximum": 2.0,
                "default": 1.0
            }
        },
        "required": ["robot_id", "target_location"]
    }
}


# ============================================================================
# Manipulation Tools
# ============================================================================

pick_tool = {
    "name": "pick",
    "description": """
    Pick an object using a robot's gripper or suction system.

    Supports:
    - Specific object detection by color/type
    - Bin picking (multiple items)
    - Precise grasping with force control
    - Suction for flat objects

    Prerequisites:
    - Robot must be at the pick location
    - Object must be visible to robot camera
    """,
    "input_schema": {
        "type": "object",
        "properties": {
            "robot_id": {
                "type": "string",
                "description": "ID of the robot with gripper (e.g., MAiRA-01, 4NE1-02)"
            },
            "object_type": {
                "type": "string",
                "description": "Type of object to pick (e.g., 'actuator', 'housing', 'fastener')"
            },
            "object_color": {
                "type": "string",
                "description": "Color filter for object detection (e.g., 'red', 'blue')",
                "default": None
            },
            "pick_strategy": {
                "type": "string",
                "enum": ["grasp", "suction", "auto"],
                "description": "Picking method",
                "default": "auto"
            },
            "force_limit_n": {
                "type": "number",
                "description": "Maximum gripping force in Newtons",
                "minimum": 1,
                "maximum": 50,
                "default": 20
            },
            "vision_confidence_threshold": {
                "type": "number",
                "description": "Minimum confidence for object detection (0.0-1.0)",
                "minimum": 0.5,
                "maximum": 1.0,
                "default": 0.8
            }
        },
        "required": ["robot_id", "object_type"]
    }
}


place_tool = {
    "name": "place",
    "description": """
    Place a held object at a target location with precision.

    Supports:
    - Container placement (bins, pallets, trays)
    - Machine loading
    - Stacking with orientation control
    - Gentle release for fragile items
    """,
    "input_schema": {
        "type": "object",
        "properties": {
            "robot_id": {
                "type": "string",
                "description": "ID of the robot holding the object"
            },
            "target_location": {
                "type": "string",
                "description": "Where to place the object (e.g., 'pallet-1', 'bin-A3', 'CNC-chuck')"
            },
            "placement_orientation": {
                "type": "string",
                "enum": ["upright", "horizontal", "auto"],
                "description": "Object orientation when placed",
                "default": "auto"
            },
            "release_force_n": {
                "type": "number",
                "description": "Force when releasing object (Newtons)",
                "minimum": 0,
                "maximum": 10,
                "default": 2
            },
            "verify_placement": {
                "type": "boolean",
                "description": "Use vision to verify successful placement",
                "default": True
            }
        },
        "required": ["robot_id", "target_location"]
    }
}


# ============================================================================
# Inspection Tools
# ============================================================================

inspect_tool = {
    "name": "inspect",
    "description": """
    Perform quality inspection using robot vision system.

    Inspection types:
    - Label damage detection
    - Defect identification
    - Dimensional measurement
    - Color verification
    - Surface quality assessment

    Returns confidence scores and detailed findings.
    """,
    "input_schema": {
        "type": "object",
        "properties": {
            "robot_id": {
                "type": "string",
                "description": "ID of the robot with vision system (e.g., MAiRA-02, 4NE1-01)"
            },
            "object_id": {
                "type": "string",
                "description": "Identifier of object being inspected"
            },
            "inspection_type": {
                "type": "string",
                "enum": ["label_damage", "defect_detection", "dimensional", "color_check", "surface_quality"],
                "description": "Type of inspection to perform"
            },
            "inspection_standard": {
                "type": "string",
                "description": "Quality standard to check against (e.g., 'ISO-9001', 'Custom-Spec-A')",
                "default": None
            },
            "confidence_threshold": {
                "type": "number",
                "description": "Minimum confidence to pass inspection (0.0-1.0)",
                "minimum": 0.5,
                "maximum": 1.0,
                "default": 0.85
            },
            "capture_images": {
                "type": "boolean",
                "description": "Save inspection images for records",
                "default": True
            }
        },
        "required": ["robot_id", "object_id", "inspection_type"]
    }
}


# ============================================================================
# Machine Interaction Tools
# ============================================================================

load_machine_tool = {
    "name": "load_machine",
    "description": """
    Load a workpiece into a CNC machine, lathe, or other manufacturing equipment.

    Safety checks:
    - Verify machine is idle
    - Check door is open
    - Ensure chuck/fixture is ready
    - Verify safety interlocks

    Automatically:
    - Opens door if needed
    - Waits for machine ready signal
    - Positions workpiece precisely
    - Closes door after loading
    """,
    "input_schema": {
        "type": "object",
        "properties": {
            "robot_id": {
                "type": "string",
                "description": "ID of the robot performing loading"
            },
            "machine_id": {
                "type": "string",
                "description": "ID of the target machine (e.g., 'CNC-Cell-3', 'Lathe-1')"
            },
            "workpiece_id": {
                "type": "string",
                "description": "Identifier of the workpiece being loaded"
            },
            "fixture_type": {
                "type": "string",
                "enum": ["chuck", "vise", "pallet", "custom"],
                "description": "Machine fixturing method",
                "default": "chuck"
            },
            "wait_for_ready": {
                "type": "boolean",
                "description": "Wait for machine ready signal before loading",
                "default": True
            },
            "verify_load": {
                "type": "boolean",
                "description": "Use vision to verify successful loading",
                "default": True
            }
        },
        "required": ["robot_id", "machine_id", "workpiece_id"]
    }
}


unload_machine_tool = {
    "name": "unload_machine",
    "description": """
    Unload a finished workpiece from a manufacturing machine.

    Safety checks:
    - Verify machine cycle complete
    - Ensure spindle/tooling stopped
    - Check safe temperature
    - Verify door can be opened

    Handles:
    - Hot workpiece cooling wait
    - Chip/coolant removal
    - Careful extraction
    """,
    "input_schema": {
        "type": "object",
        "properties": {
            "robot_id": {
                "type": "string",
                "description": "ID of the robot performing unloading"
            },
            "machine_id": {
                "type": "string",
                "description": "ID of the source machine"
            },
            "target_location": {
                "type": "string",
                "description": "Where to place unloaded workpiece (e.g., 'outfeed-conveyor', 'bin-finished')"
            },
            "wait_for_cool": {
                "type": "boolean",
                "description": "Wait for workpiece to cool to safe temperature",
                "default": True
            },
            "max_temperature_c": {
                "type": "number",
                "description": "Maximum safe temperature in Celsius",
                "minimum": 20,
                "maximum": 200,
                "default": 60
            },
            "verify_unload": {
                "type": "boolean",
                "description": "Use vision to verify successful unloading",
                "default": True
            }
        },
        "required": ["robot_id", "machine_id", "target_location"]
    }
}


# ============================================================================
# Tool Registry
# ============================================================================

ALL_TOOLS = [
    navigate_tool,
    pick_tool,
    place_tool,
    inspect_tool,
    load_machine_tool,
    unload_machine_tool
]


def get_tool_by_name(name: str) -> Optional[Dict[str, Any]]:
    """Get tool definition by name."""
    for tool in ALL_TOOLS:
        if tool["name"] == name:
            return tool
    return None


def get_all_tool_names() -> list[str]:
    """Get list of all available tool names."""
    return [tool["name"] for tool in ALL_TOOLS]
