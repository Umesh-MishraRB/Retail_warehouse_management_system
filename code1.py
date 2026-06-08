import numpy as np
import pandas as pd
import random 
arr=np.array([[1,2,3,4],[7,8,9,0],[8,9,8,8]],dtype='f')
arr1=np.array([[1,2,3,4],[7,8,9,0],[8,9,8,8]])
# print(arr,(2*'\n'),arr1)

arr_oned=np.ravel(arr, "C")
# print(arr_oned)

arr_nan_=np.random.choice(arr_oned, size=3, replace=True)
# print(arr_nan_)

lis=[]

for i in range(arr_oned.size):
    for j in range(arr_nan_.size):
        if(arr_oned[i]==arr_nan_[j]):
            lis.append(i)
new_lis=np.unique(lis)
# print(new_lis)

nan_val=np.random.choice(new_lis,size=3,replace=True)
# print(nan_val)

(arr_oned[nan_val])=np.nan
# print(arr_oned)

new_arr_=arr_oned.reshape((4,3) )
print(new_arr_,'\n')

print("="*20)
print("My working dataframe")
print("="*20,'\n')
df=pd.DataFrame(new_arr_)
print(df)

# (df.dropna(inplace=True))
# print(df)
print(df.loc[df[1]>3])

col_mean=df[0].mean()
print(col_mean)

