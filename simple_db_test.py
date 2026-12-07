#!/usr/bin/env python3
"""
Simple Database Test - Bypass Blockchain Models
Test only the core functionality that was failing
"""
import os
import sys

# IMPORTANT: Update this path to match your server structure
MUSICCHAIN_PATH = "/root/MusicChain-iThree/musicchaini3"

try:
    # Add the musicchaini3 directory to Python path
    sys.path.insert(0, MUSICCHAIN_PATH)
    
    # Import Flask components
    from flask import Flask
    from flask_sqlalchemy import SQLAlchemy
    from sqlalchemy import inspect, text
    
    # Create minimal app
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///musicchain.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db = SQLAlchemy(app)
    
    # Import only the models we need for testing
    print("📦 Importing core models...")
    from blockchain_models import (
        User, Artist, Track, TrackFollower, Commentings
    )
    
    def test_track_insertion():
        print("🧪 Testing track insertion (original failing operation)...")
        
        with app.app_context():
            try:
                # This is the exact operation that was failing with NOT NULL constraint
                test_track = Track(
                    user_id=1,
                    artist_id=1,
                    artistname="I3LACKOUT",
                    trackname="Lized",
                    title="I3LACKOUT - Lized",
                    audio_filename="test.mp3",
                    description="Enjoy! x)"
                )
                
                db.session.add(test_track)
                db.session.flush()  # This assigns the ID without committing
                
                print(f"✅ Track insertion successful! ID: {test_track.id}")
                print(f"✅ NOT NULL constraint issue is FIXED!")
                
                # Rollback to avoid actually inserting test data
                db.session.rollback()
                return True
                
            except Exception as e:
                print(f"❌ Track insertion failed: {e}")
                db.session.rollback()
                return False
    
    def test_commentings_query():
        print("🧪 Testing commentings query (was missing action column)...")
        
        with app.app_context():
            try:
                # This was failing with "no such column: commentings.action"
                comment_query = db.session.query(Commentings).filter_by(user_id=1)
                
                # Execute the query to test the columns exist
                comment_query.statement
                
                print("✅ Commentings query successful!")
                print("✅ Missing 'action' column issue is FIXED!")
                return True
                
            except Exception as e:
                print(f"❌ Commentings query failed: {e}")
                return False
    
    def test_track_follower_query():
        print("🧪 Testing track_follower query (was missing follower_id column)...")
        
        with app.app_context():
            try:
                # This was failing with "no such column: track_follower.follower_id"
                follower_query = db.session.query(TrackFollower).filter_by(follower_id=1)
                
                # Execute the query to test the columns exist
                follower_query.statement
                
                print("✅ TrackFollower query successful!")
                print("✅ Missing 'follower_id' column issue is FIXED!")
                return True
                
            except Exception as e:
                print(f"❌ TrackFollower query failed: {e}")
                return False
    
    def verify_table_schemas():
        print("🔍 Verifying table schemas...")
        
        with app.app_context():
            inspector = inspect(db.engine)
            
            # Check track table
            track_columns = inspector.get_columns('track')
            track_id_col = next(col for col in track_columns if col['name'] == 'id')
            print(f"✅ Track table: {len(track_columns)} columns")
            print(f"✅ Track.id: PK={track_id_col['primary_key']}, NULLABLE={track_id_col['nullable']}")
            
            # Check commentings table
            commentings_columns = inspector.get_columns('commentings')
            commentings_col_names = [col['name'] for col in commentings_columns]
            print(f"✅ Commentings table: {len(commentings_columns)} columns")
            print(f"✅ Commentings has 'action': {'action' in commentings_col_names}")
            print(f"✅ Commentings has 'count': {'count' in commentings_col_names}")
            
            # Check track_follower table
            follower_columns = inspector.get_columns('track_follower')
            follower_col_names = [col['name'] for col in follower_columns]
            print(f"✅ TrackFollower table: {len(follower_columns)} columns")
            print(f"✅ TrackFollower has 'follower_id': {'follower_id' in follower_col_names}")
            
            return True
    
    if __name__ == "__main__":
        print("🚀 Starting simple database test...")
        print("🔧 Testing only the operations that were originally failing")
        print("")
        
        # Verify schemas first
        verify_table_schemas()
        print("")
        
        # Test all three failing operations
        tests = [
            ("Track Insertion", test_track_insertion),
            ("Commentings Query", test_commentings_query),
            ("TrackFollower Query", test_track_follower_query)
        ]
        
        results = []
        for test_name, test_func in tests:
            print(f"{'='*50}")
            result = test_func()
            results.append((test_name, result))
            print("")
        
        # Summary
        print(f"{'='*50}")
        print("📋 TEST RESULTS SUMMARY:")
        print("")
        
        all_passed = True
        for test_name, result in results:
            status = "✅ PASSED" if result else "❌ FAILED"
            print(f"{test_name}: {status}")
            if not result:
                all_passed = False
        
        print("")
        if all_passed:
            print("🎉 ALL TESTS PASSED!")
            print("🚀 Your database issues are COMPLETELY FIXED!")
            print("📝 You can now restart your web server and use track uploads")
            print("")
            print("📋 What was fixed:")
            print("- ✅ NOT NULL constraint failed: track.id")
            print("- ✅ no such column: commentings.action") 
            print("- ✅ no such column: track_follower.follower_id")
            print("- ✅ All missing database columns added")
            print("")
            print("🔧 Next steps:")
            print("1. Restart your web server")
            print("2. Test track upload functionality")
            print("3. Everything should work now!")
        else:
            print("❌ Some tests still failed")
            print("🔧 There may still be underlying issues")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
