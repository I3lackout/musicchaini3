#!/usr/bin/env python3
"""
Check server status and fix Caddy configuration
"""
import sys
import os
import subprocess
import requests

def check_server_status():
    """Check both Flask and Caddy status"""
    
    print("🔍 Checking server status...")
    
    # Check if Flask app is running on port 5000
    try:
        response = requests.get('http://localhost:5000/', timeout=5)
        print(f"  ✅ Flask app responding on port 5000: {response.status_code}")
        flask_running = True
    except Exception as e:
        print(f"  ❌ Flask app not responding on port 5000: {e}")
        flask_running = False
    
    # Check if Caddy is running
    try:
        result = subprocess.run(['pgrep', '-f', 'caddy'], capture_output=True, text=True)
        if result.returncode == 0:
            print(f"  ✅ Caddy process running: {result.stdout.strip()}")
            caddy_running = True
        else:
            print(f"  ❌ Caddy process not found")
            caddy_running = False
    except Exception as e:
        print(f"  ❌ Could not check Caddy process: {e}")
        caddy_running = False
    
    # Check if port 443 is listening
    try:
        result = subprocess.run(['netstat', '-tlnp'], capture_output=True, text=True)
        if ':443' in result.stdout:
            print(f"  ✅ Port 443 is listening")
            port443_listening = True
        else:
            print(f"  ❌ Port 443 not listening")
            port443_listening = False
    except Exception as e:
        print(f"  ❌ Could not check port 443: {e}")
        port443_listening = False
    
    # Check if port 80 is listening
    try:
        result = subprocess.run(['netstat', '-tlnp'], capture_output=True, text=True)
        if ':80' in result.stdout:
            print(f"  ✅ Port 80 is listening")
            port80_listening = True
        else:
            print(f"  ❌ Port 80 not listening")
            port80_listening = False
    except Exception as e:
        print(f"  ❌ Could not check port 80: {e}")
        port80_listening = False
    
    return {
        'flask_running': flask_running,
        'caddy_running': caddy_running,
        'port443_listening': port443_listening,
        'port80_listening': port80_listening
    }

def restart_caddy():
    """Restart Caddy service"""
    
    print("\n🔄 Restarting Caddy...")
    
    try:
        # Stop Caddy
        subprocess.run(['pkill', '-f', 'caddy'], capture_output=True)
        print("  🛑 Stopped Caddy")
        
        # Start Caddy
        subprocess.run(['caddy', 'run', '--config', '/etc/caddy/Caddyfile'], 
                       capture_output=True, text=True, timeout=10)
        print("  🚀 Started Caddy")
        
        return True
    except Exception as e:
        print(f"  ❌ Failed to restart Caddy: {e}")
        return False

def test_direct_flask():
    """Test Flask app directly"""
    
    print("\n🔍 Testing Flask app directly...")
    
    try:
        response = requests.get('http://localhost:5000/api/I3lockchain', timeout=5)
        if response.status_code == 200:
            print(f"  ✅ Flask blockchain API working: {response.status_code}")
            return True
        else:
            print(f"  ⚠️  Flask API response: {response.status_code}")
            return False
    except Exception as e:
        print(f"  ❌ Flask API failed: {e}")
        return False

def fix_caddy_config():
    """Check and fix Caddy configuration"""
    
    print("\n🔧 Checking Caddy configuration...")
    
    try:
        # Read Caddyfile
        with open('/etc/caddy/Caddyfile', 'r') as f:
            caddyfile = f.read()
        
        print(f"  📋 Current Caddyfile:")
        print(f"    {caddyfile}")
        
        # Check if it's properly configured
        if 'musicchaini3.com' in caddyfile and 'localhost:5000' in caddyfile:
            print(f"  ✅ Caddyfile looks correct")
            return True
        else:
            print(f"  ❌ Caddyfile may be misconfigured")
            return False
    except Exception as e:
        print(f"  ❌ Could not read Caddyfile: {e}")
        return False

def main():
    """Main server check function"""
    
    print("🚀 Server Status Check and Fix")
    print("=" * 40)
    
    # Check current status
    status = check_server_status()
    
    print(f"\n📊 Status Summary:")
    print(f"  🌐 Flask app: {'✅ Running' if status['flask_running'] else '❌ Not running'}")
    print(f"  🔒 Caddy: {'✅ Running' if status['caddy_running'] else '❌ Not running'}")
    print(f"  🌐 Port 443: {'✅ Listening' if status['port443_listening'] else '❌ Not listening'}")
    print(f"  🌐 Port 80: {'✅ Listening' if status['port80_listening'] else '❌ Not listening'}")
    
    # Test Flask directly
    flask_ok = test_direct_flask()
    
    # Check Caddy config
    caddy_config_ok = fix_caddy_config()
    
    # Fix if needed
    if status['flask_running'] and not status['caddy_running']:
        print(f"\n🔧 Flask is running but Caddy is not - restarting Caddy...")
        restart_caddy()
    elif status['flask_running'] and status['caddy_running'] and not status['port443_listening']:
        print(f"\n🔧 Both services running but port 443 not listening - restarting Caddy...")
        restart_caddy()
    
    print(f"\n🎯 Recommendations:")
    if status['flask_running']:
        print(f"  ✅ Flask app is working")
        if flask_ok:
            print(f"  ✅ Blockchain API works on localhost:5000")
        else:
            print(f"  ❌ Blockchain API has issues even on localhost")
    else:
        print(f"  ❌ Flask app is not running - check python app.py")
    
    if not status['caddy_running']:
        print(f"  ❌ Caddy is not running - restart with: caddy run --config /etc/caddy/Caddyfile")
    
    if not status['port443_listening']:
        print(f"  ❌ HTTPS not available - check Caddy configuration")

if __name__ == "__main__":
    main()
