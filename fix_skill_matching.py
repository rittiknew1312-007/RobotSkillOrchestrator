#!/usr/bin/env python3
"""
Quick fix for skill matching issue.
The problem is in skill_discovery.py - it's not properly matching skills to steps.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Replace the skill matching method
skill_discovery_fix = '''
    def _match_skills_to_steps(
        self,
        execution_plan: List[Dict[str, Any]],
        available_skills: List[Dict[str, Any]]
    ) -> tuple[Dict[str, List[str]], Dict[str, float]]:
        """
        Match execution steps to available skills.
        """
        skill_matches: Dict[str, List[str]] = {}
        confidence_scores: Dict[str, float] = {}

        try:
            # Match each step to skills
            for i, step in enumerate(execution_plan):
                step_key = f"step_{i}"
                action = step.get("action", "").lower()
                
                # Direct skill mapping
                skill_map = {
                    "navigate": ["skill/navigate", "navigate-skill-001"],
                    "scan": ["skill/detect_objects"],
                    "pickup": ["skill/pick_object"],
                    "verify": ["skill/inspect_quality"]
                }
                
                matches = []
                confidence = 0.0
                
                # Find matching skills
                for skill in available_skills:
                    skill_name = skill.get("skill_name", skill.get("name", "")).lower()
                    skill_id = skill.get("skill_id", "")
                    
                    # Direct name match
                    if action in skill_name or skill_name in action:
                        matches.append(skill_id)
                        confidence = max(confidence, 0.9)
                    
                    # Check mapped skills
                    elif action in skill_map and skill_id in skill_map[action]:
                        matches.append(skill_id)
                        confidence = max(confidence, 0.8)
                
                # If no matches found, assign based on action type
                if not matches and action:
                    for skill in available_skills:
                        skill_name = skill.get("skill_name", skill.get("name", "")).lower()
                        if ("navigate" in skill_name and action == "navigate") or \\
                           ("pick" in skill_name and action in ["pickup", "pick"]) or \\
                           ("detect" in skill_name and action in ["scan", "detect"]) or \\
                           ("inspect" in skill_name and action in ["verify", "inspect"]):
                            matches.append(skill.get("skill_id", ""))
                            confidence = 0.7
                
                skill_matches[step_key] = matches
                confidence_scores[step_key] = confidence
                
            return skill_matches, confidence_scores
            
        except Exception as e:
            self.logger.error(f"Error matching skills to steps: {e}")
            return {}, {}
'''

# Read the current file
with open('neuraflow/agents/skill_discovery.py', 'r') as f:
    content = f.read()

# Find and replace the method
start_marker = "def _match_skills_to_steps("
end_marker = "return skill_matches, confidence_scores"

start_pos = content.find(start_marker)
if start_pos == -1:
    print("ERROR: Could not find _match_skills_to_steps method")
    sys.exit(1)

# Find the end of the method by looking for the return statement
temp_pos = start_pos
indent_level = None
end_pos = -1

lines = content[start_pos:].split('\n')
for i, line in enumerate(lines):
    if line.strip().startswith('return skill_matches, confidence_scores'):
        # Find the end of this line
        end_pos = start_pos + len('\n'.join(lines[:i+1]))
        break

if end_pos == -1:
    # Alternative: look for the end of the except block
    for i, line in enumerate(lines):
        if line.strip() == 'return {}, {}' and 'except' in '\n'.join(lines[max(0,i-5):i]):
            end_pos = start_pos + len('\n'.join(lines[:i+1]))
            break

if end_pos == -1:
    print("ERROR: Could not find end of _match_skills_to_steps method")
    sys.exit(1)

# Replace the method
new_content = content[:start_pos] + skill_discovery_fix.strip() + content[end_pos:]

# Write the fixed file
with open('neuraflow/agents/skill_discovery.py', 'w') as f:
    f.write(new_content)

print("✅ Fixed skill matching in skill_discovery.py")
print("🔄 The system should now properly match skills to execution steps")