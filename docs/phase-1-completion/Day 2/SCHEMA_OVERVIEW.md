# Day 2: Database Schema Overview

## Database Architecture

### System: PostgreSQL 15 with pgvector Extension
- **Purpose**: Vector-enabled relational database for skill registry and execution traces
- **Deployment**: Docker container with custom Dockerfile for pgvector support
- **Extension**: pgvector (v0.5.1) for 384-dimensional vector embeddings

---

## Complete Table Structure

### 1. SKILL REGISTRY (3 tables)

#### `skills`
```sql
Columns:
  - skill_id (PK, String 255)
  - skill_version (String 50)
  - skill_name (String 255)
  - description (String 2000)
  - category (String 100, indexed)
  - semantic_tags (String Array)
  - input_schema (JSONB) - JSON schema for inputs
  - output_schema (JSONB) - JSON schema for outputs
  - constraints (JSONB) - Preconditions, timeout, retries
  - failure_modes (JSONB) - Known failures + recovery strategies
  - performance_profile (JSONB) - Duration, energy, CPU metrics
  - safety_metadata (JSONB) - ISO compliance, approval requirements
  - capability_mapping (JSONB) - Robot type mappings
  - created_at (DateTime, indexed)
  - updated_at (DateTime)
  - deprecated_at (DateTime, nullable)
  - is_active (Boolean, indexed)

Indexes:
  - idx_skill_category
  - idx_skill_tags
  - idx_skill_active
  - idx_skill_created_at
```

#### `skill_embeddings`
```sql
Columns:
  - skill_id (PK, FK → skills, String 255)
  - description_vector (Vector 384) - Skill description embedding
  - semantic_vector (Vector 384) - Semantic meaning embedding
  - capability_vector (Vector 384) - Capability space embedding
  - embedding_model (String 100) - Model used (e.g., "all-MiniLM-L6-v2")
  - embedding_version (String 50) - Version of embeddings
  - created_at (DateTime, indexed)

Indexes:
  - idx_embedding_created
```

#### `robot_capabilities`
```sql
Columns:
  - robot_type (PK, String 100)
  - skill_id (PK, FK → skills, String 255)
  - gripper_types (String Array) - [parallel_jaw, suction, magnetic]
  - max_payload_kg (Numeric 10,2)
  - precision_mm (Numeric 10,2)
  - speed_profile (String 50)
  - min_robot_version (String 50)
  - created_at (DateTime, indexed)

Indexes:
  - idx_robot_type
  - idx_robot_skill (compound on robot_type, skill_id)
```

---

### 2. TASK MANAGEMENT (3 tables)

#### `task_states`
```sql
Columns:
  - task_id (PK, String 255)
  - operator_id (String 255, indexed) - User who created task
  - user_instruction (String 2000) - Natural language request
  - context_input (JSONB) - Warehouse state, blocked aisles, etc.
  - parsed_intent (JSONB) - Structured goal decomposition
  - execution_plan (JSONB) - Full execution plan
  - safety_validation (JSONB) - Safety check results
  - status (String 50, indexed) - PENDING, PLANNING, READY, EXECUTING, COMPLETED, FAILED
  - current_step_index (Integer)
  - steps (JSONB, array) - Execution steps
  - current_context (JSONB) - Dynamic context during execution
  - feedback_messages (JSONB, array) - Progress updates
  - execution_trace (JSONB) - Trace ID and status
  - created_at (DateTime, indexed)
  - started_at (DateTime, nullable)
  - completed_at (DateTime, nullable)
  - updated_at (DateTime, indexed)
  - version (Integer) - Optimistic locking (conflict detection)

Indexes:
  - idx_task_status_operator (compound)
  - idx_task_created
  - idx_task_updated
```

#### `execution_plans`
```sql
Columns:
  - plan_id (PK, String 255)
  - task_id (FK → task_states, String 255, indexed)
  - steps (JSONB, array) - Ordered list of execution steps
  - dependencies (JSONB) - Step dependency DAG
  - estimated_duration_seconds (Integer)
  - estimated_energy_joules (Integer)
  - constraints (JSONB) - Applicable constraints
  - safety_checks_required (JSONB, array) - Pre-execution checks
  - created_at (DateTime)

Indexes:
  - idx_plan_task
```

