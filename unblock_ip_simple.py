#!/usr/bin/env python3
"""
Simple script to unblock an IP address directly from the database.
Usage: python unblock_ip_simple.py <IP_ADDRESS>
"""

import sys
import sqlite3
import os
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

def unblock_ip(ip_address):
    """Remove IP address from banned list"""
    db_path = find_database()
    
    if not db_path:
        print("❌ Could not find dapp.db database file")
        return
    
    print(f"Using database: {db_path}")
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if the banned_ips table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='banned_ips'
        """)
        
        if not cursor.fetchone():
            print("❌ banned_ips table not found")
            return
        
        # Find the banned IP record
        cursor.execute("""
            SELECT id, ip, reason, created_at, expires_at 
            FROM banned_ips 
            WHERE ip = ?
        """, (ip_address,))
        
        result = cursor.fetchone()
        
        if result:
            ban_id, ip, reason, created_at, expires_at = result
            
            print(f"Found banned IP record:")
            print(f"  IP: {ip}")
            print(f"  Reason: {reason}")
            print(f"  Created: {created_at}")
            print(f"  Expires: {expires_at}")
            
            # Delete the banned IP record
            cursor.execute("DELETE FROM banned_ips WHERE ip = ?", (ip_address,))
            conn.commit()
            
            print(f"\n✅ Successfully unblocked IP: {ip_address}")
            
            # Log the unblock event in security_events if table exists
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='security_events'
            """)
            
            if cursor.fetchone():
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
                    "IP manually unbanned by admin",
                    "Admin Script",
                    None,
                    datetime.utcnow().isoformat()
                ))
                conn.commit()
                print("✅ Security event logged")
            
        else:
            print(f"❌ IP {ip_address} not found in banned list")
            
            # Show all currently banned IPs for reference
            cursor.execute("""
                SELECT ip, reason, created_at, expires_at 
                FROM banned_ips 
                ORDER BY created_at DESC
            """)
            
            all_banned = cursor.fetchall()
            
            if all_banned:
                print(f"\nCurrently banned IPs ({len(all_banned)}):")
                for ip, reason, created, expires in all_banned:
                    print(f"  {ip} - {reason}")
            else:
                print("\nNo IPs are currently banned")
        
        conn.close()
        
    except sqlite3.Error as e:
        print(f"❌ Database error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")

def list_banned_ips():
    """List all banned IPs"""
    db_path = find_database()
    
    if not db_path:
        print("❌ Could not find dapp.db database file")
        return
    
    print(f"Using database: {db_path}")
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if the banned_ips table exists
        cursor.execute("""
            SELECT name FROM sqlite_master 
            WHERE type='table' AND name='banned_ips'
        """)
        
        if not cursor.fetchone():
            print("❌ banned_ips table not found")
            return
        
        cursor.execute("""
            SELECT ip, reason, created_at, expires_at 
            FROM banned_ips 
            ORDER BY created_at DESC
        """)
        
        banned_ips = cursor.fetchall()
        
        if not banned_ips:
            print("No IPs are currently banned")
            return
            
        print(f"\nBanned IPs ({len(banned_ips)}):")
        print("-" * 80)
        
        for ip, reason, created, expires in banned_ips:
            print(f"IP: {ip}")
            print(f"  Reason: {reason}")
            print(f"  Created: {created}")
            print(f"  Expires: {expires or 'NEVER'}")
            print("-" * 40)
        
        conn.close()
        
    except sqlite3.Error as e:
        print(f"❌ Database error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage:")
        print(f"  {sys.argv[0]} <IP_ADDRESS>  # Unblock specific IP")
        print(f"  {sys.argv[0]} --list         # List all banned IPs")
        print(f"  {sys.argv[0]} --help         # Show this help")
        sys.exit(1)
        
    if sys.argv[1] == "--list":
        list_banned_ips()
    elif sys.argv[1] == "--help":
        print("MusicChain WAF IP Unblock Tool (Simple Version)")
        print("\nUsage:")
        print(f"  {sys.argv[0]} <IP_ADDRESS>  # Unblock specific IP")
        print(f"  {sys.argv[0]} --list         # List all banned IPs")
        print(f"  {sys.argv[0]} --help         # Show this help")
    else:
        ip_address = sys.argv[1]
        print(f"Attempting to unblock IP: {ip_address}")
        unblock_ip(ip_address)
