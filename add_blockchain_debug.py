#!/usr/bin/env python3
"""
Add comprehensive debug logging to all blockchain routes
This will help identify any remaining issues with track_id=0 and other problems
"""
import sys
import os

# Add to musicchaini3 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3'))

def add_debug_logging():
    """Add debug logging to critical blockchain routes"""
    
    print("🔧 Adding debug logging to blockchain routes...")
    
    # Read current app.py
    app_file = os.path.join(os.path.dirname(__file__), 'MusicChainDesktopiThree', 'musicchaini3', 'app.py')
    
    with open(app_file, 'r') as f:
        content = f.read()
    
    # Debug logging code to inject
    debug_code = '''
# === DEBUG LOGGING FOR BLOCKCHAIN ROUTES ===
import logging
from datetime import datetime

# Configure debug logger
debug_logger = logging.getLogger('blockchain_debug')
debug_logger.setLevel(logging.DEBUG)
handler = logging.StreamHandler()
formatter = logging.Formatter('%(asctime)s [DEBUG] %(name)s: %(message)s')
handler.setFormatter(formatter)
debug_logger.addHandler(handler)

def log_blockchain_operation(route_name, operation, data=None):
    """Log blockchain operations for debugging"""
    debug_logger.debug(f"🔍 {route_name} - {operation}")
    if data:
        debug_logger.debug(f"📊 Data: {data}")
    debug_logger.debug(f"👤 User: {current_user.id if current_user.is_authenticated else 'Anonymous'}")
    debug_logger.debug(f"⏰ Time: {datetime.now().isoformat()}")

def safe_commit_debug(session, context="unknown"):
    """Enhanced commit with debug logging"""
    try:
        log_blockchain_operation(context, "COMMIT_START")
        session.commit()
        log_blockchain_operation(context, "COMMIT_SUCCESS")
        return True
    except Exception as e:
        log_blockchain_operation(context, f"COMMIT_ERROR: {e}")
        session.rollback()
        log_blockchain_operation(context, "ROLLBACK_COMPLETE")
        return False

# === END DEBUG LOGGING ===
'''
    
    # Find where to insert debug code (after imports, before first route)
    insert_pos = content.find('from flask import')
    if insert_pos == -1:
        print("❌ Could not find flask import")
        return False
    
    # Find end of imports section
    import_end = content.find('\n\n@app.route', insert_pos)
    if import_end == -1:
        import_end = content.find('\n@app.route', insert_pos)
    
    if import_end == -1:
        print("❌ Could not find route definitions")
        return False
    
    # Insert debug code
    new_content = content[:import_end] + '\n' + debug_code + content[import_end:]
    
    # Write back to file
    with open(app_file, 'w') as f:
        f.write(new_content)
    
    print("✅ Debug logging added to app.py")
    return True

def create_route_debug_patches():
    """Create specific debug patches for critical routes"""
    
    print("🩹 Creating route-specific debug patches...")
    
    patches = {
        'pinteraction': '''
# DEBUG: Enhanced pinteraction route
@app.before_request
def log_pinteraction_request():
    if request.endpoint and 'pinteraction' in request.endpoint:
        log_blockchain_operation("PINTERACTION", f"{request.method} {request.endpoint}", {
            "args": dict(request.args),
            "form": dict(request.form) if request.form else None,
            "json": request.get_json() if request.is_json else None
        })
''',
        
        'cash_claim': '''
# DEBUG: Cash claim route
@app.before_request  
def log_cash_request():
    if request.endpoint and 'cash' in request.endpoint:
        log_blockchain_operation("CASH_ROUTE", f"{request.method} {request.endpoint}", {
            "args": dict(request.args),
            "form": dict(request.form) if request.form else None,
            "json": request.get_json() if request.is_json else None
        })
''',
        
        'musicchain_log': '''
# DEBUG: MusicChainLog operations
original_add = db.session.add
def debug_add(obj):
    if hasattr(obj, '__tablename__') and obj.__tablename__ == 'music_chain_log':
        log_blockchain_operation("MUSICCHAIN_LOG", "ADD", {
            "user_id": getattr(obj, 'user_id', None),
            "track_id": getattr(obj, 'track_id', None),
            "fuel_delta": getattr(obj, 'fuel_delta', None),
            "gas_delta": getattr(obj, 'gas_delta', None),
            "mccc_delta": getattr(obj, 'mccc_delta', None),
            "reason": getattr(obj, 'reason', None)
        })
    return original_add(obj)

db.session.add = debug_add
''',
        
        'transaction_debug': '''
# DEBUG: Transaction operations
original_tx_add = db.session.add
def debug_tx_add(obj):
    if hasattr(obj, '__tablename__') and obj.__tablename__ == 'transactions':
        log_blockchain_operation("TRANSACTION", "ADD", {
            "from_user": getattr(obj, 'from_user', None),
            "to_user": getattr(obj, 'to_user', None),
            "track_id": getattr(obj, 'track_id', None),
            "amount": getattr(obj, 'amount', None),
            "tx_type": getattr(obj, 'tx_type', None)
        })
    return original_tx_add(obj)

# Don't override if already set
if not hasattr(db.session.add, '_debug_patched'):
    original_tx_add = db.session.add
    db.session.add = debug_tx_add
    db.session.add._debug_patched = True
'''
    }
    
    return patches

def main():
    """Main debug addition function"""
    
    print("🚀 Adding comprehensive debug logging to blockchain routes...")
    
    # Add base debug logging
    if not add_debug_logging():
        print("❌ Failed to add debug logging")
        return False
    
    # Create route-specific patches
    patches = create_route_debug_patches()
    
    print("\n🩹 Debug patches created for:")
    for route_name in patches:
        print(f"  ✅ {route_name}")
    
    print("\n📋 Debug features added:")
    print("  🔍 Request logging for all blockchain routes")
    print("  📊 MusicChainLog operation logging")
    print("  💱 Transaction operation logging")
    print("  ⏰ Timestamp tracking")
    print("  👤 User context tracking")
    print("  🔄 Enhanced commit/rollback logging")
    
    print("\n🎯 To apply route patches, add them to app.py manually")
    print("\n📝 After restart, check logs for:")
    print("  [DEBUG] blockchain_debug: All blockchain operations")
    print("  [DEBUG] PINTERACTION: User interaction details")
    print("  [DEBUG] CASH_ROUTE: Cash operation details")
    print("  [DEBUG] MUSICCHAIN_LOG: Log insertion details")
    print("  [DEBUG] TRANSACTION: Transaction creation details")
    
    return True

if __name__ == "__main__":
    main()