#### `execution_steps`
```sql
Columns:
  - step_id (PK, String 255)
  - task_id (FK → task_states, String 255, indexed)
  - step_index (Integer)
  - skill_id (FK → skills, String 255, indexed)
  - robot_id (String 100, nullable)
  - inputs (JSONB) - Skill input parameters
  - status (String 50) - pending, executing, completed, failed, retrying
  - attempts (Integer) - Retry counter
  - max_retries (Integer)
  - start_time (DateTime, nullable)
  - end_time (DateTime, nullable)
  - execution_duration_seconds (Integer, nullable)
  - output (JSONB, nullable) - Skill execution result
  - error_details (JSONB, nullable) - Error information
  - approvals_needed (JSONB, array) - Pending approvals
  - approvals_received (JSONB, array) - Completed approvals
  - created_at (DateTime)

Indexes:
  - idx_step_task
  - idx_step_status
```

---

### 3. EXECUTION TRACING (4 tables)

#### `execution_traces`
```sql
Columns:
  - trace_id (PK, String 255)
  - task_id (String 255, indexed) - Associated task
  - robot_id (String 100, indexed)
  - operator_id (String 255) - User who created task
  - started_at (DateTime)
  - completed_at (DateTime, nullable)
  - duration_seconds (Integer, nullable)
  - steps (JSON, array) - Serialized execution steps
  - decisions (JSON, array) - Agent decision points
  - failures (JSON, array) - Recorded failures
  - replans (JSON, array) - Plan revisions during execution
  - robot_telemetry (JSON) - Battery, joint, force samples
  - perception_data (JSON) - Vision/sensor outputs
  - success (Boolean) - Task outcome
  - optimization_opportunities (JSON, array) - Improvements found
  - created_at (DateTime, indexed)

Indexes:
  - idx_trace_task
  - idx_trace_robot
  - idx_trace_success
  - idx_trace_created
```

#### `trace_embeddings`
```sql
Columns:
  - trace_id (PK, FK → execution_traces, String 255)
  - trace_vector (Vector 384) - Full execution trace embedding
  - context_vector (Vector 384) - Context/scenario embedding
  - skill_sequence_vector (Vector 384) - Sequence of skills embedding
  - embedding_model (String 100)
  - embedding_version (String 50)
  - created_at (DateTime, indexed)

Indexes:
  - idx_embedding_trace
```

#### `fleet_learnings`
```sql
Columns:
  - learning_id (PK, String 255)
  - learning_type (String 100, indexed) - failure_pattern, optimization, success_pattern
  - description (String 1000)
  - robot_type (String 100, indexed, nullable)
  - skill_id (String 255, indexed, nullable)
  - scenario_embedding (Vector 384, nullable) - Scenario context
  - occurrence_count (Integer)
  - last_observed_at (DateTime)
  - confidence (Integer) - 0-100 confidence score
  - recommended_action (String 1000) - Improvement action
  - implementation_status (String 50) - pending, implemented, rejected
  - created_at (DateTime, indexed)
  - updated_at (DateTime)

Indexes:
  - idx_learning_type
  - idx_learning_skill
  - idx_learning_confidence
```

#### `robot_telemetry`
```sql
Columns:
  - telemetry_id (PK, String 255)
  - trace_id (String 255, indexed)
  - robot_id (String 100, indexed)
  - start_time (DateTime)
  - end_time (DateTime, nullable)
  - battery_samples (JSON, array) - [(timestamp, percent), ...]
  - joint_samples (JSON, array) - Joint positions over time
  - force_samples (JSON, array) - Applied forces
  - collision_count (Integer)
  - emergency_stops (Integer)
  - warnings (JSON, array) - Recorded warnings
  - created_at (DateTime)

Indexes:
  - idx_telemetry_trace
  - idx_telemetry_robot
```

---

### 4. SAFETY CONSTRAINTS (7 tables)

