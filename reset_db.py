from pymongo import MongoClient
import os
from dotenv import load_dotenv

load_dotenv()

def reset_database():
    try:
        # Connect to MongoDB
        client = MongoClient(os.getenv("MONGO_URL", "mongodb://localhost:27017/roses_community"))
        db = client.get_database()
        
        # Drop existing collections
        db.memories.drop()
        db.admin_users.drop()
        
        print("Successfully cleared all collections!")
        
        # Create indexes
        db.admin_users.create_index("username", unique=True)
        db.memories.create_index("created_at")
        print("Created fresh indexes!")
        
    except Exception as e:
        print(f"Error resetting database: {str(e)}")

if __name__ == "__main__":
    reset_database()