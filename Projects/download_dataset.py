"""
=================================================================
DOWNLOAD DATASET FROM KAGGLE USING KAGGLEHUB
=================================================================
STEP 1 — Install kagglehub:
    pip install kagglehub

STEP 2 — Login to Kaggle (only needed once):
    Go to https://www.kaggle.com/settings
    Click "Create New Token" → downloads kaggle.json
    Place kaggle.json in:
        Windows : C:/Users/YourName/.kaggle/kaggle.json
        Linux   : ~/.kaggle/kaggle.json

STEP 3 — Run this script:
    python download_dataset.py

STEP 4 — Run the pipeline:
    python etl_pipeline.py
=================================================================
"""

import kagglehub
import shutil
import os

print("Downloading Online Retail II dataset from Kaggle...")

path = kagglehub.dataset_download("mashlyn/online-retail-ii-uci")

print(f"Dataset downloaded to: {path}")
print(f"Files inside:")
for f in os.listdir(path):
    size = os.path.getsize(os.path.join(path, f)) / (1024*1024)
    print(f"   {f}  ({size:.1f} MB)")

# Copy whichever file exists (.csv or .xlsx) to the current folder
copied = False
for f in os.listdir(path):
    if f.endswith(".csv"):
        src = os.path.join(path, f)
        dst = os.path.join(os.getcwd(), "online_retail_II.csv")
        shutil.copy(src, dst)
        print(f"\nCopied to: {dst}")
        copied = True
        break
    elif f.endswith(".xlsx"):
        src = os.path.join(path, f)
        dst = os.path.join(os.getcwd(), "online_retail_II.xlsx")
        shutil.copy(src, dst)
        print(f"\nCopied to: {dst}")
        copied = True
        break

if not copied:
    print("No .csv or .xlsx file found in the downloaded dataset.")
else:
    print("You can now run: python etl_pipeline.py")