#### `constraints` (Base)
```sql
Columns:
  - constraint_id (PK, String 255)
  - constraint_type (String 100, indexed) - SPATIAL, TEMPORAL, RESOURCE, PERMISSION, MECHANICAL, SAFETY, ENVIRONMENTAL
  - name (String 255)
  - description (String 1000)
  - severity (String 50, indexed) - CRITICAL, HIGH, MEDIUM, LOW
  - check_function (String 255) - Function name to validate constraint
  - parameters (JSON) - Constraint parameters
  - enforcement_mode (String 50) - hard (must fail) or soft (warn)
  - failure_action (String 50) - abort, pause, retry, escalate
  - applies_to (JSON, array) - Skill IDs or ["all"]
  - applies_at (String 50) - precondition, during_execution, postcondition
  - created_at (DateTime)

Indexes:
  - idx_constraint_type
  - idx_constraint_severity
```

#### `spatial_constraints`
```sql
Columns:
  - constraint_id (PK, FK → constraints, String 255)
  - min_distance_mm (Numeric 10,2, nullable)
  - max_distance_mm (Numeric 10,2, nullable)
  - reference_frame (String 50) - robot, facility, absolute
  - dynamic (String 255, nullable) - Does reference point move?
  - created_at (DateTime)
```

#### `temporal_constraints`
```sql
Columns:
  - constraint_id (PK, FK → constraints, String 255)
  - deadline_seconds (Integer, nullable)
  - min_duration_seconds (Integer, nullable)
  - max_duration_seconds (Integer, nullable)
  - created_at (DateTime)
```

#### `resource_constraints`
```sql
Columns:
  - constraint_id (PK, FK → constraints, String 255)
  - resource_type (String 100) - battery, gripper, memory
  - min_available (Numeric 10,2)
  - unit (String 50) - percent, joules, count
  - created_at (DateTime)
```

#### `permission_constraints`
```sql
Columns:
  - constraint_id (PK, FK → constraints, String 255)
  - required_roles (JSON, array) - [operator, supervisor]
  - requires_approval (String 255) - Approval type
  - approval_timeout_seconds (Integer)
  - created_at (DateTime)
```

#### `mechanical_constraints`
```sql
Columns:
  - constraint_id (PK, FK → constraints, String 255)
  - max_payload_kg (Numeric 10,2, nullable)
  - max_speed_mps (Numeric 10,2, nullable)
  - max_force_n (Numeric 10,2, nullable)
  - max_torque_nm (Numeric 10,2, nullable)
  - created_at (DateTime)
```

#### `safety_constraints`
```sql
Columns:
  - constraint_id (PK, FK → constraints, String 255)
  - min_human_distance_mm (Numeric 10,2, nullable) - ISO/TS 15066
  - iso_compliance (JSON, array) - [ISO/TS 15066, ISO 13849-1]
  - max_allowed_collisions (Integer) - Default: 0
  - fail_safe_mode (String 50) - stop, slow, manual_control
  - created_at (DateTime)
```

---

### 5. ROBOT MANAGEMENT (4 tables)

#### `robot_types`
```sql
Columns:
  - robot_type (PK, String 100)
  - max_payload_kg (Numeric 10,2)
  - max_speed_mps (Numeric 10,2)
  - max_force_n (Numeric 10,2, nullable)
  - max_torque_nm (Numeric 10,2, nullable)
  - height_mm (Integer, nullable)
  - width_mm (Integer, nullable)
  - length_mm (Integer, nullable)
  - weight_kg (Numeric 10,2, nullable)
  - battery_capacity_kwh (Numeric 5,2, nullable)
  - charger_type (String 100, nullable)
  - gripper_types (JSON, array) - [parallel_jaw, suction, magnetic]
  - dexterous (Boolean) - Has fine manipulation?
  - compatible_skills (JSON, array) - Supported skill IDs
  - iso_compliance (JSON, array) - [ISO/TS 15066, ISO 13849-1]
  - fail_safe_modes (JSON, array) - [stop, slow, manual_control]
  - created_at (DateTime)
  - updated_at (DateTime)

Indexes:
  - idx_robot_type_name
```

