"""
Odyssey ML Pipeline - XGBoost Disease Classifier
Generates synthetic patient data from the 510-disease knowledge base,
trains a multi-label XGBoost classifier, and saves the model.
"""
import json
import os
import random
import numpy as np
import pickle
from collections import defaultdict

# All possible markers across the entire KB
ALL_MARKERS = [
    "hemoglobin", "wbc", "platelet", "rbc", "hematocrit", "mcv", "mch", "mchc",
    "rdw", "reticulocyte_count", "esr", "crp",
    "alt", "ast", "alp", "ggt", "bilirubin_total", "bilirubin_direct",
    "albumin", "total_protein", "globulin",
    "creatinine", "bun", "urea", "uric_acid", "egfr",
    "sodium", "potassium", "chloride", "calcium", "magnesium", "phosphate",
    "fasting_glucose", "hba1c", "insulin",
    "cholesterol", "triglycerides", "hdl", "ldl", "vldl",
    "iron", "ferritin", "tibc", "transferrin_saturation",
    "tsh", "t3", "t4", "free_t4", "free_t3",
    "vitamin_b12", "folate", "vitamin_d",
    "ammonia", "lactate", "ldh", "ck", "ck_mb", "troponin",
    "ceruloplasmin", "copper", "zinc",
    "fibrinogen", "d_dimer", "pt", "inr", "aptt",
    "iga", "igg", "igm", "ige", "complement_c3", "complement_c4",
    "cortisol", "acth", "aldosterone", "renin",
    "pth", "calcitonin", "prolactin", "growth_hormone",
    "testosterone", "estrogen", "fsh", "lh",
    "alpha_fetoprotein", "cea", "ca125", "psa",
    "homocysteine", "methylmalonic_acid",
    "haptoglobin", "direct_coombs", "indirect_coombs",
    "procalcitonin", "bnp", "lipase", "amylase"
]

MARKER_TO_IDX = {m: i for i, m in enumerate(ALL_MARKERS)}
NUM_FEATURES = len(ALL_MARKERS)

# Reference "normal" values (midpoint) for generating synthetic data
NORMAL_VALUES = {
    "hemoglobin": 14.0, "wbc": 7.5, "platelet": 250.0, "rbc": 4.8,
    "hematocrit": 42.0, "mcv": 88.0, "mch": 30.0, "mchc": 34.0,
    "rdw": 13.0, "reticulocyte_count": 1.0, "esr": 10.0, "crp": 3.0,
    "alt": 25.0, "ast": 25.0, "alp": 70.0, "ggt": 30.0,
    "bilirubin_total": 0.8, "bilirubin_direct": 0.2, "albumin": 4.0,
    "total_protein": 7.0, "globulin": 3.0,
    "creatinine": 1.0, "bun": 15.0, "urea": 30.0, "uric_acid": 5.5, "egfr": 90.0,
    "sodium": 140.0, "potassium": 4.2, "chloride": 102.0, "calcium": 9.5,
    "magnesium": 2.0, "phosphate": 3.5,
    "fasting_glucose": 90.0, "hba1c": 5.5, "insulin": 10.0,
    "cholesterol": 190.0, "triglycerides": 130.0, "hdl": 55.0, "ldl": 110.0, "vldl": 25.0,
    "iron": 80.0, "ferritin": 100.0, "tibc": 310.0, "transferrin_saturation": 30.0,
    "tsh": 2.5, "t3": 1.2, "t4": 8.0, "free_t4": 1.3, "free_t3": 3.2,
    "vitamin_b12": 400.0, "folate": 10.0, "vitamin_d": 40.0,
    "ammonia": 30.0, "lactate": 1.5, "ldh": 180.0, "ck": 120.0, "ck_mb": 3.0, "troponin": 0.02,
    "ceruloplasmin": 28.0, "copper": 100.0, "zinc": 85.0,
    "fibrinogen": 300.0, "d_dimer": 0.3, "pt": 12.0, "inr": 1.0, "aptt": 30.0,
    "iga": 200.0, "igg": 1000.0, "igm": 120.0, "ige": 50.0,
    "complement_c3": 120.0, "complement_c4": 30.0,
    "cortisol": 15.0, "acth": 25.0, "aldosterone": 10.0, "renin": 1.5,
    "pth": 40.0, "calcitonin": 5.0, "prolactin": 12.0, "growth_hormone": 2.0,
    "testosterone": 500.0, "estrogen": 50.0, "fsh": 6.0, "lh": 5.0,
    "alpha_fetoprotein": 5.0, "cea": 2.5, "ca125": 20.0, "psa": 2.0,
    "homocysteine": 10.0, "methylmalonic_acid": 200.0,
    "haptoglobin": 100.0, "direct_coombs": 0.0, "indirect_coombs": 0.0,
    "procalcitonin": 0.05, "bnp": 50.0, "lipase": 30.0, "amylase": 80.0
}


