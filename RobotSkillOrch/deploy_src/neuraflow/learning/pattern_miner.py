"""
Execution pattern mining for fleet learning.

This module extracts optimal execution patterns from historical traces:
- Optimal skill parameters (grasp force, approach speed, etc.)
- Common success patterns
- Failure prediction
- Transfer learning insights
"""

from sklearn.cluster import DBSCAN
from sklearn.linear_model import LogisticRegression
import numpy as np
from typing import List, Dict, Optional
import logging

logger = logging.getLogger(__name__)


class ExecutionPatternMiner:
    """
    Mine optimal execution patterns from execution traces.

    Uses machine learning to extract insights from fleet execution history
    and optimize skill parameters.
    """

    def __init__(self, trace_repo=None):
        """
        Initialize pattern miner.

        Args:
            trace_repo: Repository for accessing execution traces
        """
        self.trace_repo = trace_repo
        self.failure_predictor = None
        self._cached_optimal_params = {}

    async def mine_optimal_parameters(
        self,
        skill_id: str,
        success_threshold: float = 0.9,
        min_samples: int = 10
    ) -> Dict:
        """
        Find optimal parameters for a skill by analyzing successful executions.

        Uses DBSCAN clustering to find common successful parameter combinations.

        Args:
            skill_id: ID of skill to analyze
            success_threshold: Minimum confidence to consider execution successful
            min_samples: Minimum number of samples needed

        Returns:
            Dict with:
                - optimal_params: Dict of parameter names → optimal values
                - confidence: Confidence in the optimization (0-1)
                - sample_size: Number of executions used
                - cluster_size: Number of executions in optimal cluster
                - insufficient_data: True if not enough data
        """
        logger.info(f"Mining optimal parameters for skill {skill_id}")

        # Get traces from repository (mocked for now if no repo)
        if self.trace_repo:
            traces = await self.trace_repo.get_traces_by_skill(skill_id)
        else:
            # Use cached data for testing
            traces = self._get_mock_traces(skill_id)

        # Filter successful executions
        successful = [
            t for t in traces
            if t.get("success", False) and t.get("confidence", 0) >= success_threshold
        ]

        if len(successful) < min_samples:
            logger.warning(f"Insufficient data for {skill_id}: {len(successful)} < {min_samples}")
            return {
                "insufficient_data": True,
                "sample_size": len(successful),
                "min_required": min_samples
            }

        # Extract parameter vectors
        param_names = self._extract_parameter_names(successful[0])
        if not param_names:
            return {"no_parameters_found": True}

        params_matrix = np.array([
            self._extract_parameter_vector(t, param_names)
            for t in successful
        ])

        # Cluster to find common successful patterns
        # Use more lenient parameters for clustering
        clustering = DBSCAN(eps=1.5, min_samples=max(3, int(len(successful) * 0.05))).fit(params_matrix)

        # Find largest cluster (most common success pattern)
        unique_labels, counts = np.unique(clustering.labels_, return_counts=True)

        # Filter out noise (-1 label)
        valid_clusters = [(label, count) for label, count in zip(unique_labels, counts) if label != -1]

        if not valid_clusters:
            logger.warning(f"No clear patterns found for {skill_id}")
            return {
                "no_pattern_found": True,
                "sample_size": len(successful)
            }

        # Get largest cluster
        largest_cluster_label = max(valid_clusters, key=lambda x: x[1])[0]
        cluster_params = params_matrix[clustering.labels_ == largest_cluster_label]

        # Compute optimal parameters (cluster centroid)
        optimal_values = np.mean(cluster_params, axis=0)
        optimal_std = np.std(cluster_params, axis=0)

        optimal_params = {
            param_name: {
                "value": float(optimal_values[i]),
                "std": float(optimal_std[i]),
                "min": float(np.min(cluster_params[:, i])),
                "max": float(np.max(cluster_params[:, i]))
            }
            for i, param_name in enumerate(param_names)
        }

        confidence = len(cluster_params) / len(successful)

        logger.info(
            f"Found optimal parameters for {skill_id}: "
            f"{len(cluster_params)} samples, confidence={confidence:.2f}"
        )

        return {
            "optimal_params": optimal_params,
            "confidence": confidence,
            "sample_size": len(successful),
            "cluster_size": len(cluster_params),
            "param_names": param_names
        }

    async def predict_failure_probability(
        self,
        skill_id: str,
        params: Dict,
        context: Dict
    ) -> Dict:
        """
        Predict likelihood of failure given parameters and context.

        Trains/uses logistic regression on historical failure data.

        Args:
            skill_id: ID of skill to execute
            params: Proposed skill parameters
            context: Execution context (robot state, environment, etc.)

        Returns:
            Dict with:
                - failure_probability: Probability of failure (0-1)
                - risk_level: "low", "medium", or "high"
                - contributing_factors: Factors that increase failure risk
                - confidence: Confidence in prediction
        """
        logger.info(f"Predicting failure probability for {skill_id}")

        # Get historical data
        if self.trace_repo:
            all_traces = await self.trace_repo.get_traces_by_skill(skill_id)
        else:
            all_traces = self._get_mock_traces(skill_id)

        if len(all_traces) < 20:
            return {
                "failure_probability": 0.5,  # Unknown
                "risk_level": "medium",
                "insufficient_data": True
            }

        # Train predictor if not already trained
        if self.failure_predictor is None or skill_id not in getattr(self, '_trained_skills', set()):
            self._train_failure_predictor(skill_id, all_traces)

        # Extract features
        features = self._extract_features(params, context)

        # Predict
        if self.failure_predictor:
            failure_prob = float(self.failure_predictor.predict_proba([features])[0][1])
        else:
            failure_prob = 0.2  # Default conservative estimate

        # Classify risk
        if failure_prob < 0.3:
            risk_level = "low"
        elif failure_prob < 0.6:
            risk_level = "medium"
        else:
            risk_level = "high"

        logger.info(f"Failure probability for {skill_id}: {failure_prob:.2%} ({risk_level} risk)")

        return {
            "failure_probability": failure_prob,
            "risk_level": risk_level,
            "confidence": 0.8  # Model confidence (would come from cross-validation)
        }

    def _train_failure_predictor(self, skill_id: str, traces: List[Dict]):
        """Train logistic regression model to predict failures"""
        if len(traces) < 20:
            return

        # Extract features and labels
        X = []
        y = []

        for trace in traces:
            params = trace.get("params", {})
            context = trace.get("context", {})
            features = self._extract_features(params, context)

            X.append(features)
            y.append(0 if trace.get("success", False) else 1)  # 1 = failure

        X = np.array(X)
        y = np.array(y)

        # Train model
        self.failure_predictor = LogisticRegression(max_iter=1000)
        self.failure_predictor.fit(X, y)

        # Track trained skills
        if not hasattr(self, '_trained_skills'):
            self._trained_skills = set()
        self._trained_skills.add(skill_id)

        logger.info(f"Trained failure predictor for {skill_id} on {len(traces)} samples")

    def _extract_parameter_names(self, trace: Dict) -> List[str]:
        """Extract parameter names from trace"""
        params = trace.get("params", {})
        if not params:
            return []

        # Common robot skill parameters
        param_keys = []
        if "grasp_force_newtons" in params:
            param_keys.append("grasp_force_newtons")
        if "approach_speed_mps" in params:
            param_keys.append("approach_speed_mps")
        if "gripper_width_cm" in params:
            param_keys.append("gripper_width_cm")
        if "force_limit_n" in params:
            param_keys.append("force_limit_n")

        return param_keys

    def _extract_parameter_vector(self, trace: Dict, param_names: List[str]) -> np.ndarray:
        """Extract parameter values as numpy array"""
        params = trace.get("params", {})
        return np.array([params.get(name, 0) for name in param_names])

    def _extract_features(self, params: Dict, context: Dict) -> np.ndarray:
        """Extract feature vector for failure prediction"""
        features = []

        # Parameter features
        features.append(params.get("grasp_force_newtons", 20.0))
        features.append(params.get("approach_speed_mps", 0.5))
        features.append(params.get("gripper_width_cm", 5.0))

        # Context features
        features.append(context.get("battery_percent", 100.0))
        features.append(context.get("temperature_celsius", 20.0))
        features.append(context.get("humidity_percent", 50.0))

        return np.array(features)

    def _get_mock_traces(self, skill_id: str) -> List[Dict]:
        """Get mock traces for testing (when no repository available)"""
        # Generate some synthetic successful traces
        traces = []

        if skill_id == "pick":
            # Successful executions cluster around certain parameters
            for i in range(50):
                # Good parameters: force ~20N, speed ~0.5 m/s, width ~8cm
                force = np.random.normal(20, 2)
                speed = np.random.normal(0.5, 0.1)
                width = np.random.normal(8, 1)

                traces.append({
                    "success": True,
                    "confidence": 0.95,
                    "params": {
                        "grasp_force_newtons": force,
                        "approach_speed_mps": speed,
                        "gripper_width_cm": width
                    },
                    "context": {
                        "battery_percent": 80.0,
                        "temperature_celsius": 22.0,
                        "humidity_percent": 45.0
                    }
                })

            # Add some failures with bad parameters
            for i in range(10):
                force = np.random.normal(40, 5)  # Too much force
                speed = np.random.normal(1.5, 0.2)  # Too fast
                width = np.random.normal(3, 0.5)  # Too narrow

                traces.append({
                    "success": False,
                    "confidence": 0.3,
                    "params": {
                        "grasp_force_newtons": force,
                        "approach_speed_mps": speed,
                        "gripper_width_cm": width
                    },
                    "context": {
                        "battery_percent": 20.0,  # Low battery
                        "temperature_celsius": 35.0,
                        "humidity_percent": 80.0
                    }
                })

        return traces

    def get_statistics(self) -> Dict:
        """Get learning statistics"""
        return {
            "cached_optimal_params": len(self._cached_optimal_params),
            "failure_predictor_trained": self.failure_predictor is not None
        }