#### `robots`
```sql
Columns:
  - robot_id (PK, String 100)
  - robot_type (FK → robot_types, String 100, indexed)
  - name (String 255)
  - facility_id (String 100, indexed, nullable)
  - status (String 50, indexed) - idle, active, paused, charging, maintenance, offline, error
  - location (JSONB, nullable) - {x, y, z} or location_id
  - orientation (JSONB, nullable) - Quaternion or euler angles
  - battery_percent (Numeric 5,2, nullable)
  - battery_health_percent (Numeric 5,2, nullable)
  - assigned_task_id (String 255, indexed, nullable)
  - current_skill (String 255, nullable)
  - active_gripper (String 50, nullable)
  - gripper_force_percent (Numeric 5,2, nullable)
  - joint_positions (JSON, array, nullable)
  - tool_info (JSON, nullable)
  - ip_address (String 50, nullable)
  - last_heartbeat (DateTime, nullable)
  - is_connected (Boolean)
  - total_runtime_hours (Integer)
  - last_maintenance_at (DateTime, nullable)
  - maintenance_due_at (DateTime, nullable)
  - diagnostics (JSON, nullable) - {warnings, errors, checks}
  - telemetry_enabled (Boolean)
  - telemetry_topic (String 255, nullable)
  - created_at (DateTime, indexed)
  - updated_at (DateTime)

Indexes:
  - idx_robot_status_type (compound)
  - idx_robot_task
  - idx_robot_facility
  - idx_robot_heartbeat
```

#### `robot_states`
```sql
Columns:
  - state_id (PK, String 255)
  - robot_id (FK → robots, String 100, indexed)
  - trace_id (String 255, indexed, nullable)
  - timestamp (DateTime, indexed)
  - status (String 50)
  - location (JSONB)
  - battery_percent (Numeric 5,2)
  - velocity (JSON, nullable) - {x, y, z, angular}
  - acceleration (JSON, nullable)
  - joint_velocities (JSON, nullable)
  - joint_torques (JSON, nullable)
  - end_effector_force (JSON, nullable) - {fx, fy, fz}
  - end_effector_torque (JSON, nullable)
  - temperature_celsius (Numeric 5,2, nullable)
  - motor_currents (JSON, nullable) - Current per joint
  - error_codes (JSON, array)
  - warnings (JSON, array)
  - created_at (DateTime)

Indexes:
  - idx_state_robot_time (compound)
  - idx_state_trace
```

#### `robot_capability_status`
```sql
Columns:
  - robot_id (PK, FK → robots, String 100)
  - skill_id (PK, String 255)
  - is_available (Boolean)
  - reason_unavailable (String 500, nullable)
  - expected_duration_seconds (Integer, nullable)
  - estimated_success_rate (Numeric 3,2, nullable) - 0-1
  - last_executed_at (DateTime, nullable)
  - last_execution_success (Boolean, nullable)
  - last_execution_error (String 1000, nullable)
  - confidence_percent (Numeric 5,2) - Default: 100
  - created_at (DateTime)
  - updated_at (DateTime)

Indexes:
  - idx_capability_robot
  - idx_capability_skill
```

---

### 6. AUTHENTICATION & AUTHORIZATION (6 tables)

#### `users`
```sql
Columns:
  - user_id (PK, String 255)
  - username (String 255, unique, indexed)
  - email (String 255, unique, indexed)
  - full_name (String 255)
  - password_hash (String 255, nullable) - bcrypt
  - is_active (Boolean, indexed)
  - is_verified (Boolean)
  - role (String 50, indexed) - admin, supervisor, operator, viewer
  - facility_id (String 100, indexed, nullable)
  - department (String 100, nullable)
  - phone (String 20, nullable)
  - can_approve_tasks (Boolean)
  - can_modify_safety_constraints (Boolean)
  - can_view_all_robots (Boolean)
  - robot_ids_assigned (JSON, array) - Specific robots operator can command
  - last_login_at (DateTime, nullable)
  - last_activity_at (DateTime, nullable)
  - login_count (Integer)
  - created_at (DateTime, indexed)
  - updated_at (DateTime)
  - deleted_at (DateTime, nullable)

Indexes:
  - idx_user_email
  - idx_user_role
  - idx_user_facility
```