def generate_synthetic_patient(disease_name: str, marker_patterns: dict, noise_level: float = 0.15) -> np.ndarray:
    """Generate one synthetic patient feature vector for a given disease."""
    features = np.zeros(NUM_FEATURES)
    
    # Start with normal values + random noise
    for marker, idx in MARKER_TO_IDX.items():
        normal = NORMAL_VALUES.get(marker, 50.0)
        features[idx] = normal * (1 + random.gauss(0, noise_level))
    
    # Apply disease-specific abnormalities
    for marker, direction in marker_patterns.items():
        marker_lower = marker.lower().replace(" ", "_")
        if marker_lower in MARKER_TO_IDX:
            idx = MARKER_TO_IDX[marker_lower]
            normal = NORMAL_VALUES.get(marker_lower, 50.0)
            
            if direction == "HIGH":
                # 1.5x to 4x above normal
                multiplier = random.uniform(1.5, 4.0)
                features[idx] = normal * multiplier
            elif direction == "LOW":
                # 0.1x to 0.6x of normal
                multiplier = random.uniform(0.1, 0.6)
                features[idx] = normal * multiplier
            elif direction == "VERY_HIGH":
                multiplier = random.uniform(3.0, 8.0)
                features[idx] = normal * multiplier
            elif direction == "VERY_LOW":
                multiplier = random.uniform(0.01, 0.3)
                features[idx] = normal * multiplier
    
    return features


def generate_healthy_patient(noise_level: float = 0.1) -> np.ndarray:
    """Generate a healthy patient with normal values."""
    features = np.zeros(NUM_FEATURES)
    for marker, idx in MARKER_TO_IDX.items():
        normal = NORMAL_VALUES.get(marker, 50.0)
        features[idx] = normal * (1 + random.gauss(0, noise_level))
    return features


