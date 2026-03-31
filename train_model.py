import pandas as pd
from sklearn.ensemble import RandomForestRegressor
import pickle
import os

os.makedirs("model", exist_ok=True)

data = {
    "day":[1,2,3,4,5,6,7,8,9,10],
    "month":[1]*10,
    "year":[2024]*10,
    "quantity":[10,12,14,15,18,20,22,24,25,28],
    "price":[100,100,120,120,130,140,150,150,160,170],
    "sales":[1000,1200,1680,1800,2340,2800,3300,3600,4000,4760]
}

df = pd.DataFrame(data)

X = df[["day","month","year","quantity","price"]]
y = df["sales"]

model = RandomForestRegressor()
model.fit(X,y)

pickle.dump(model,open("model/sales_model.pkl","wb"))

print("Model trained successfully")