"""
Job management routes module
Handles job creation, monitoring, and management
"""

from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from blockchain_models import db

# Create blueprint
job_management_bp = Blueprint('job_management', __name__, url_prefix='/jobs')


@job_management_bp.route('/', methods=['GET'])
@login_required
def job_dashboard():
    """Job management dashboard"""
    title = "MusicChain - Job Management"
    
    # Get all jobs
    all_jobs = get_all_jobs()
    
    # Get job statistics
    job_stats = get_job_statistics()
    
    # Get recent job executions
    recent_executions = get_recent_job_executions()
    
    return render_template(
        'job_dashboard.html',
        title=title,
        all_jobs=all_jobs,
        job_stats=job_stats,
        recent_executions=recent_executions
    )


@job_management_bp.route('/create', methods=['GET', 'POST'])
@login_required
def create_job():
    """Create a new scheduled job"""
    title = "MusicChain - Create Job"
    
    if request.method == 'POST':
        try:
            if not current_user.is_admin:
                return jsonify({'error': 'Unauthorized'}), 403
            
            # Get job parameters
            job_name = request.form.get('job_name', '').strip()
            job_function = request.form.get('job_function', '').strip()
            trigger_type = request.form.get('trigger_type', 'interval')
            
            # Get trigger parameters
            if trigger_type == 'interval':
                seconds = int(request.form.get('interval_seconds', 60))
                trigger = IntervalTrigger(seconds=seconds)
            elif trigger_type == 'cron':
                hour = int(request.form.get('cron_hour', 0))
                minute = int(request.form.get('cron_minute', 0))
                day = int(request.form.get('cron_day', '*'))
                month = int(request.form.get('cron_month', '*'))
                day_of_week = int(request.form.get('cron_day_of_week', '*'))
                trigger = CronTrigger(
                    hour=hour, minute=minute, day=day, 
                    month=month, day_of_week=day_of_week
                )
            else:
                return jsonify({'error': 'Invalid trigger type'}), 400
            
            # Create job
            job_id = create_scheduled_job(
                name=job_name,
                function=job_function,
                trigger=trigger
            )
            
            if job_id:
                return jsonify({
                    'success': True,
                    'job_id': job_id,
                    'message': f'Job {job_name} created successfully'
                })
            else:
                return jsonify({'error': 'Failed to create job'}), 500
                
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    
    # Get available job functions
    available_functions = get_available_job_functions()
    
    return render_template(
        'create_job.html',
        title=title,
        available_functions=available_functions
    )


@job_management_bp.route('/<job_id>', methods=['GET'])
@login_required
def job_details(job_id):
    """Get job details"""
    try:
        job = get_job_details(job_id)
        if not job:
            return render_template('job_not_found.html', title="Job Not Found")
        
        # Get job execution history
        execution_history = get_job_execution_history(job_id)
        
        return render_template(
            'job_details.html',
            title=f"Job Details - {job.get('name', job_id)}",
            job=job,
            execution_history=execution_history
        )
        
    except Exception as e:
        return render_template('error.html', title="Error", error=str(e))


