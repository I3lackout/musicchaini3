#!/usr/bin/env python3
"""
In-depth debug script for upload_track route
Provides comprehensive logging and analysis of upload process
"""
import os
import sys
import json
import logging
from datetime import datetime
from werkzeug.datastructures import FileStorage
from werkzeug.test import Client
from werkzeug.wrappers import Response
from flask import Flask, request, session

# Setup detailed logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('upload_debug.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class UploadDebugger:
    def __init__(self, app):
        self.app = app
        self.debug_data = {
            'request_info': {},
            'user_info': {},
            'file_info': {},
            'processing_steps': [],
            'errors': [],
            'database_operations': [],
            'performance_metrics': {}
        }
        self.start_time = None
        
    def debug_request_data(self, request):
        """Debug incoming request data"""
        logger.info("🔍 DEBUGGING REQUEST DATA")
        logger.info(f"📋 Request Method: {request.method}")
        logger.info(f"🌐 Request URL: {request.url}")
        logger.info(f"📝 Request Headers: {dict(request.headers)}")
        
        # Form data
        form_data = request.form.to_dict() if request.form else {}
        logger.info(f"📄 Form Data: {json.dumps(form_data, indent=2)}")
        
        # JSON data
        json_data = request.get_json(silent=True)
        if json_data:
            logger.info(f"📊 JSON Data: {json.dumps(json_data, indent=2)}")
        
        # Files
        if request.files:
            logger.info("📎 Files in request:")
            for key, file in request.files.items():
                if file and file.filename:
                    logger.info(f"  • {key}: {file.filename} ({file.content_type})")
                    file_info = {
                        'name': file.filename,
                        'content_type': file.content_type,
                        'size': len(file.read()) if file else 0,
                        'headers': dict(file.headers) if hasattr(file, 'headers') else {}
                    }
                    file.seek(0)  # Reset file pointer
                    self.debug_data['file_info'][key] = file_info
                else:
                    logger.info(f"  • {key}: No file or empty filename")
        
        self.debug_data['request_info'] = {
            'method': request.method,
            'url': request.url,
            'headers': dict(request.headers),
            'form_data': form_data,
            'json_data': json_data,
            'is_xhr': request.headers.get("X-Requested-With") == "XMLHttpRequest",
            'is_json': request.is_json
        }
        
    def debug_user_info(self, user):
        """Debug user information"""
        logger.info("👤 DEBUGGING USER INFO")
        if user:
            logger.info(f"🆔 User ID: {user.id}")
            logger.info(f"👑 Username: {user.username}")
            logger.info(f"🏆 Badge/Tier: {user.badge}/{user.tier}")
            logger.info(f"💰 Balances:")
            logger.info(f"  • MCCC: {getattr(user, 'mccc_balance', 'N/A')}")
            logger.info(f"  • ITC: {getattr(user, 'itc_balance', 'N/A')}")
            logger.info(f"  • Fuel: {getattr(user, 'fuel_balance', 'N/A')}")
            logger.info(f"  • Gas: {getattr(user, 'gas_balance', 'N/A')}")
            logger.info(f"⚡ Interactions:")
            logger.info(f"  • P-Interactions: {getattr(user, 'pinteraction_balance', 'N/A')}")
            logger.info(f"  • T-Interactions: {getattr(user, 'tinteraction_balance', 'N/A')}")
            logger.info(f"📊 Upload Stats:")
            logger.info(f"  • Total Uploads: {getattr(user, 'total_uploads', 'N/A')}")
            logger.info(f"  • Remaining Uploads: {self.get_remaining_uploads(user)}")
            
            self.debug_data['user_info'] = {
                'id': user.id,
                'username': user.username,
                'badge': user.badge,
                'tier': user.tier,
                'mccc_balance': getattr(user, 'mccc_balance', None),
                'itc_balance': getattr(user, 'itc_balance', None),
                'fuel_balance': getattr(user, 'fuel_balance', None),
                'gas_balance': getattr(user, 'gas_balance', None),
                'pinteraction_balance': getattr(user, 'pinteraction_balance', None),
                'tinteraction_balance': getattr(user, 'tinteraction_balance', None),
                'total_uploads': getattr(user, 'total_uploads', None),
                'remaining_uploads': self.get_remaining_uploads(user)
            }
        else:
            logger.warning("⚠️ No user found!")
            self.debug_data['user_info'] = {'error': 'No user found'}
    
    def debug_file_processing(self, file_path, file_type="audio"):
        """Debug file processing steps"""
        logger.info(f"🔧 DEBUGGING {file_type.upper()} PROCESSING")
        logger.info(f"📁 File Path: {file_path}")
        
        if os.path.exists(file_path):
            file_size = os.path.getsize(file_path)
            logger.info(f"📏 File Size: {file_size} bytes ({file_size/1024/1024:.2f} MB)")
            
            # Try to read file metadata
            try:
                from mutagen import File as MutagenFile
                mutagen_audio = MutagenFile(file_path)
                if mutagen_audio and mutagen_audio.info:
                    logger.info(f"🎵 Audio Info:")
                    logger.info(f"  • Duration: {mutagen_audio.info.length:.2f} seconds")
                    logger.info(f"  • Bitrate: {mutagen_audio.info.bitrate}")
                    logger.info(f"  • Channels: {getattr(mutagen_audio.info, 'channels', 'N/A')}")
                    logger.info(f"  • Sample Rate: {getattr(mutagen_audio.info, 'sample_rate', 'N/A')}")
                    
                    self.debug_data['file_info']['metadata'] = {
                        'duration': mutagen_audio.info.length,
                        'bitrate': mutagen_audio.info.bitrate,
                        'channels': getattr(mutagen_audio.info, 'channels', None),
                        'sample_rate': getattr(mutagen_audio.info, 'sample_rate', None)
                    }
                else:
                    logger.warning("⚠️ Could not read audio metadata")
            except ImportError:
                logger.warning("⚠️ Mutagen not available for metadata reading")
            except Exception as e:
                logger.error(f"❌ Error reading metadata: {e}")
        else:
            logger.error(f"❌ File does not exist: {file_path}")
    
    def debug_database_operations(self, operation_type, details):
        """Debug database operations"""
        logger.info(f"💾 DATABASE OPERATION: {operation_type}")
        logger.info(f"📝 Details: {json.dumps(details, indent=2, default=str)}")
        
        self.debug_data['database_operations'].append({
            'timestamp': datetime.now().isoformat(),
            'operation': operation_type,
            'details': details
        })
    
    def debug_processing_step(self, step_name, details=None, error=None):
        """Debug processing steps"""
        timestamp = datetime.now()
        logger.info(f"⚙️ PROCESSING STEP: {step_name}")
        
        if details:
            logger.info(f"📋 Details: {json.dumps(details, indent=2, default=str)}")
        
        if error:
            logger.error(f"❌ Error: {error}")
            self.debug_data['errors'].append({
                'timestamp': timestamp.isoformat(),
                'step': step_name,
                'error': str(error),
                'type': type(error).__name__
            })
        
        step_data = {
            'timestamp': timestamp.isoformat(),
            'step': step_name,
            'details': details
        }
        self.debug_data['processing_steps'].append(step_data)
    
    def debug_performance_metrics(self, step_name, duration):
        """Debug performance metrics"""
        logger.info(f"⏱️ PERFORMANCE: {step_name} took {duration:.3f} seconds")
        
        if 'step_times' not in self.debug_data['performance_metrics']:
            self.debug_data['performance_metrics']['step_times'] = {}
        
        self.debug_data['performance_metrics']['step_times'][step_name] = duration
    
    def get_remaining_uploads(self, user):
        """Get remaining uploads for user (mock implementation)"""
        # This would normally call the actual function
        try:
            # Try to import the actual function
            from app import get_remaining_uploads
            return get_remaining_uploads(user)
        except ImportError:
            # Fallback logic
            tier_rules = {
                'Iron': 3,
                'Bronze': 5,
                'Silver': 10,
                'Gold': 15,
                'Platinum': 25,
                'Emerald': 50,
                'Diamond': 100,
                'Saphir': 200,
                'Pearl': 500
            }
            user_tier = getattr(user, 'badge', 'Iron')
            total_uploads = getattr(user, 'total_uploads', 0)
            max_uploads = tier_rules.get(user_tier, 3)
            return max(0, max_uploads - total_uploads)
    
    def start_timing(self):
        """Start timing the upload process"""
        self.start_time = datetime.now()
        logger.info(f"🚀 Upload process started at {self.start_time}")
    
    def end_timing(self):
        """End timing and log total duration"""
        if self.start_time:
            end_time = datetime.now()
            duration = (end_time - self.start_time).total_seconds()
            logger.info(f"🏁 Upload process completed in {duration:.3f} seconds")
            self.debug_data['performance_metrics']['total_duration'] = duration
    
    def save_debug_report(self, filename="upload_debug_report.json"):
        """Save comprehensive debug report"""
        try:
            with open(filename, 'w') as f:
                json.dump(self.debug_data, f, indent=2, default=str)
            logger.info(f"📄 Debug report saved to {filename}")
        except Exception as e:
            logger.error(f"❌ Failed to save debug report: {e}")
    
    def wrap_upload_route(self, original_upload_route):
        """Wrap the original upload route with debugging"""
        def debugged_upload_route(username):
            self.start_timing()
            
            try:
                # Debug request data
                self.debug_request_data(request)
                
                # Debug user info
                user = getattr(request, 'current_user', None)
                self.debug_user_info(user)
                
                # Call original route with error catching
                try:
                    result = original_upload_route(username)
                    self.debug_processing_step("upload_route_success", {
                        "result_type": type(result).__name__,
                        "status_code": getattr(result, 'status_code', 200)
                    })
                    return result
                except Exception as e:
                    self.debug_processing_step("upload_route_error", {
                        "error_type": type(e).__name__,
                        "error_message": str(e)
                    }, error=e)
                    raise
                    
            finally:
                self.end_timing()
                self.save_debug_report()
        
        return debugged_upload_route

