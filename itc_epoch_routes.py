"""
ITC Epoch System Flask Routes

Routes for the dual-sided ITC block system:
- Left side: Pentablock ITC generation (source entries)
- Right side: Governance allocations (allocation entries)
"""

from flask import Blueprint, render_template, request, jsonify, flash, redirect, url_for, current_app
from flask_login import login_required, current_user
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from itc_epoch_system import (
    ITCEpochBlock, ITCSourceEntry, ITCAllocationEntry, ITCEpochManager,
    ALLOCATION_TYPES, SOURCE_TYPES, AllocationType
)
from pentablock_itc_bridge import (
    pentablock_itc_bridge, auto_process_pentablocks,
    create_governance_allocation, execute_governance_allocation,
    get_itc_epoch_dashboard, GOVERNANCE_ALLOCATION_PRESETS,
    create_preset_allocation
)
from blockchain_models import User, MusicChain, db
import json


# Create blueprint
itc_epoch_bp = Blueprint('itc_epoch', __name__, url_prefix='/itc-epoch')

VALID_RECIPIENT_TYPES = {'user', 'pool', 'burn', 'contract', 'ops_wallet'}


def _admin_redirect():
    """Redirect non-admin users to the home route cleanly."""
    flash("Admin access required", "danger")
    if 'index' in current_app.view_functions:
        return redirect(url_for('index'))
    if 'main.index' in current_app.view_functions:
        return redirect(url_for('main.index'))
    return redirect('/')


def _allocation_type_labels():
    """Return mapping of allocation type keys to human-readable display names."""
    return {
        key: AllocationType.get_display_name(key)
        for key in ALLOCATION_TYPES.keys()
    }


def _parse_datetime_local(value):
    """Parse HTML datetime-local inputs with or without seconds."""
    if not value:
        raise ValueError("Missing datetime value")
    for fmt in ('%Y-%m-%dT%H:%M', '%Y-%m-%dT%H:%M:%S'):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return datetime.fromisoformat(value)


@itc_epoch_bp.route('/')
@login_required
def index():
    """Redirect /itc-epoch/ to the main ITC epoch dashboard."""
    if not current_user.is_admin:
        return _admin_redirect()
    return redirect(url_for('itc_epoch.dashboard'))


@itc_epoch_bp.route('/dashboard')
@login_required
def dashboard():
    """Main ITC epoch dashboard"""
    if not current_user.is_admin:
        return _admin_redirect()
    
    dashboard_data = get_itc_epoch_dashboard()
    
    return render_template('itc_epoch_dashboard.html',
                         dashboard_data=dashboard_data,
                         allocation_types=_allocation_type_labels(),
                         source_types=SOURCE_TYPES,
                         title="🏛️ ITC Epoch Dashboard")


@itc_epoch_bp.route('/epochs')
@login_required
def epochs():
    """View all ITC epochs"""
    if not current_user.is_admin:
        return _admin_redirect()
    
    epochs = ITCEpochBlock.query.order_by(ITCEpochBlock.created_at.desc()).all()
    
    return render_template('itc_epochs.html',
                         epochs=epochs,
                         title="🏛️ ITC Epochs")


@itc_epoch_bp.route('/epoch/<epoch_id>')
@login_required
def epoch_detail(epoch_id):
    """View detailed epoch information"""
    if not current_user.is_admin:
        return _admin_redirect()
    
    epoch_summary = ITCEpochManager.get_epoch_summary(epoch_id)
    
    if not epoch_summary:
        flash("Epoch not found", "danger")
        return redirect(url_for('itc_epoch.epochs'))
    
    return render_template('itc_epoch_detail.html',
                         epoch_summary=epoch_summary,
                         title=f"🏛️ Epoch {epoch_id}")


@itc_epoch_bp.route('/create-epoch', methods=['GET', 'POST'])
@login_required
def create_epoch():
    """Create a new ITC epoch"""
    if not current_user.is_admin:
        return _admin_redirect()
    
    if request.method == 'POST':
        try:
            time_start = _parse_datetime_local(request.form.get('time_start'))
            time_end = _parse_datetime_local(request.form.get('time_end'))
            if time_end <= time_start:
                raise ValueError("End time must be after start time")
            notes = request.form.get('notes', '')
            
            epoch = ITCEpochManager.create_epoch(time_start, time_end, current_user.id)
            epoch.notes = notes
            db.session.commit()
            
            flash(f"✅ Created ITC epoch: {epoch.epoch_id}", "success")
            return redirect(url_for('itc_epoch.epoch_detail', epoch_id=epoch.epoch_id))
            
        except Exception as e:
            db.session.rollback()
            flash(f"❌ Error creating epoch: {str(e)}", "danger")
    
    # Get current treasury balance
    musicchain = MusicChain.query.first()
    treasury_balance = musicchain.musicchain_balance_itc if musicchain else 0.0
    
    return render_template('create_itc_epoch.html',
                         title="🏛️ Create ITC Epoch",
                         treasury_balance=treasury_balance)


