#!/usr/bin/env python3
"""
Simple HTTP server for OBS status check
"""

from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import threading

class ObsStatusHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/obs-status':
            # Check if OBS WebSocket mock is running locally
            try:
                import socket
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(2)
                result = sock.connect_ex(('localhost', 4444))
                sock.close()
                
                obs_running = result == 0
            except:
                obs_running = False
            
            response = {
                'obs_connected': obs_running,
                'obs_websocket_port': 4444,
                'obs_version': '4.9.1-compat',
                'obs_studio_version': '29.0.2'
            }
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
        else:
            self.send_response(404)
            self.end_headers()
    
    def log_message(self, format, *args):
        # Suppress log messages
        pass

def start_obs_status_server():
    """Start the OBS status HTTP server"""
    server = HTTPServer(('0.0.0.0', 4445), ObsStatusHandler)
    print("🚀 OBS Status HTTP server started on port 4445")
    server.serve_forever()

if __name__ == "__main__":
    start_obs_status_server()
