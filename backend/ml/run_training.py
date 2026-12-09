"""
CLI script to train & evaluate demand forecasting models on generated stock movements
and save the winning Joblib artifact + metadata JSON into backend/ml/artifacts/.
"""

import json
import os
import sys
import pandas as pd

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from ml.train import train_and_select_model


def main():
    csv_path = os.path.join(PROJECT_ROOT, "data", "raw", "stock_movements.csv")
    artifact_dir = os.path.join(BACKEND_DIR, "ml", "artifacts")

    if not os.path.exists(csv_path):
        print(f"Dataset not found at {csv_path}. Run data/generate_demo_data.py first.")
        sys.exit(1)

    print(f"Loading historical movements from {csv_path}...")
    df = pd.read_csv(csv_path)
    print(f"Loaded {len(df)} rows. Starting chronological ML training & comparison...")
    metadata = train_and_select_model(df, artifact_dir=artifact_dir, version="1.0.0")
    print("Training complete! Best model:", metadata["model_name"])
    print(json.dumps(metadata["model_comparison"], indent=2))


if __name__ == "__main__":
    main()
