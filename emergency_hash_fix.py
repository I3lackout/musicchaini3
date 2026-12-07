
# --- Emergency Hash Fixes ---

# 1. Fix None hash assignments
if some_hash is None:
    some_hash = ""
elif some_hash is None:
    some_hash = ""

# 2. Fix hash concatenation
# WRONG: new_hash = old_hash + data_hash
# RIGHT: new_hash = calculate_hash(old_hash + data)

def calculate_hash(data):
    """Calculate proper hash"""
    import hashlib
    return hashlib.sha256(str(data).encode()).hexdigest()

# 3. Fix hash error handling
try:
    block_hash = calculate_hash(block_data)
    if not block_hash:
        raise ValueError("Hash calculation failed")
except Exception as e:
    print(f"Hash error: {e}")
    block_hash = ""

# 4. Fix phantom protector hash issues
def protect_phantom_hash(hash_value):
    """Protect phantom hash properly"""
    if not hash_value or hash_value == "None":
        return ""
    return str(hash_value)

# 5. Immediate hash validation
def validate_hash(hash_value):
    """Validate hash immediately"""
    if not hash_value or len(hash_value) != 64:  # SHA256 length
        return False
    return True