#### `sessions`
```sql
Columns:
  - session_id (PK, String 255)
  - user_id (FK → users, String 255, indexed)
  - access_token (String 1000, nullable)
  - refresh_token (String 1000, nullable)
  - ip_address (String 50, nullable)
  - user_agent (String 500, nullable)
  - device_info (JSON, nullable)
  - created_at (DateTime)
  - expires_at (DateTime)
  - last_activity (DateTime)
  - is_active (Boolean)

Indexes:
  - idx_session_user
  - idx_session_token
```

#### `permissions`
```sql
Columns:
  - permission_id (PK, String 255)
  - resource (String 100, indexed) - robot, task, skill, constraint
  - action (String 100, indexed) - read, write, delete, approve
  - description (String 500)
  - created_at (DateTime)

Indexes:
  - idx_permission_resource
  - idx_permission_action
```

#### `roles`
```sql
Columns:
  - role_id (PK, String 255)
  - role_name (String 100, unique, indexed)
  - description (String 500)
  - permission_ids (JSON, array) - Permission IDs for this role
  - is_system_role (Boolean) - System roles cannot be modified
  - created_at (DateTime)
  - updated_at (DateTime)

Indexes:
  - idx_role_name
```

#### `approvals`
```sql
Columns:
  - approval_id (PK, String 255)
  - task_id (String 255, indexed)
  - step_id (String 255, indexed, nullable)
  - request_type (String 50) - low_confidence, safety_exception, override
  - description (String 1000)
  - confidence_score (Integer, nullable) - 0-100
  - requested_by (String 255, nullable)
  - approver_id (FK → users, String 255, indexed, nullable)
  - approved (Boolean, nullable) - null=pending, true=approved, false=rejected
  - approval_reason (String 500, nullable)
  - requested_at (DateTime)
  - expires_at (DateTime)
  - responded_at (DateTime, nullable)

Indexes:
  - idx_approval_task
  - idx_approval_approver
  - idx_approval_status
```

#### `audit_logs`
```sql
Columns:
  - log_id (PK, String 255)
  - user_id (FK → users, String 255, indexed, nullable)
  - event_type (String 100, indexed) - task_created, task_approved, skill_executed, safety_violation
  - resource_type (String 100, indexed) - task, robot, skill, constraint
  - resource_id (String 255, indexed)
  - action (String 100) - create, update, delete, execute, approve
  - before_state (JSONB, nullable) - Previous state
  - after_state (JSONB, nullable) - New state
  - event_metadata (JSONB) - Additional context
  - success (Boolean)
  - error_message (String 1000, nullable)
  - timestamp (DateTime, indexed)
  - ip_address (String 50, nullable)
  - session_id (String 255, nullable)

Indexes:
  - idx_audit_user
  - idx_audit_event_type
  - idx_audit_resource (compound)
  - idx_audit_timestamp
```

---

## Summary Statistics

| Category | Count |
|----------|-------|
| **Tables** | 28 |
| **Columns** | 350+ |
| **JSONB Columns** | 40+ |
| **Vector Columns** | 8 (384-dim) |
| **Indexes** | 100+ |
| **Foreign Keys** | 12 |
| **Composite Indexes** | 15+ |
| **Unique Constraints** | 8 |

---

## Migration & Deployment

### Files
- `migrations/env.py` - Alembic environment
- `migrations/alembic.ini` - Alembic config
- `migrations/versions/6fe9ca2613b0_*.py` - Initial schema

### Commands
```bash
# Apply all migrations
alembic upgrade head

# Create new migration after model changes
alembic revision --autogenerate -m "Description"

# Check current version
alembic current

# Revert last migration
alembic downgrade -1
```

---

## Key Design Patterns

1. **Optimistic Locking**: `version` field in task_states
2. **Event Sourcing**: AuditLog tracks all changes
3. **Vector Embeddings**: Semantic search across entities
4. **Hierarchical Constraints**: Base + specialized tables
5. **JSONB Flexibility**: Semi-structured data for extensibility
6. **Comprehensive Indexing**: Performance optimization
7. **Referential Integrity**: Foreign keys with cascades