def train_model():
    """Main training pipeline."""
    print("=" * 60)
    print("Odyssey ML Pipeline - XGBoost Disease Classifier")
    print("=" * 60)
    
    # 1. Load disease KB
    data_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    kb_path = os.path.join(data_dir, "disease_kb.json")
    
    with open(kb_path, encoding="utf-8") as f:
        disease_kb = json.load(f)
    
    print(f"\nLoaded {len(disease_kb)} diseases from knowledge base")
    
    # Filter diseases that have marker patterns
    diseases_with_markers = {
        name: info for name, info in disease_kb.items()
        if info.get("marker_patterns") and len(info["marker_patterns"]) > 0
    }
    print(f"Diseases with marker patterns: {len(diseases_with_markers)}")
    
    # 2. Create label mapping
    disease_names = sorted(diseases_with_markers.keys())
    disease_to_label = {name: i for i, name in enumerate(disease_names)}
    label_to_disease = {i: name for name, i in disease_to_label.items()}
    num_classes = len(disease_names)
    
    print(f"Number of classes: {num_classes}")
    
    # 3. Generate synthetic training data
    print("\nGenerating synthetic training data...")
    SAMPLES_PER_DISEASE = 50
    HEALTHY_SAMPLES = 500
    
    X_train = []
    y_train = []
    
    for disease_name, disease_info in diseases_with_markers.items():
        marker_patterns = disease_info.get("marker_patterns", {})
        label = disease_to_label[disease_name]
        
        for _ in range(SAMPLES_PER_DISEASE):
            patient = generate_synthetic_patient(disease_name, marker_patterns)
            X_train.append(patient)
            y_train.append(label)
    
    # Add healthy patients as a separate class (label = num_classes)
    for _ in range(HEALTHY_SAMPLES):
        patient = generate_healthy_patient()
        X_train.append(patient)
        y_train.append(num_classes)  # "healthy" class
    
    label_to_disease[num_classes] = "Healthy"
    
    X_train = np.array(X_train)
    y_train = np.array(y_train)
    
    print(f"Total training samples: {len(X_train)}")
    print(f"Feature dimensions: {X_train.shape[1]}")
    print(f"Total classes: {num_classes + 1} (including Healthy)")
    
    # 4. Shuffle
    indices = np.random.permutation(len(X_train))
    X_train = X_train[indices]
    y_train = y_train[indices]
    
    # 5. Train XGBoost
    print("\nTraining XGBoost classifier...")
    
    from xgboost import XGBClassifier
    
    model = XGBClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.1,
        objective="multi:softprob",
        num_class=num_classes + 1,
        eval_metric="mlogloss",
        use_label_encoder=False,
        n_jobs=-1,
        random_state=42,
        tree_method="hist",
    )
    
    # Split 80/20 for validation
    split = int(0.8 * len(X_train))
    X_tr, X_val = X_train[:split], X_train[split:]
    y_tr, y_val = y_train[:split], y_train[split:]
    
    model.fit(
        X_tr, y_tr,
        eval_set=[(X_val, y_val)],
        verbose=False
    )
    
    # 6. Evaluate
    from sklearn.metrics import accuracy_score, classification_report
    
    y_pred = model.predict(X_val)
    accuracy = accuracy_score(y_val, y_pred)
    print(f"\nValidation Accuracy: {accuracy:.4f} ({accuracy*100:.1f}%)")
    
    # Top-5 accuracy
    y_proba = model.predict_proba(X_val)
    top5_correct = 0
    for i in range(len(y_val)):
        top5_classes = np.argsort(y_proba[i])[-5:]
        if y_val[i] in top5_classes:
            top5_correct += 1
    top5_acc = top5_correct / len(y_val)
    print(f"Top-5 Accuracy: {top5_acc:.4f} ({top5_acc*100:.1f}%)")
    
    # 7. Save model and metadata
    model_dir = os.path.join(os.path.dirname(__file__), "..", "ml_models")
    os.makedirs(model_dir, exist_ok=True)
    
    model_path = os.path.join(model_dir, "xgboost_disease_classifier.pkl")
    with open(model_path, "wb") as f:
        pickle.dump(model, f)
    print(f"\nModel saved to: {model_path}")
    
    # Save metadata
    metadata = {
        "feature_names": ALL_MARKERS,
        "disease_to_label": disease_to_label,
        "label_to_disease": label_to_disease,
        "num_classes": num_classes + 1,
        "num_features": NUM_FEATURES,
        "training_samples": len(X_train),
        "validation_accuracy": float(accuracy),
        "top5_accuracy": float(top5_acc),
    }
    
    meta_path = os.path.join(model_dir, "model_metadata.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    print(f"Metadata saved to: {meta_path}")
    
    # Save feature names for the prediction module
    features_path = os.path.join(model_dir, "feature_names.json")
    with open(features_path, "w") as f:
        json.dump(ALL_MARKERS, f)
    
    print(f"\n{'=' * 60}")
    print(f"Training complete!")
    print(f"  - {len(diseases_with_markers)} diseases with markers")
    print(f"  - {len(X_train)} synthetic patients generated")
    print(f"  - Validation accuracy: {accuracy*100:.1f}%")
    print(f"  - Top-5 accuracy: {top5_acc*100:.1f}%")
    print(f"{'=' * 60}")
    
    return model, metadata


if __name__ == "__main__":
    train_model()
