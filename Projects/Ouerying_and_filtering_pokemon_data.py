import kagglehub
import os
import pandas as pd
# Download latest version
path = kagglehub.dataset_download("abcsds/pokemon")

print("Path to dataset files:", path)
print(os.listdir(path))

data_file=os.path.join(path, 'pokemon.csv')
print(data_file)

df=pd.read_csv("Projects/datasets/pokemon.csv")
print(df.head(10))