@itc_epoch_bp.route('/process-pentablocks', methods=['POST'])
@login_required
def process_pentablocks():
    """Process recent pentablocks for ITC generation"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Admin access required'})
    
    try:
        hours_back = int(request.form.get('hours_back', 24))
        processed = auto_process_pentablocks(hours_back)
        
        return jsonify({
            'success': True,
            'message': f'Processed {processed} pentablocks',
            'processed_count': processed
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})


@itc_epoch_bp.route('/create-allocation', methods=['GET', 'POST'])
@login_required
def create_allocation():
    """Create a governance allocation"""
    if not current_user.is_admin:
        return _admin_redirect()

    selected_epoch_id = request.args.get('epoch_id', '').strip()
    selected_allocation_type = request.args.get('allocation_type', '').strip()

    if request.method == 'POST':
        epoch_id = (request.form.get('epoch_id') or '').strip()
        allocation_type = (request.form.get('allocation_type') or '').strip()
        recipient_type = (request.form.get('recipient_type') or 'pool').strip()
        selected_epoch_id = epoch_id
        selected_allocation_type = allocation_type

        try:
            if not epoch_id:
                raise ValueError("Please select an epoch")
            if not allocation_type or allocation_type not in ALLOCATION_TYPES:
                raise ValueError("Please select a valid allocation type")
            if recipient_type not in VALID_RECIPIENT_TYPES:
                raise ValueError(f"Invalid recipient type: {recipient_type}")

            raw_amount = request.form.get('amount_itc')
            try:
                amount_itc = Decimal(str(raw_amount))
            except (InvalidOperation, TypeError):
                raise ValueError("Invalid ITC amount")
            if amount_itc <= 0:
                raise ValueError("Amount must be greater than zero")

            epoch = ITCEpochBlock.query.filter_by(epoch_id=epoch_id).first()
            if not epoch:
                raise ValueError(f"Epoch {epoch_id} not found")
            if epoch.status not in ['open', 'closed', 'proposed']:
                raise ValueError(f"Epoch {epoch_id} ({epoch.status}) cannot accept allocations")

            available_itc = Decimal(str(epoch.itc_in_total)) - Decimal(str(epoch.itc_out_total))
            if amount_itc > available_itc:
                raise ValueError(f"Amount ({amount_itc} ITC) exceeds available ITC ({available_itc} ITC)")

            recipient_id = (request.form.get('recipient_id') or '').strip() or None

            meta_json = {}
            for field in ('title', 'description', 'notes', 'proposal_id'):
                val = (request.form.get(field) or '').strip()
                if val:
                    meta_json[field] = val

            allocation = create_governance_allocation(
                epoch_id, allocation_type, recipient_type, amount_itc, recipient_id, json.dumps(meta_json)
            )

            if allocation:
                if meta_json.get('proposal_id'):
                    allocation.proposal_id = meta_json['proposal_id']
                    db.session.commit()
                flash(f"✅ Created allocation: {allocation_type} - {amount_itc} ITC", "success")
                return redirect(url_for('itc_epoch.epoch_detail', epoch_id=epoch_id))
            else:
                flash("❌ Failed to create allocation", "danger")

        except Exception as e:
            db.session.rollback()
            flash(f"❌ Error creating allocation: {str(e)}", "danger")

    # Get available epochs for allocation (open, closed, or proposed epochs with available ITC)
    available_epochs = []
    epochs = ITCEpochBlock.query.order_by(ITCEpochBlock.created_at.desc()).all()

    for epoch in epochs:
        if epoch.status in ['open', 'closed', 'proposed']:
            available_itc = epoch.itc_in_total - epoch.itc_out_total
            if available_itc > 0:
                available_epochs.append(epoch)

    return render_template('create_allocation.html',
                         available_epochs=available_epochs,
                         allocation_types=_allocation_type_labels(),
                         selected_epoch_id=selected_epoch_id,
                         selected_allocation_type=selected_allocation_type,
                         title="🏛️ Create Allocation")


@itc_epoch_bp.route('/create-preset-allocation', methods=['POST'])
@login_required
def create_preset_allocation_route():
    """Create a preset governance allocation"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Admin access required'})
    
    try:
        epoch_id = request.form.get('epoch_id')
        preset_name = request.form.get('preset_name')
        amount_itc = Decimal(request.form.get('amount_itc'))
        recipient_id = request.form.get('recipient_id') if request.form.get('recipient_id') else None
        
        allocation = create_preset_allocation(epoch_id, preset_name, amount_itc, recipient_id)
        
        if allocation:
            return jsonify({
                'success': True,
                'message': f'Created preset allocation: {preset_name}',
                'allocation_id': allocation.id
            })
        else:
            return jsonify({'success': False, 'message': 'Failed to create allocation'})
            
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})


