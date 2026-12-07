#!/usr/bin/env python3
"""
Script to unblock an IP address from the MusicChain WAF system.
Usage: python unblock_ip.py <IP_ADDRESS>
"""

import sys
import os
from datetime import datetime

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extensions import db
from blockchain_models import BannedIP, SecurityEvent
from app import create_app

def unblock_ip(ip_address):
    """Remove IP address from banned list"""
    app = create_app()
    
    with app.app_context():
        # Find and delete the banned IP record
        banned = BannedIP.query.filter_by(ip=ip_address).first()
        
        if banned:
            print(f"Found banned IP record for {ip_address}:")
            print(f"  Reason: {banned.reason}")
            print(f"  Created: {banned.created_at}")
            print(f"  Expires: {banned.expires_at}")
            print(f"  Active: {banned.is_active()}")
            
            # Delete the banned IP record
            db.session.delete(banned)
            db.session.commit()
            
            print(f"\n✅ Successfully unblocked IP: {ip_address}")
            
            # Log the unblock event
            security_event = SecurityEvent(
                ip=ip_address,
                path="/admin/unblock",
                method="ADMIN",
                status_code=200,
                severity="info",
                reason=f"IP manually unbanned by admin",
                user_agent="Admin Script",
                user_id=None
            )
            db.session.add(security_event)
            db.session.commit()
            
            print("✅ Security event logged")
            
        else:
            print(f"❌ IP {ip_address} not found in banned list")
            
            # Show all currently banned IPs for reference
            all_banned = BannedIP.query.all()
            if all_banned:
                print(f"\nCurrently banned IPs ({len(all_banned)}):")
                for ban in all_banned:
                    status = "ACTIVE" if ban.is_active() else "EXPIRED"
                    print(f"  {ban.ip} - {status} - {ban.reason}")
            else:
                print("\nNo IPs are currently banned")

def list_banned_ips():
    """List all banned IPs"""
    app = create_app()
    
    with app.app_context():
        banned_ips = BannedIP.query.all()
        
        if not banned_ips:
            print("No IPs are currently banned")
            return
            
        print(f"\nBanned IPs ({len(banned_ips)}):")
        print("-" * 80)
        
        for ban in banned_ips:
            status = "ACTIVE" if ban.is_active() else "EXPIRED"
            expires = ban.expires_at.strftime("%Y-%m-%d %H:%M:%S") if ban.expires_at else "NEVER"
            print(f"IP: {ban.ip}")
            print(f"  Status: {status}")
            print(f"  Reason: {ban.reason}")
            print(f"  Created: {ban.created_at.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"  Expires: {expires}")
            print("-" * 40)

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
        print("MusicChain WAF IP Unblock Tool")
        print("\nUsage:")
        print(f"  {sys.argv[0]} <IP_ADDRESS>  # Unblock specific IP")
        print(f"  {sys.argv[0]} --list         # List all banned IPs")
        print(f"  {sys.argv[0]} --help         # Show this help")
    else:
        ip_address = sys.argv[1]
        print(f"Attempting to unblock IP: {ip_address}")
        unblock_ip(ip_address)
