import pandas as pd

values=[["Rohan",455],["Deepak",495],["Soni",400],["Radhika",350],["Vansh",450]]
df=pd.DataFrame(values,columns=["names","total_marks"], index=["a", "b", "c" ,"d", "e"])
# print(df)
# Q. Use the lamda fuction or method to get the percentage
# Assign used for single or multiple col, and apply is used for single row or multiple rows
# df=df.assign(percentage=lambda x: x['total_marks']/500*100)
df=df['total_marks'].apply(lambda x: x+1)
print(df)

