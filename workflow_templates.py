#!/usr/bin/env python3
"""
MusicChain Workflow Automation Templates
Pre-built workflow templates for common live session scenarios
"""

import json
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from dataclasses import dataclass, asdict
from pathlib import Path
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class WorkflowStep:
    name: str
    action: str
    parameters: Dict
    delay_seconds: int = 0
    retry_count: int = 0
    max_retries: int = 3
    on_failure: str = "stop"  # "stop", "continue", "retry"

@dataclass
class WorkflowTemplate:
    name: str
    description: str
    category: str
    steps: List[WorkflowStep]
    triggers: List[str]
    variables: Dict

class WorkflowEngine:
    """Execute and manage workflow templates"""
    
    def __init__(self, automation_suite):
        self.automation_suite = automation_suite
        self.active_workflows = {}
        self.workflow_history = []
        self.templates = {}
        
        # Load default templates
        self._load_default_templates()
    
    def _load_default_templates(self):
        """Load default workflow templates"""
        # Daily Music Show Template
        daily_show = WorkflowTemplate(
            name="Daily Music Show",
            description="Automated daily music show with intro, live performance, and outro",
            category="music",
            triggers=["schedule", "manual"],
            variables={
                "show_title": "Daily Music Show",
                "duration_minutes": 120,
                "auto_record": True,
                "enable_chat": True,
                "enable_tips": True
            },
            steps=[
                WorkflowStep(
                    name="Create Session",
                    action="create_session",
                    parameters={
                        "title": "{show_title}",
                        "description": "Daily dose of amazing music",
                        "session_type": "music",
                        "auto_record": "{auto_record}",
                        "enable_chat": "{enable_chat}",
                        "enable_tips": "{enable_tips}"
                    }
                ),
                WorkflowStep(
                    name="Setup OBS Scenes",
                    action="setup_obs_scenes",
                    parameters={
                        "scenes": ["Starting Soon", "Live Show", "Ending Soon"]
                    },
                    delay_seconds=30
                ),
                WorkflowStep(
                    name="Switch to Starting Scene",
                    action="switch_obs_scene",
                    parameters={"scene": "Starting Soon"},
                    delay_seconds=10
                ),
                WorkflowStep(
                    name="Start Countdown",
                    action="start_countdown",
                    parameters={"seconds": 300},
                    delay_seconds=5
                ),
                WorkflowStep(
                    name="Switch to Live Scene",
                    action="switch_obs_scene",
                    parameters={"scene": "Live Show"},
                    delay_seconds=300
                ),
                WorkflowStep(
                    name="Start Streaming",
                    action="start_streaming",
                    parameters={},
                    delay_seconds=5
                ),
                WorkflowStep(
                    name="Start Monitoring",
                    action="start_monitoring",
                    parameters={"session_id": "{session_id}"},
                    delay_seconds=10
                ),
                WorkflowStep(
                    name="Auto-advance Tracks",
                    action="auto_advance_tracks",
                    parameters={"interval_minutes": 5},
                    delay_seconds=60
                ),
                WorkflowStep(
                    name="End Session",
                    action="end_session",
                    parameters={"session_id": "{session_id}"},
                    delay_seconds=7200  # 2 hours
                )
            ]
        )
        
        # Weekly Podcast Template
        weekly_podcast = WorkflowTemplate(
            name="Weekly Podcast",
            description="Weekly podcast with guest management and recording",
            category="podcast",
            triggers=["schedule", "manual"],
            variables={
                "podcast_title": "Weekly Music Podcast",
                "duration_minutes": 60,
                "record_audio_only": False,
                "guest_notification": True
            },
            steps=[
                WorkflowStep(
                    name="Create Session",
                    action="create_session",
                    parameters={
                        "title": "{podcast_title}",
                        "description": "Weekly discussion about music",
                        "session_type": "talk",
                        "auto_record": True,
                        "enable_chat": True,
                        "enable_tips": False
                    }
                ),
                WorkflowStep(
                    name="Notify Guests",
                    action="notify_guests",
                    parameters={"message": "Podcast starting in 30 minutes"},
                    delay_seconds=1800
                ),
                WorkflowStep(
                    name="Setup Recording",
                    action="setup_recording",
                    parameters={"audio_only": "{record_audio_only}"},
                    delay_seconds=60
                ),
                WorkflowStep(
                    name="Start Session",
                    action="start_streaming",
                    parameters={},
                    delay_seconds=30
                ),
                WorkflowStep(
                    name="Record Podcast",
                    action="monitor_recording",
                    parameters={"duration_minutes": "{duration_minutes}"},
                    delay_seconds=10
                ),
                WorkflowStep(
                    name="Process Recording",
                    action="process_recording",
                    parameters={"add_intro": True, "add_outro": True},
                    delay_seconds=3600
                ),
                WorkflowStep(
                    name="Publish Episode",
                    action="publish_episode",
                    parameters={"platforms": ["youtube", "spotify"]},
                    delay_seconds=1800
                )
            ]
        )
        
        # DJ Set Template
        dj_set = WorkflowTemplate(
            name="DJ Set",
            description="Automated DJ set with visual effects and track mixing",
            category="dj",
            triggers=["schedule", "manual"],
            variables={
                "set_title": "Weekend DJ Set",
                "duration_minutes": 180,
                "visual_effects": True,
                "beat_sync": True
            },
            steps=[
                WorkflowStep(
                    name="Create Session",
                    action="create_session",
                    parameters={
                        "title": "{set_title}",
                        "description": "Non-stop music mix",
                        "session_type": "dj",
                        "auto_record": True,
                        "enable_chat": True,
                        "enable_tips": True
                    }
                ),
                WorkflowStep(
                    name="Load Track Queue",
                    action="load_track_queue",
                    parameters={"playlist": "dj_set_playlist.json"},
                    delay_seconds=30
                ),
                WorkflowStep(
                    name="Setup Visual Effects",
                    action="setup_visual_effects",
                    parameters={"beat_sync": "{beat_sync}"},
                    delay_seconds=60
                ),
                WorkflowStep(
                    name="Start Mixing",
                    action="start_streaming",
                    parameters={},
                    delay_seconds=30
                ),
                WorkflowStep(
                    name="Auto-transition Tracks",
                    action="auto_transition",
                    parameters={"crossfade_seconds": 5},
                    delay_seconds=300
                ),
                WorkflowStep(
                    name="Cycle Visual Effects",
                    action="cycle_visuals",
                    parameters={"interval_minutes": 10},
                    delay_seconds=600
                ),
                WorkflowStep(
                    name="End Set",
                    action="end_session",
                    parameters={"session_id": "{session_id}"},
                    delay_seconds=10800  # 3 hours
                )
            ]
        )
        
        # Tutorial Session Template
        tutorial = WorkflowTemplate(
            name="Tutorial Session",
            description="Educational tutorial with screen sharing and Q&A",
            category="education",
            triggers=["manual"],
            variables={
                "tutorial_title": "Music Production Tutorial",
                "duration_minutes": 90,
                "screen_share": True,
                "qa_enabled": True
            },
            steps=[
                WorkflowStep(
                    name="Create Session",
                    action="create_session",
                    parameters={
                        "title": "{tutorial_title}",
                        "description": "Learn music production techniques",
                        "session_type": "tutorial",
                        "auto_record": True,
                        "enable_chat": True,
                        "enable_tips": True
                    }
                ),
                WorkflowStep(
                    name="Setup Screen Share",
                    action="setup_screen_share",
                    parameters={"window": "DAW Software"},
                    delay_seconds=30
                ),
                WorkflowStep(
                    name="Display Tutorial Materials",
                    action="display_materials",
                    parameters={"files": ["slides.pdf", "examples.zip"]},
                    delay_seconds=60
                ),
                WorkflowStep(
                    name="Start Tutorial",
                    action="start_streaming",
                    parameters={},
                    delay_seconds=30
                ),
                WorkflowStep(
                    name="Monitor Q&A",
                    action="monitor_qa",
                    parameters={"enabled": "{qa_enabled}"},
                    delay_seconds=300
                ),
                WorkflowStep(
                    name="Save Recording",
                    action="save_recording",
                    parameters={"add_chapter_markers": True},
                    delay_seconds=5400
                )
            ]
        )
        
        # Emergency Stream Template
        emergency_stream = WorkflowTemplate(
            name="Emergency Stream",
            description="Quick emergency stream with minimal setup",
            category="emergency",
            triggers=["manual"],
            variables={
                "stream_title": "Emergency Broadcast",
                "quick_setup": True,
                "minimal_overlays": True
            },
            steps=[
                WorkflowStep(
                    name="Quick Session Create",
                    action="create_session",
                    parameters={
                        "title": "{stream_title}",
                        "description": "Emergency broadcast",
                        "session_type": "emergency",
                        "auto_record": True,
                        "enable_chat": True,
                        "enable_tips": False
                    }
                ),
                WorkflowStep(
                    name="Minimal OBS Setup",
                    action="minimal_obs_setup",
                    parameters={"overlays": "{minimal_overlays}"},
                    delay_seconds=10
                ),
                WorkflowStep(
                    name="Start Emergency Stream",
                    action="start_streaming",
                    parameters={},
                    delay_seconds=5
                ),
                WorkflowStep(
                    name="Emergency Notifications",
                    action="send_emergency_alerts",
                    parameters={"channels": ["discord", "twitter"]},
                    delay_seconds=30
                )
            ]
        )
        
        # Add templates to registry
        self.templates[daily_show.name] = daily_show
        self.templates[weekly_podcast.name] = weekly_podcast
        self.templates[dj_set.name] = dj_set
        self.templates[tutorial.name] = tutorial
        self.templates[emergency_stream.name] = emergency_stream
    
    def execute_workflow(self, template_name: str, variables: Dict = None) -> str:
        """Execute a workflow template"""
        if template_name not in self.templates:
            raise ValueError(f"Template '{template_name}' not found")
        
        template = self.templates[template_name]
        
        # Merge template variables with provided variables
        merged_variables = template.variables.copy()
        if variables:
            merged_variables.update(variables)
        
        # Create workflow instance
        workflow_id = f"{template_name}_{int(time.time())}"
        workflow_instance = {
            'id': workflow_id,
            'template': template,
            'variables': merged_variables,
            'current_step': 0,
            'status': 'running',
            'start_time': datetime.now(),
            'completed_steps': [],
            'failed_steps': []
        }
        
        self.active_workflows[workflow_id] = workflow_instance
        
        # Start workflow execution in separate thread
        execution_thread = threading.Thread(
            target=self._execute_workflow_steps,
            args=(workflow_id,),
            daemon=True
        )
        execution_thread.start()
        
        logger.info(f"Started workflow: {workflow_id}")
        return workflow_id
    
    def _execute_workflow_steps(self, workflow_id: str):
        """Execute workflow steps"""
        workflow = self.active_workflows.get(workflow_id)
        if not workflow:
            return
        
        template = workflow['template']
        variables = workflow['variables']
        
        try:
            for i, step in enumerate(template.steps):
                workflow['current_step'] = i
                
                # Substitute variables in step parameters
                step_parameters = self._substitute_variables(step.parameters, variables)
                
                # Execute step
                success = self._execute_step(step.action, step_parameters)
                
                if success:
                    workflow['completed_steps'].append(step.name)
                    logger.info(f"Workflow {workflow_id} step completed: {step.name}")
                else:
                    workflow['failed_steps'].append(step.name)
                    logger.error(f"Workflow {workflow_id} step failed: {step.name}")
                    
                    # Handle failure based on step configuration
                    if step.on_failure == "stop":
                        break
                    elif step.on_failure == "retry" and step.retry_count < step.max_retries:
                        step.retry_count += 1
                        i -= 1  # Retry current step
                        time.sleep(5)  # Wait before retry
                    elif step.on_failure == "continue":
                        continue
                
                # Delay before next step
                if step.delay_seconds > 0:
                    time.sleep(step.delay_seconds)
            
            # Mark workflow as completed
            workflow['status'] = 'completed'
            workflow['end_time'] = datetime.now()
            
            # Move to history
            self.workflow_history.append(workflow)
            del self.active_workflows[workflow_id]
            
            logger.info(f"Workflow completed: {workflow_id}")
            
        except Exception as e:
            workflow['status'] = 'failed'
            workflow['error'] = str(e)
            logger.error(f"Workflow {workflow_id} failed: {e}")
    
    def _substitute_variables(self, parameters: Dict, variables: Dict) -> Dict:
        """Substitute variables in parameters"""
        substituted = {}
        
        for key, value in parameters.items():
            if isinstance(value, str) and value.startswith('{') and value.endswith('}'):
                var_name = value[1:-1]
                substituted[key] = variables.get(var_name, value)
            else:
                substituted[key] = value
        
        return substituted
    
    def _execute_step(self, action: str, parameters: Dict) -> bool:
        """Execute individual workflow step"""
        try:
            # Map actions to automation suite methods
            action_map = {
                'create_session': self.automation_suite.api.create_session,
                'setup_obs_scenes': self.automation_suite.obs.setup_musicchain_scenes,
                'switch_obs_scene': self.automation_suite.obs.switch_scene,
                'start_countdown': self.automation_suite.obs.start_countdown,
                'start_streaming': self.automation_suite.obs.start_streaming,
                'start_monitoring': self.automation_suite.monitor.start_monitoring,
                'end_session': self._end_session,
                'notify_guests': self._notify_guests,
                'setup_recording': self._setup_recording,
                'load_track_queue': self._load_track_queue,
                'setup_visual_effects': self._setup_visual_effects,
                'setup_screen_share': self._setup_screen_share,
                'minimal_obs_setup': self._minimal_obs_setup,
                'send_emergency_alerts': self._send_emergency_alerts
            }
            
            if action in action_map:
                return action_map[action](**parameters)
            else:
                logger.warning(f"Unknown action: {action}")
                return False
                
        except Exception as e:
            logger.error(f"Error executing action {action}: {e}")
            return False
    
    def _end_session(self, session_id: int) -> bool:
        """End live session"""
        # Implementation would call API to end session
        return True
    
    def _notify_guests(self, message: str) -> bool:
        """Notify guests"""
        # Implementation would send notifications to guests
        return True
    
    def _setup_recording(self, audio_only: bool = False) -> bool:
        """Setup recording"""
        # Implementation would configure recording settings
        return True
    
    def _load_track_queue(self, playlist: str) -> bool:
        """Load track queue"""
        # Implementation would load playlist
        return True
    
    def _setup_visual_effects(self, beat_sync: bool = True) -> bool:
        """Setup visual effects"""
        # Implementation would setup OBS visual effects
        return True
    
    def _setup_screen_share(self, window: str) -> bool:
        """Setup screen sharing"""
        # Implementation would setup screen capture
        return True
    
    def _minimal_obs_setup(self, overlays: bool = True) -> bool:
        """Minimal OBS setup for emergency"""
        # Implementation would do minimal OBS configuration
        return True
    
    def _send_emergency_alerts(self, channels: List[str]) -> bool:
        """Send emergency alerts"""
        # Implementation would send emergency notifications
        return True
    
    def get_workflow_status(self, workflow_id: str) -> Optional[Dict]:
        """Get workflow execution status"""
        workflow = self.active_workflows.get(workflow_id)
        if workflow:
            return {
                'id': workflow['id'],
                'template_name': workflow['template'].name,
                'status': workflow['status'],
                'current_step': workflow['current_step'],
                'total_steps': len(workflow['template'].steps),
                'completed_steps': len(workflow['completed_steps']),
                'failed_steps': len(workflow['failed_steps']),
                'start_time': workflow['start_time'].isoformat(),
                'progress': (workflow['current_step'] / len(workflow['template'].steps)) * 100
            }
        return None
    
    def list_templates(self) -> List[Dict]:
        """List available workflow templates"""
        return [
            {
                'name': template.name,
                'description': template.description,
                'category': template.category,
                'triggers': template.triggers,
                'step_count': len(template.steps)
            }
            for template in self.templates.values()
        ]
    
    def save_template(self, template: WorkflowTemplate, filename: str):
        """Save workflow template to file"""
        template_data = {
            'name': template.name,
            'description': template.description,
            'category': template.category,
            'triggers': template.triggers,
            'variables': template.variables,
            'steps': [asdict(step) for step in template.steps]
        }
        
        with open(filename, 'w') as f:
            json.dump(template_data, f, indent=2)
        
        logger.info(f"Template saved: {filename}")
    
    def load_template(self, filename: str) -> WorkflowTemplate:
        """Load workflow template from file"""
        with open(filename, 'r') as f:
            template_data = json.load(f)
        
        steps = [
            WorkflowStep(**step_data)
            for step_data in template_data['steps']
        ]
        
        template = WorkflowTemplate(
            name=template_data['name'],
            description=template_data['description'],
            category=template_data['category'],
            triggers=template_data['triggers'],
            variables=template_data['variables'],
            steps=steps
        )
        
        self.templates[template.name] = template
        logger.info(f"Template loaded: {template.name}")
        return template