@itc_epoch_bp.route('/approve-allocation/<int:allocation_id>', methods=['POST'])
@login_required
def approve_allocation(allocation_id):
    """Approve a proposed governance allocation"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Admin access required'})

    try:
        allocation = ITCAllocationEntry.query.get(allocation_id)
        if not allocation:
            return jsonify({'success': False, 'message': 'Allocation not found'})
        if allocation.status != 'proposed':
            return jsonify({'success': False, 'message': f'Allocation is {allocation.status}, cannot approve'})

        allocation.status = 'approved'
        db.session.commit()
        return jsonify({
            'success': True,
            'message': f'Approved allocation {allocation_id}'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})


@itc_epoch_bp.route('/execute-allocation/<int:allocation_id>', methods=['POST'])
@login_required
def execute_allocation(allocation_id):
    """Execute a governance allocation"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Admin access required'})
    
    try:
        success = execute_governance_allocation(allocation_id)
        
        if success:
            return jsonify({
                'success': True,
                'message': f'Executed allocation {allocation_id}'
            })
        else:
            return jsonify({'success': False, 'message': 'Failed to execute allocation'})
            
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})


@itc_epoch_bp.route('/close-epoch/<epoch_id>', methods=['POST'])
@login_required
def close_epoch(epoch_id):
    """Close an ITC epoch for inflow"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Admin access required'})
    
    try:
        epoch = ITCEpochBlock.query.filter_by(epoch_id=epoch_id).first()
        if not epoch:
            return jsonify({'success': False, 'message': 'Epoch not found'})
        
        if epoch.status != 'open':
            return jsonify({'success': False, 'message': f'Epoch is {epoch.status}, cannot close'})
        
        epoch.close_epoch()
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Closed epoch {epoch_id}',
            'itc_in_total': float(epoch.itc_in_total)
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})


@itc_epoch_bp.route('/finalize-epoch/<epoch_id>', methods=['POST'])
@login_required
def finalize_epoch(epoch_id):
    """Finalize an ITC epoch"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'message': 'Admin access required'})
    
    try:
        epoch = ITCEpochBlock.query.filter_by(epoch_id=epoch_id).first()
        if not epoch:
            return jsonify({'success': False, 'message': 'Epoch not found'})
        
        if epoch.status not in ['closed', 'approved']:
            return jsonify({'success': False, 'message': f'Epoch is {epoch.status}, cannot finalize (must be closed or approved)'})
        
        epoch.finalize()
        
        return jsonify({
            'success': True,
            'message': f'Finalized epoch {epoch_id}',
            'treasury_balance_after': float(epoch.treasury_balance_after)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'})


@itc_epoch_bp.route('/api/dashboard')
@login_required
def api_dashboard():
    """API endpoint for dashboard data"""
    if not current_user.is_admin:
        return jsonify({'error': 'Admin access required'})
    
    return jsonify(get_itc_epoch_dashboard())


@itc_epoch_bp.route('/api/epoch/<epoch_id>')
@login_required
def api_epoch_detail(epoch_id):
    """API endpoint for epoch detail"""
    if not current_user.is_admin:
        return jsonify({'error': 'Admin access required'})
    
    epoch_summary = ITCEpochManager.get_epoch_summary(epoch_id)
    
    if not epoch_summary:
        return jsonify({'error': 'Epoch not found'})
    
    return jsonify(epoch_summary)


@itc_epoch_bp.route('/api/treasury-status')
@login_required
def api_treasury_status():
    """API endpoint for treasury status"""
    if not current_user.is_admin:
        return jsonify({'error': 'Admin access required'})
    
    musicchain = MusicChain.query.first()
    if not musicchain:
        return jsonify({'error': 'Treasury not found'})
    
    # Get current epoch
    current_epoch = ITCEpochManager.get_current_epoch()
    
    return jsonify({
        'treasury_balance': float(musicchain.musicchain_balance_itc),
        'last_updated': musicchain.last_updated.isoformat() if musicchain.last_updated else None,
        'current_epoch': current_epoch.to_dict() if current_epoch else None
    })


@itc_epoch_bp.route('/api/allocation-presets')
@login_required
def api_allocation_presets():
    """API endpoint for allocation presets"""
    if not current_user.is_admin:
        return jsonify({'error': 'Admin access required'})
    
    return jsonify(GOVERNANCE_ALLOCATION_PRESETS)


@itc_epoch_bp.route('/visual')
@login_required
def visual_dashboard():
    """Visual dashboard for ITC epoch system"""
    if not current_user.is_admin:
        return _admin_redirect()
    
    dashboard_data = get_itc_epoch_dashboard()
    
    return render_template('itc_epoch_visual.html',
                         dashboard_data=dashboard_data,
                         title="🏛️ ITC Epoch Visual Dashboard")


# Register the blueprint
def register_itc_epoch_routes(app):
    """Register ITC epoch routes with the Flask app"""
    app.register_blueprint(itc_epoch_bp)
