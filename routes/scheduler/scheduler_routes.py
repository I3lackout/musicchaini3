"""
Scheduler routes module
Handles background scheduler control and management
"""

from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from datetime import datetime
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from blockchain_models import db

# Create blueprint
scheduler_bp = Blueprint('scheduler', __name__, url_prefix='/scheduler')


@scheduler_bp.route('/dashboard', methods=['GET'])
@login_required
def scheduler_dashboard():
    """Scheduler control dashboard"""
    title = "MusicChain - Scheduler Dashboard"
    
    # Get scheduler status
    scheduler_status = get_scheduler_status()
    
    # Get active jobs
    active_jobs = get_active_jobs()
    
    # Get job history
    job_history = get_job_history()
    
    return render_template(
        'scheduler_dashboard.html',
        title=title,
        scheduler_status=scheduler_status,
        active_jobs=active_jobs,
        job_history=job_history
    )


@scheduler_bp.route('/status', methods=['GET'])
@login_required
def scheduler_status():
    """Get current scheduler status"""
    try:
        status = get_scheduler_status()
        return jsonify(status)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/start', methods=['POST'])
@login_required
def start_scheduler():
    """Start the background scheduler"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        from flask import current_app
        if hasattr(current_app, '_background_scheduler'):
            if current_app._background_scheduler.running:
                return jsonify({'error': 'Scheduler already running'}), 400
            
            current_app._background_scheduler.start()
            return jsonify({'success': True, 'message': 'Scheduler started'})
        else:
            return jsonify({'error': 'Scheduler not initialized'}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/stop', methods=['POST'])
@login_required
def stop_scheduler():
    """Stop the background scheduler"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        from flask import current_app
        if hasattr(current_app, '_background_scheduler'):
            if current_app._background_scheduler.running:
                current_app._background_scheduler.shutdown(wait=True)
                return jsonify({'success': True, 'message': 'Scheduler stopped'})
            else:
                return jsonify({'error': 'Scheduler not running'}), 400
        else:
            return jsonify({'error': 'Scheduler not initialized'}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/restart', methods=['POST'])
@login_required
def restart_scheduler():
    """Restart the background scheduler"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        # Stop first
        stop_result = stop_scheduler()
        
        # Then start
        start_result = start_scheduler()
        
        return jsonify({
            'success': True,
            'message': 'Scheduler restarted',
            'stop_result': stop_result.get_json(),
            'start_result': start_result.get_json()
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/jobs', methods=['GET'])
@login_required
def list_jobs():
    """List all scheduled jobs"""
    try:
        jobs = get_active_jobs()
        return jsonify({
            'success': True,
            'jobs': jobs,
            'total': len(jobs)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/job/<job_id>', methods=['GET'])
@login_required
def get_job_details(job_id):
    """Get details for a specific job"""
    try:
        job = get_job_by_id(job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        return jsonify({
            'success': True,
            'job': job
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/job/<job_id>/pause', methods=['POST'])
@login_required
def pause_job(job_id):
    """Pause a specific job"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        job = get_job_by_id(job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        from flask import current_app
        current_app._background_scheduler.pause_job(job_id)
        
        return jsonify({
            'success': True,
            'message': f'Job {job_id} paused'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/job/<job_id>/resume', methods=['POST'])
@login_required
def resume_job(job_id):
    """Resume a paused job"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        job = get_job_by_id(job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        from flask import current_app
        current_app._background_scheduler.resume_job(job_id)
        
        return jsonify({
            'success': True,
            'message': f'Job {job_id} resumed'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/job/<job_id>/remove', methods=['POST'])
@login_required
def remove_job(job_id):
    """Remove a specific job"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        job = get_job_by_id(job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        from flask import current_app
        current_app._background_scheduler.remove_job(job_id)
        
        return jsonify({
            'success': True,
            'message': f'Job {job_id} removed'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/job/<job_id>/run-now', methods=['POST'])
@login_required
def run_job_now(job_id):
    """Run a job immediately"""
    try:
        if not current_user.is_admin:
            return jsonify({'error': 'Unauthorized'}), 403
        
        job = get_job_by_id(job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        
        from flask import current_app
        current_app._background_scheduler.modify_job(job_id, next_run_time=datetime.now())
        
        return jsonify({
            'success': True,
            'message': f'Job {job_id} scheduled to run now'
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@scheduler_bp.route('/logs', methods=['GET'])
@login_required
def scheduler_logs():
    """Get scheduler logs"""
    try:
        logs = get_scheduler_logs(limit=100)
        return jsonify({
            'success': True,
            'logs': logs,
            'total': len(logs)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Helper functions
def get_scheduler_status():
    """Get current scheduler status"""
    from flask import current_app
    
    if hasattr(current_app, '_background_scheduler'):
        scheduler = current_app._background_scheduler
        return {
            'running': scheduler.running,
            'state': scheduler.state,
            'job_count': len(scheduler.get_jobs()),
            'next_run_time': scheduler.get_jobs()[0].next_run_time.isoformat() if scheduler.get_jobs() else None
        }
    else:
        return {
            'running': False,
            'state': 'NOT_INITIALIZED',
            'job_count': 0,
            'next_run_time': None
        }


def get_active_jobs():
    """Get list of active jobs"""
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
                'misfire_grace_time': job.misfire_grace_time
            }
            for job in jobs
        ]
    else:
        return []


def get_job_history():
    """Get job execution history"""
    # This would query job execution logs from database
    return []


def get_job_by_id(job_id):
    """Get job by ID"""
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
                    'pending': job.pending
                }
    return None


def get_scheduler_logs(limit=100):
    """Get scheduler execution logs"""
    # This would query log files or database for scheduler logs
    return [
        {
            'timestamp': datetime.utcnow().isoformat(),
            'level': 'INFO',
            'message': 'Sample log message',
            'job_id': 'SampleJob'
        }
        for _ in range(min(limit, 10))
    ]

