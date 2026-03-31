from pymongo import MongoClient

client = MongoClient("mongodb://localhost:27017/")

db = client["sales_ai_db"]

users_collection = db["users"]
sales_collection = db["sales"]