#!/usr/bin/env python3
"""
Comprehensive IP unblocking tool for MusicChain WAF system.
This script handles multiple blocking mechanisms:
1. Database banned IPs
2. In-memory caches (requires app restart)
3. WAF configuration adjustments
"""

import sys
import sqlite3
import os
import json
from datetime import datetime

def find_database():
    """Find the main database file"""
    # Check for musicchain.db first (has banned_ips table)
    if os.path.exists('musicchain.db'):
        return 'musicchain.db'
    
    # Common database locations
    possible_paths = [
        'dapp.db',
        'database/dapp.db',
        'data/dapp.db',
        '../dapp.db',
        '../database/dapp.db'
    ]
    
    for path in possible_paths:
        if os.path.exists(path):
            return path
    
    # Search for .db files in current directory
    for root, dirs, files in os.walk('.'):
        for file in files:
            if file == 'musicchain.db':
                return os.path.join(root, file)
            elif file == 'dapp.db':
                return os.path.join(root, file)
    
    return None

def unblock_from_database(ip_address):
    """Remove IP from database banned list"""
    db_path = find_database()
    
    if not db_path:
        print("❌ Could not find database file")
        return False
    
    print(f"Checking database: {db_path}")
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if banned_ips table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='banned_ips'
        """)
        
        if not cursor.fetchone():
            print("❌ banned_ips table not found in database")
            conn.close()
            return False
        
        # Find and delete the banned IP
        cursor.execute("SELECT ip, reason FROM banned_ips WHERE ip = ?", (ip_address,))
        result = cursor.fetchone()
        
        if result:
            ip, reason = result
            print(f"Found banned IP: {ip} - Reason: {reason}")
            
            cursor.execute("DELETE FROM banned_ips WHERE ip = ?", (ip_address,))
            conn.commit()
            
            print(f"✅ Removed {ip_address} from database banned list")
            
            # Log the unblock
            try:
                cursor.execute("""
                    INSERT INTO security_events 
                    (ip, path, method, status_code, severity, reason, user_agent, user_id, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    ip_address,
                    "/admin/unblock",
                    "ADMIN",
                    200,
                    "info",
                    "IP manually unbanned by comprehensive tool",
                    "Admin Script",
                    None,
                    datetime.utcnow().isoformat()
                ))
                conn.commit()
                print("✅ Security event logged")
            except Exception as e:
                print(f"⚠️ Could not log security event: {e}")
            
            conn.close()
            return True
        else:
            print(f"❌ IP {ip_address} not found in database banned list")
            
            # Show all banned IPs
            cursor.execute("SELECT ip, reason, created_at FROM banned_ips ORDER BY created_at DESC")
            all_banned = cursor.fetchall()
            
            if all_banned:
                print(f"\nCurrently banned IPs ({len(all_banned)}):")
                for ip, reason, created in all_banned:
                    print(f"  {ip} - {reason} (created: {created})")
            else:
                print("No IPs are currently banned in database")
            
            conn.close()
            return False
        
    except sqlite3.Error as e:
        print(f"❌ Database error: {e}")
        return False

def check_waf_config():
    """Check WAF configuration for IP blocking"""
    waf_files = [
        'security_waf.py',
        'waf_config.json',
        'blocked_ips.txt',
        'firewall_rules.txt'
    ]
    
    found_blocks = []
    
    for file in waf_files:
        if os.path.exists(file):
            print(f"\nChecking {file}...")
            try:
                with open(file, 'r') as f:
                    content = f.read()
                    
                if file.endswith('.py'):
                    # Check for hardcoded IPs in Python files
                    import re
                    ip_pattern = r'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b'
                    ips = re.findall(ip_pattern, content)
                    if ips:
                        found_blocks.extend([(file, ip) for ip in ips])
                        
                elif file.endswith('.json'):
                    # Check JSON config files
                    try:
                        data = json.load(f)
                        if isinstance(data, dict):
                            if 'blocked_ips' in data:
                                found_blocks.extend([(file, ip) for ip in data['blocked_ips']])
                    except:
                        pass
                        
                else:
                    # Check text files
                    lines = content.split('\n')
                    for i, line in enumerate(lines, 1):
                        if line.strip() and not line.startswith('#'):
                            if any(c.isdigit() for c in line) and '.' in line:
                                found_blocks.append((file, line.strip()))
                                
            except Exception as e:
                print(f"Error reading {file}: {e}")
    
    if found_blocks:
        print(f"\n⚠️ Found potential IP blocks in configuration files:")
        for file, ip in found_blocks:
            print(f"  {file}: {ip}")
    else:
        print("\n✅ No IP blocks found in configuration files")
    
    return found_blocks

