#!/usr/bin/env python3
"""
Fix tables by reading actual model definitions and recreating with proper autoincrement
"""
import sys
import os

# Add the correct path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

from app import app
from extensions import db
from sqlalchemy import text, inspect
from blockchain_models import (
    TrackFollower, TrackFollowing, UserFollower, UserFavourite, UserStalk,
    Generation, Trades, ShopPurchases, CoinPurchases, BugReports, 
    FeatureRequest, Commentings, Downloadings, PInteraction, TransactionModel,
    Notifications, I3Subblock
)

def get_table_definition_from_model(model_class):
    """Get table definition from SQLAlchemy model"""
    try:
        with app.app_context():
            inspector = inspect(db.engine)
            
            # Get table name from model
            table_name = model_class.__tablename__
            
            # Get columns from model
            columns = []
            for column in model_class.__table__.columns:
                col_name = column.name
                col_type = str(column.type)
                nullable = "NULL" if column.nullable else "NOT NULL"
                default = f"DEFAULT {column.default}" if column.default else ""
                
                # Skip id column - we'll add it separately
                if col_name.lower() == 'id':
                    continue
                    
                # Build column definition
                col_def = f"{col_name} {col_type} {nullable} {default}"
                columns.append(col_def)
            
            # Get foreign key constraints
            foreign_keys = []
            for fk in model_class.__table__.foreign_keys:
                fk_column = fk.parent.name
                fk_table = fk.column.table.name
                foreign_keys.append(f"FOREIGN KEY ({fk_column}) REFERENCES {fk_table} (id)")
            
            return table_name, ",\n                    ".join(columns), foreign_keys
            
    except Exception as e:
        print(f"❌ Error getting definition for {model_class.__name__}: {e}")
        return None, None, None

def fix_model_table(model_class):
    """Fix a specific model table with proper autoincrement"""
    
    table_name, columns_def, foreign_keys = get_table_definition_from_model(model_class)
    
    if not table_name:
        return False
        
    print(f"🔧 Fixing {table_name} table from model definition...")
    
    with app.app_context():
        try:
            # Drop existing table
            print(f"🗑️  Dropping existing {table_name} table...")
            db.session.execute(text(f'DROP TABLE IF EXISTS {table_name}'))
            db.session.commit()
            
            # Build foreign key constraints
            fk_constraints = ""
            if foreign_keys:
                fk_constraints = ",\n                    " + ",\n                    ".join(foreign_keys)
            
            # Create table with explicit SQLite autoincrement syntax
            print(f"🏗️  Creating {table_name} table with autoincrement...")
            create_table_sql = f"""
                CREATE TABLE {table_name} (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    {columns_def}{fk_constraints}
                )
            """
            
            print(f"📝 SQL to execute:\n{create_table_sql}")
            db.session.execute(text(create_table_sql))
            db.session.commit()
            
            print(f"✅ {table_name} table fixed successfully!")
            return True
            
        except Exception as e:
            print(f"❌ Error fixing {table_name}: {e}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            return False

def main():
    """Main function to fix all problematic tables using actual model definitions"""
    
    print("🚀 Fixing tables using ACTUAL model definitions...")
    
    # List of models that need fixing (using correct class names)
    models_to_fix = [
        PInteraction,
        TransactionModel,  # Corrected from Transactions
        Notifications,
        UserStalk,
        I3Subblock,
        TrackFollower,
        TrackFollowing,
        UserFollower,
        UserFavourite,
        Generation,  # Corrected from Generations
        Trades,
        ShopPurchases,
        CoinPurchases,
        BugReports,
        FeatureRequest,  # Corrected from FeatureRequests
        Commentings,
        Downloadings
    ]
    
    success_count = 0
    total_count = len(models_to_fix)
    
    for model_class in models_to_fix:
        if fix_model_table(model_class):
            success_count += 1
    
    print(f"\n🎉 Fixed {success_count}/{total_count} tables successfully!")
    print("💡 All platform interactions should work correctly now!")
    print("🔄 Please restart the server to apply all changes")

if __name__ == "__main__":
    main()
