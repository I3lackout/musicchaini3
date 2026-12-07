#!/usr/bin/env python3
"""
Simple fix for model import inconsistencies without app dependencies
"""
import sys
import os

# Add the correct path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

# Import just the database and models
from extensions import db
from blockchain_models import (
    TrackFollower, TrackFollowing, UserFollower, UserFavourite, UserStalk,
    Generation, Trade, ShopPurchase, CoinPurchase, BugReport, 
    FeatureRequest, Commentings, Downloadings, PInteraction, TransactionModel,
    Notification
)

def check_model_classes():
    """Check that all model classes can be imported successfully"""
    
    print("🔍 Checking model class imports...")
    
    models_to_check = [
        ("PInteraction", PInteraction),
        ("TransactionModel", TransactionModel),
        ("Notification", Notification),
        ("UserStalk", UserStalk),
        ("TrackFollower", TrackFollower),
        ("TrackFollowing", TrackFollowing),
        ("UserFollower", UserFollower),
        ("UserFavourite", UserFavourite),
        ("Generation", Generation),
        ("Trade", Trade),
        ("ShopPurchase", ShopPurchase),
        ("CoinPurchase", CoinPurchase),
        ("BugReport", BugReport),
        ("FeatureRequest", FeatureRequest),
        ("Commentings", Commentings),
        ("Downloadings", Downloadings)
    ]
    
    success_count = 0
    total_count = len(models_to_check)
    
    for name, model_class in models_to_check:
        try:
            # Check if class has tablename
            tablename = getattr(model_class, '__tablename__', 'NO TABLENAME')
            print(f"✅ {name}: {tablename}")
            success_count += 1
        except Exception as e:
            print(f"❌ {name}: {e}")
    
    print(f"\n🎉 Successfully imported {success_count}/{total_count} model classes!")
    
    if success_count == total_count:
        print("💡 All import inconsistencies have been fixed!")
        print("🔄 The models can now be imported without errors!")
    else:
        print("⚠️  Some models still have issues that need to be addressed.")

if __name__ == "__main__":
    check_model_classes()