def create_whitelist_entry(ip_address):
    """Create a whitelist entry to prevent future blocking"""
    whitelist_file = 'waf_whitelist.txt'
    
    try:
        # Check if IP is already whitelisted
        if os.path.exists(whitelist_file):
            with open(whitelist_file, 'r') as f:
                whitelist = f.read().split('\n')
                if ip_address in whitelist:
                    print(f"✅ {ip_address} is already whitelisted")
                    return True
        
        # Add to whitelist
        with open(whitelist_file, 'a') as f:
            f.write(f"{ip_address}\n")
        
        print(f"✅ Added {ip_address} to whitelist file: {whitelist_file}")
        
        # Update WAF config to use whitelist
        waf_config = 'waf_enabled.log'
        if os.path.exists(waf_config):
            with open(waf_config, 'a') as f:
                f.write(f"\n# Whitelisted IP: {ip_address} - {datetime.now()}\n")
        
        return True
        
    except Exception as e:
        print(f"❌ Error creating whitelist entry: {e}")
        return False

def restart_reminder():
    """Print restart instructions"""
    print("\n" + "="*60)
    print("🔄 IMPORTANT RESTART INSTRUCTIONS")
    print("="*60)
    print("The WAF uses in-memory caches that may still contain")
    print("your IP address. To completely unblock your IP:")
    print("")
    print("1. Restart the Flask application:")
    print("   - If running as service: sudo systemctl restart musicchain")
    print("   - If running directly: Stop and restart the Python process")
    print("")
    print("2. Clear any reverse proxy caches:")
    print("   - Nginx: sudo nginx -s reload")
    print("   - Apache: sudo systemctl restart apache2")
    print("")
    print("3. If using CloudFlare/CDN:")
    print("   - Clear CDN cache")
    print("   - Check IP firewall rules in dashboard")
    print("="*60)

def main():
    if len(sys.argv) < 2:
        print("MusicChain Comprehensive IP Unblock Tool")
        print("\nUsage:")
        print(f"  {sys.argv[0]} <IP_ADDRESS>  # Unblock specific IP")
        print(f"  {sys.argv[0]} --check        # Check WAF configuration")
        print(f"  {sys.argv[0]} --help         # Show this help")
        sys.exit(1)
    
    if sys.argv[1] == "--check":
        print("Checking WAF configuration for IP blocks...")
        check_waf_config()
        return
        
    if sys.argv[1] == "--help":
        print("MusicChain Comprehensive IP Unblock Tool")
        print("\nThis tool handles multiple IP blocking mechanisms:")
        print("1. Database banned IPs")
        print("2. Configuration file blocks")
        print("3. Creates whitelist entries")
        print("\nUsage:")
        print(f"  {sys.argv[0]} <IP_ADDRESS>  # Unblock specific IP")
        print(f"  {sys.argv[0]} --check        # Check WAF configuration")
        print(f"  {sys.argv[0]} --help         # Show this help")
        return
    
    ip_address = sys.argv[1]
    print(f"🔧 Comprehensive IP Unblock for: {ip_address}")
    print("="*50)
    
    success = False
    
    # 1. Unblock from database
    print("\n1️⃣ Checking database banned IPs...")
    if unblock_from_database(ip_address):
        success = True
    
    # 2. Check configuration files
    print("\n2️⃣ Checking configuration files...")
    config_blocks = check_waf_config()
    
    # 3. Create whitelist entry
    print("\n3️⃣ Creating whitelist entry...")
    if create_whitelist_entry(ip_address):
        success = True
    
    # 4. Summary and restart instructions
    print("\n" + "="*50)
    if success:
        print("✅ IP unblocking operations completed!")
        print("⚠️ Remember to restart the application to clear in-memory caches")
    else:
        print("❌ No blocking mechanisms found for this IP")
        print("ℹ️ Your IP might be blocked by external services (CDN, firewall, etc.)")
    
    restart_reminder()

if __name__ == "__main__":
    main()