# Example usage
if __name__ == "__main__":
    # Mock automation suite for testing
    class MockAutomationSuite:
        def __init__(self):
            self.api = MockAPI()
            self.obs = MockOBS()
            self.monitor = MockMonitor()
    
    class MockAPI:
        def create_session(self, **kwargs):
            print(f"Creating session: {kwargs}")
            return 123
    
    class MockOBS:
        def setup_musicchain_scenes(self, **kwargs):
            print(f"Setting up OBS scenes: {kwargs}")
            return True
        
        def switch_scene(self, scene):
            print(f"Switching to scene: {scene}")
            return True
        
        def start_countdown(self, seconds):
            print(f"Starting countdown: {seconds} seconds")
            return True
        
        def start_streaming(self):
            print("Starting streaming")
            return True
    
    class MockMonitor:
        def start_monitoring(self, session_id):
            print(f"Starting monitoring for session: {session_id}")
            return True
    
    # Initialize workflow engine
    automation_suite = MockAutomationSuite()
    workflow_engine = WorkflowEngine(automation_suite)
    
    # List available templates
    templates = workflow_engine.list_templates()
    print("Available templates:")
    for template in templates:
        print(f"  - {template['name']}: {template['description']}")
    
    # Execute a workflow
    print("\nExecuting Daily Music Show workflow...")
    workflow_id = workflow_engine.execute_workflow("Daily Music Show", {
        "show_title": "Test Daily Show",
        "duration_minutes": 60
    })
    
    # Monitor workflow progress
    import time
    for i in range(10):
        status = workflow_engine.get_workflow_status(workflow_id)
        if status:
            print(f"Progress: {status['progress']:.1f}% - Step {status['current_step']}/{status['total_steps']}")
        time.sleep(2)
    
    print("Workflow execution completed!")
