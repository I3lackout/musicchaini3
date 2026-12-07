"""
Create i3 Tables

Creates the UserI3Profile and UserI3Block tables in the database.
"""
from app import app
from extensions import db
from blockchain_models import UserI3Profile, UserI3Block


def create_i3_tables():
    """Create i3 tables"""
    with app.app_context():
        print("🔨 Creating i3 tables...")
        
        # Create the tables
        db.create_all()
        
        print("✅ i3 tables created successfully!")


if __name__ == '__main__':
    create_i3_tables()
