"""
Gift System Database Migration
Creates Gift and GiftRedemptionOption tables
"""

from app import app, db
from blockchain_models import User
from datetime import datetime
from sqlalchemy import Column, Integer, BigInteger, String, Text, DateTime, Boolean, JSON, ForeignKey
from sqlalchemy.orm import relationship

def create_gift_tables():
    """Create gift system tables"""
    with app.app_context():
        print("🎁 Creating Gift System Tables...")
        
        try:
            # Define Gift table directly to avoid circular import
            class Gift(db.Model):
                __tablename__ = "gift"
                __table_args__ = {'extend_existing': True}
                
                id = db.Column(db.Integer, primary_key=True)
                sender_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
                recipient_id = db.Column(db.BigInteger, db.ForeignKey('user.id'), nullable=False)
                gift_type = db.Column(db.String(50), nullable=False)
                gift_data = db.Column(db.JSON, nullable=True)
                message = db.Column(db.Text, nullable=True)
                status = db.Column(db.String(20), default='pending')
                created_at = db.Column(db.DateTime, default=datetime.utcnow)
                expires_at = db.Column(db.DateTime, nullable=True)
                redeemed_at = db.Column(db.DateTime, nullable=True)
                
                sender = db.relationship(User, foreign_keys=[sender_id], backref='sent_gifts')
                recipient = db.relationship(User, foreign_keys=[recipient_id], backref='received_gifts')

            class GiftRedemptionOption(db.Model):
                __tablename__ = "gift_redemption_option"
                __table_args__ = {'extend_existing': True}
                
                id = db.Column(db.Integer, primary_key=True)
                gift_id = db.Column(db.Integer, db.ForeignKey('gift.id'), nullable=False)
                option_type = db.Column(db.String(50), nullable=False)
                option_data = db.Column(db.JSON, nullable=True)
                description = db.Column(db.Text, nullable=False)
                is_selected = db.Column(db.Boolean, default=False)
                
                gift = db.relationship('Gift', backref='redemption_options')
            
            # Create tables
            Gift.__table__.create(db.engine, checkfirst=True)
            GiftRedemptionOption.__table__.create(db.engine, checkfirst=True)
            
            print("✅ Gift system tables created successfully!")
            
            # Verify tables exist
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            
            if 'gift' in tables:
                print("✅ 'gift' table exists")
            else:
                print("❌ 'gift' table not found")
                
            if 'gift_redemption_option' in tables:
                print("✅ 'gift_redemption_option' table exists")
            else:
                print("❌ 'gift_redemption_option' table not found")
                
            print("🎉 Gift system migration completed!")
            
        except Exception as e:
            print(f"❌ Error creating gift tables: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    create_gift_tables()
