from pathlib import Path
import sys
import pandas as pd


file_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("sample.pdf/random_sample_data.xlsx")
df = pd.read_excel(file_path, engine="openpyxl")

for key in df.keys():
    print(key)
