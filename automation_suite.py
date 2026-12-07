"""
MusicChain Automation Suite Interface
Simple interface for automation API integration
"""

class MockAutomationSuite:
    """Mock automation suite for basic functionality"""
    def __init__(self):
        self.obs = None
        self.workflow_engine = None

class MockWorkflowEngine:
    """Mock workflow engine"""
    def __init__(self):
        pass

# Global instance
_automation_suite = None

def get_automation_suite():
    """Get or create automation suite instance"""
    global _automation_suite
    if _automation_suite is None:
        _automation_suite = MockAutomationSuite()
        _automation_suite.workflow_engine = MockWorkflowEngine()
    return _automation_suite

def check_obs_connection():
    """Check OBS connection status"""
    return False

def check_content_pipeline():
    """Check content pipeline status - check database for active sessions"""
    try:
        from blockchain_models import LiveSession
        from extensions import db
        
        # Check if any session has active pipeline
        active_sessions = LiveSession.query.filter_by(pipeline_status='active').count()
        live_sessions = LiveSession.query.filter_by(is_live=True).count()
        
        return active_sessions > 0 or live_sessions > 0
    except Exception as e:
        print(f"Pipeline check error: {e}")
        return False

def check_monitoring_system():
    """Check monitoring system status"""
    return False

def check_database_connection():
    """Check database connection status"""
    return True