@job_management_bp.route('/<job_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_job(job_id):
    """Edit existing job"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        job = get_job_details(job_id)
        if not job:
            return render_template('job_not_found.html', title="Job Not Found")
        
        if request.method == 'POST':
            # Update job parameters
            job_name = request.form.get('job_name', '').strip()
            trigger_type = request.form.get('trigger_type', 'interval')
            
            # Update trigger
            if trigger_type == 'interval':
                seconds = int(request.form.get('interval_seconds', 60))
                trigger = IntervalTrigger(seconds=seconds)
            elif trigger_type == 'cron':
                hour = int(request.form.get('cron_hour', 0))
                minute = int(request.form.get('cron_minute', 0))
                trigger = CronTrigger(hour=hour, minute=minute)
            
            # Update job
            success = update_job(job_id, name=job_name, trigger=trigger)
            
            if success:
                return jsonify({
                    'success': True,
                    'message': f'Job {job_name} updated successfully'
                })
            else:
                return jsonify({'error': 'Failed to update job'}), 500
        
        # Get available job functions
        available_functions = get_available_job_functions()
        
        return render_template(
            'edit_job.html',
            title=f"Edit Job - {job.get('name', job_id)}",
            job=job,
            available_functions=available_functions
        )
        
    except Exception as e:
        return render_template('error.html', title="Error", error=str(e))


@job_management_bp.route('/<job_id>/delete', methods=['POST'])
@login_required
def delete_job(job_id):
    """Delete a job"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        job = get_job_details(job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        # Delete job
        success = delete_scheduled_job(job_id)
        
        if success:
            return jsonify({
                'success': True,
                'message': f'Job {job_id} deleted successfully'
            })
        else:
            return jsonify({'error': 'Failed to delete job'}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@job_management_bp.route('/<job_id>/execute', methods=['POST'])
@login_required
def execute_job(job_id):
    """Execute a job immediately"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        job = get_job_details(job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        # Execute job
        success = execute_job_immediately(job_id)
        
        if success:
            return jsonify({
                'success': True,
                'message': f'Job {job_id} executed successfully'
            })
        else:
            return jsonify({'error': 'Failed to execute job'}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@job_management_bp.route('/<job_id>/toggle', methods=['POST'])
@login_required
def toggle_job(job_id):
    """Toggle job active/inactive status"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        job = get_job_details(job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        # Toggle job status
        new_status = not job.get('active', True)
        success = toggle_job_status(job_id, new_status)
        
        if success:
            status_text = 'activated' if new_status else 'deactivated'
            return jsonify({
                'success': True,
                'message': f'Job {job_id} {status_text}'
            })
        else:
            return jsonify({'error': 'Failed to toggle job'}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@job_management_bp.route('/api/list', methods=['GET'])
@login_required
def api_list_jobs():
    """API endpoint to list all jobs"""
    try:
        jobs = get_all_jobs()
        return jsonify({
            'success': True,
            'jobs': jobs,
            'total': len(jobs)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@job_management_bp.route('/api/<job_id>/status', methods=['GET'])
@login_required
def api_job_status(job_id):
    """API endpoint to get job status"""
    try:
        job = get_job_details(job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        return jsonify({
            'success': True,
            'job': job
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Helper functions
def get_all_jobs():
    """Get all scheduled jobs"""
    from flask import current_app
    
    if hasattr(current_app, '_background_scheduler'):
        jobs = current_app._background_scheduler.get_jobs()
        return [
            {
                'id': job.id,
                'name': job.name,
                'next_run_time': job.next_run_time.isoformat() if job.next_run_time else None,
                'trigger': str(job.trigger),
                'max_instances': job.max_instances,
                'coalesce': job.coalesce,
                'misfire_grace_time': job.misfire_grace_time,
                'active': not job.pending
            }
            for job in jobs
        ]
    else:
        return []


def get_job_statistics():
    """Get job execution statistics"""
    return {
        'total_jobs': len(get_all_jobs()),
        'active_jobs': len([job for job in get_all_jobs() if job.get('active', True)]),
        'paused_jobs': len([job for job in get_all_jobs() if not job.get('active', True)]),
        'last_execution': get_last_execution_time(),
        'total_executions_today': get_execution_count_today()
    }


def get_recent_job_executions(limit=20):
    """Get recent job executions"""
    # This would query job execution logs from database
    return []


def get_job_details(job_id):
    """Get detailed job information"""
    from flask import current_app
    
    if hasattr(current_app, '_background_scheduler'):
        jobs = current_app._background_scheduler.get_jobs()
        for job in jobs:
            if job.id == job_id:
                return {
                    'id': job.id,
                    'name': job.name,
                    'next_run_time': job.next_run_time.isoformat() if job.next_run_time else None,
                    'trigger': str(job.trigger),
                    'max_instances': job.max_instances,
                    'coalesce': job.coalesce,
                    'misfire_grace_time': job.misfire_grace_time,
                    'active': not job.pending,
                    'pending': job.pending
                }
    return None


def get_available_job_functions():
    """Get list of available job functions"""
    return [
        {
            'name': 'live_session_viewer_update_job',
            'description': 'Update live session viewers',
            'interval': '30 seconds'
        },
        {
            'name': 'refresh_scoreboard_job',
            'description': 'Refresh scoreboard data',
            'interval': '1 minute'
        },
        {
            'name': 'chunk_processing_job',
            'description': 'Process blockchain chunks',
            'interval': '2 minutes'
        },
        {
            'name': 'record_daily_effectificienty_job',
            'description': 'Record daily effectificienty',
            'interval': 'Daily at 23:59'
        }
    ]


def create_scheduled_job(name, function, trigger):
    """Create a new scheduled job"""
    from flask import current_app
    
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        
        # Get the actual function
        job_function = get_job_function(function)
        if not job_function:
            return None
        
        scheduler.add_job(
            job_function,
            trigger=trigger,
            id=f"custom_{name}_{datetime.utcnow().timestamp()}",
            name=name,
            replace_existing=True,
            max_instances=1,
            coalesce=True,
            misfire_grace_time=300
        )
        
        return name
    else:
        return None


def get_job_function(function_name):
    """Get job function by name"""
    from routes.scheduler.cron_tasks import (
        live_session_viewer_update_job,
        refresh_scoreboard_job,
        chunk_processing_job,
        record_daily_effectificienty_job
    )
    
    functions = {
        'live_session_viewer_update_job': live_session_viewer_update_job,
        'refresh_scoreboard_job': refresh_scoreboard_job,
        'chunk_processing_job': chunk_processing_job,
        'record_daily_effectificienty_job': record_daily_effectificienty_job
    }
    
    return functions.get(function_name)


def update_job(job_id, name=None, trigger=None):
    """Update an existing job"""
    from flask import current_app
    
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        
        # Remove existing job
        scheduler.remove_job(job_id)
        
        # Add updated job
        job_function = get_job_function_by_id(job_id)
        if job_function:
            scheduler.add_job(
                job_function,
                trigger=trigger or IntervalTrigger(seconds=60),
                id=job_id,
                name=name or job_id,
                replace_existing=True,
                max_instances=1,
                coalesce=True,
                misfire_grace_time=300
            )
            return True
    
    return False


def delete_scheduled_job(job_id):
    """Delete a scheduled job"""
    from flask import current_app
    
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        scheduler.remove_job(job_id)
        return True
    
    return False


def execute_job_immediately(job_id):
    """Execute a job immediately"""
    from flask import current_app
    
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        
        # Modify job to run now
        scheduler.modify_job(job_id, next_run_time=datetime.now())
        return True
    
    return False


def toggle_job_status(job_id, active):
    """Toggle job active/inactive status"""
    from flask import current_app
    
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        
        if active:
            scheduler.resume_job(job_id)
        else:
            scheduler.pause_job(job_id)
        
        return True
    
    return False


def get_job_execution_history(job_id, limit=50):
    """Get execution history for a specific job"""
    # This would query job execution logs from database
    return []


def get_last_execution_time():
    """Get time of last job execution"""
    # This would query job execution logs
    return datetime.utcnow()


def get_execution_count_today():
    """Get total job executions today"""
    # This would query job execution logs
    return 0


def get_job_function_by_id(job_id):
    """Get job function by job ID"""
    # This would map job ID to function
    return None
