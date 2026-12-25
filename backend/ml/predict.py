"""
Odyssey ML Prediction Module
Loads the trained XGBoost model and provides disease predictions from blood markers.
"""
import json
import os
import pickle
import numpy as np

class MLPredictor:
    """Loads the trained XGBoost model and predicts diseases from blood marker values."""
    
    def __init__(self):
        model_dir = os.path.join(os.path.dirname(__file__), "..", "ml_models")
        model_path = os.path.join(model_dir, "xgboost_disease_classifier.pkl")
        meta_path = os.path.join(model_dir, "model_metadata.json")
        
        self.model = None
        self.metadata = None
        self.feature_names = []
        self.label_to_disease = {}
        
        compact_path = os.path.join(model_dir, "xgboost_compact.npz")
        
        if (os.path.exists(compact_path) or os.path.exists(model_path)) and os.path.exists(meta_path):
            if os.path.exists(compact_path):
                # Same trees, ~10x less memory (see ml/compact_model.py)
                from ml.compact_model import CompactModel
                self.model = CompactModel(compact_path)
            else:
                with open(model_path, "rb") as f:
                    self.model = pickle.load(f)
            with open(meta_path, "r", encoding="utf-8") as f:
                self.metadata = json.load(f)
            
            self.feature_names = self.metadata.get("feature_names", [])
            # JSON keys are strings, convert to int
            self.label_to_disease = {
                int(k): v for k, v in self.metadata.get("label_to_disease", {}).items()
            }
            print(f"[ML] XGBoost model loaded: {self.metadata.get('num_classes', 0)} classes, "
                  f"accuracy: {self.metadata.get('validation_accuracy', 0)*100:.1f}%")
        else:
            print("[ML] No trained model found. Run ml/train.py first.")
    
    def predict(self, blood_markers: dict, top_n: int = 5) -> list:
        """
        Predict diseases from blood marker values.
        
        Args:
            blood_markers: dict of {marker_name: numeric_value}
            top_n: number of top predictions to return
            
        Returns:
            list of {"disease": str, "ml_score": float, "rank": int}
        """
        if self.model is None:
            return []
        
        # Build feature vector
        features = np.zeros(len(self.feature_names))
        markers_used = 0
        
        for marker, value in blood_markers.items():
            marker_lower = marker.lower().replace(" ", "_")
            if marker_lower in self.feature_names:
                idx = self.feature_names.index(marker_lower)
                try:
                    features[idx] = float(value)
                    markers_used += 1
                except (ValueError, TypeError):
                    pass
        
        if markers_used == 0:
            return []
        
        # Predict probabilities
        proba = self.model.predict_proba(features.reshape(1, -1))[0]
        
        # Get top N predictions (excluding "Healthy" class if score is low)
        top_indices = np.argsort(proba)[::-1][:top_n + 1]
        
        results = []
        for rank, idx in enumerate(top_indices, 1):
            disease = self.label_to_disease.get(idx, f"Unknown_{idx}")
            score = float(proba[idx])
            
            if disease == "Healthy" or score < 0.01:
                continue
            
            results.append({
                "disease": disease,
                "ml_score": round(score, 4),
                "rank": rank,
            })
            
            if len(results) >= top_n:
                break
        
        return results


# Singleton instance
_predictor = None

def get_predictor() -> MLPredictor:
    """Get the singleton ML predictor instance."""
    global _predictor
    if _predictor is None:
        _predictor = MLPredictor()
    return _predictor