# Example usage decorator
def debug_upload_route(app):
    """Decorator to add debugging to upload route"""
    debugger = UploadDebugger(app)
    
    # Find and wrap the upload route
    for rule in app.url_map.iter_rules():
        if 'upload_track' in rule.rule:
            original_view_func = app.view_functions[rule.endpoint]
            app.view_functions[rule.endpoint] = debugger.wrap_upload_route(original_view_func)
            logger.info(f"🔍 Added debugging to route: {rule.rule}")
            break
    
    return debugger

# Standalone debug function
def debug_upload_manually():
    """Manual debug function for testing"""
    logger.info("🔍 STARTING MANUAL UPLOAD DEBUG")
    
    # Test file processing
    test_file = "/path/to/test/audio.mp3"  # Update with actual path
    if os.path.exists(test_file):
        debugger = UploadDebugger(None)
        debugger.debug_file_processing(test_file)
    
    logger.info("🏁 Manual debug completed")

if __name__ == "__main__":
    print("🔍 Upload Track Debug Script")
    print("This script provides comprehensive debugging for the upload_track route")
    print("\nUsage:")
    print("1. Import and use as decorator in your Flask app")
    print("2. Or run manual debug with: python debug_upload_track.py manual")
    
    if len(sys.argv) > 1 and sys.argv[1] == "manual":
        debug_upload_manually()
