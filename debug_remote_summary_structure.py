#!/usr/bin/env python3
"""
Debug script to examine the actual data structure of LIVE_SESSION_SUMMARY blocks on remote server
"""

import json
import sys
import os
import requests

# Add the project directory to the path
sys.path.insert(0, '/home/i3lackout/Documents/musicchaini3_backup_extracted')

def debug_remote_live_session_summary():
    """Examine the data structure of LIVE_SESSION_SUMMARY blocks on remote server"""
    
    print("🔍 Debugging remote LIVE_SESSION_SUMMARY blocks...")
    
    # Get the latest blocks from the blockchain view API
    try:
        # Try to access the blockchain view page to see the actual structure
        response = requests.get("http://152.53.122.73:5000/I3lockchain_view", timeout=10)
        
        if response.status_code == 200:
            print("✅ Successfully connected to remote server")
            
            # Look for LIVE_SESSION_SUMMARY blocks in the response
            content = response.text
            
            # Count occurrences of LIVE_SESSION_SUMMARY
            summary_count = content.count("LIVE_SESSION_SUMMARY")
            print(f"📊 Found {summary_count} LIVE_SESSION_SUMMARY occurrences in the page")
            
            # Look for the specific pattern that shows basic transaction details
            if "📄 Transaction Details" in content and "live_session_host_summary" in content:
                print("❌ Found basic transaction format - template is falling back")
                
                # Extract a sample of the problematic section
                lines = content.split('\n')
                in_summary = False
                summary_lines = []
                
                for i, line in enumerate(lines):
                    if "LIVE_SESSION_SUMMARY" in line and "Type:" in line:
                        in_summary = True
                        summary_lines = []
                    elif in_summary and line.strip():
                        summary_lines.append(line.strip())
                        if "📄 Transaction Details" in line:
                            # Capture the next few lines to see the format
                            for j in range(i+1, min(i+10, len(lines))):
                                if lines[j].strip():
                                    summary_lines.append(lines[j].strip())
                                if "live_session_host_summary" in lines[j]:
                                    break
                            break
                
                print("\n📋 Problematic section found:")
                for line in summary_lines[-10:]:  # Show last 10 lines
                    print(f"  {line}")
            
            else:
                print("✅ No basic transaction format found - detailed format might be working")
                
        else:
            print(f"❌ Failed to connect to remote server: {response.status_code}")
            
    except Exception as e:
        print(f"❌ Error connecting to remote server: {e}")

if __name__ == "__main__":
    debug_remote_live_session_summary()
