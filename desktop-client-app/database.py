# database.py (New Version)
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Import your Base and models
from models.db_models import Base 

DB_FILE = "parking_lot.db"
DATABASE_URL = f"sqlite:///{DB_FILE}"

def initialize_database():
    """Initializes the database and creates tables using SQLAlchemy."""
    engine = create_engine(DATABASE_URL)
    Base.metadata.create_all(engine) # This creates all tables
    print(f"Database '{DB_FILE}' initialized successfully.")

if __name__ == '__main__':
    initialize_database()