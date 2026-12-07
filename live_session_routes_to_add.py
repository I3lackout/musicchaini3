# Live Session API Routes - Added for blockchain integration
from flask import request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timezone
from blockchain_models import LiveSession, LiveSessionViewerResource

@app.route("/api/live_session/<int:session_id>/interact", methods=["POST"])
@login_required
def api_live_session_interact(session_id):
    """Process viewer interactions (love, boost, tip)"""
    from live_session_economics import process_interaction
    
    session_obj = LiveSession.query.get(session_id)
    if not session_obj or not session_obj.is_active:
        return jsonify({"error": "Session not found or not active"}), 404
    
    try:
        data = request.get_json()
        interaction_type = data.get("interaction_type")
        resource_type = data.get("resource_type", "MCCC")
        amount = float(data.get("amount", 0))
        multiplier = float(data.get("multiplier", 1))
        message = data.get("message", "")
        
        if interaction_type not in ["love", "boost", "tip"]:
            return jsonify({"error": "Invalid interaction type"}), 400
        
        success = process_interaction(
            session_id=session_id,
            user_id=current_user.id,
            interaction_type=interaction_type,
            resource_type=resource_type,
            amount=amount,
            multiplier=multiplier,
            message=message
        )
        
        if success:
            return jsonify({
                "success": True,
                "message": f"{interaction_type.title()} sent successfully!"
            })
        else:
            return jsonify({"error": "Failed to process interaction"}), 500
            
    except Exception as e:
        app.logger.error(f"Error processing interaction: {str(e)}")
        return jsonify({"error": "Failed to process interaction"}), 500

@app.route("/api/live_session/<int:session_id>/viewer/join", methods=["POST"])
@login_required
def api_live_session_viewer_join(session_id):
    """Register viewer joining the session and start resource tracking"""
    from live_session_economics import initialize_viewer_resources, update_viewer_resources, update_host_resources
    
    session_obj = LiveSession.query.get(session_id)
    if not session_obj or not session_obj.is_active:
        return jsonify({"error": "Session not found or not active"}), 404
    
    try:
        is_host = session_obj.host_id == current_user.id
        
        viewer_resource = LiveSessionViewerResource.query.filter_by(
            session_id=session_id,
            user_id=current_user.id
        ).first()
        
        if not viewer_resource:
            viewer_resource = initialize_viewer_resources(session_id, current_user.id, is_host)
        else:
            if not viewer_resource.is_active:
                viewer_resource.is_active = True
                viewer_resource.current_session_start = datetime.now(timezone.utc)
                
        if not is_host:
            update_host_resources(session_id)
        
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Joined session successfully"
        })
        
    except Exception as e:
        app.logger.error(f"Error joining session: {str(e)}")
        return jsonify({"error": "Failed to join session"}), 500

@app.route("/api/live_session/<int:session_id>/viewer/leave", methods=["POST"])
@login_required
def api_live_session_viewer_leave(session_id):
    """Register viewer leaving the session and settle resources"""
    from live_session_economics import update_viewer_resources, update_host_resources, settle_viewer_resources
    
    try:
        success = update_viewer_resources(session_id, current_user.id, is_disconnect=True)
        if success:
            settle_viewer_resources(session_id, current_user.id)
            
            session_obj = LiveSession.query.get(session_id)
            if session_obj and session_obj.host_id != current_user.id:
                update_host_resources(session_id)
        
        return jsonify({"success": True})
        
    except Exception as e:
        app.logger.error(f"Error leaving session: {str(e)}")
        return jsonify({"error": "Failed to leave session"}), 500

@app.route("/api/live_session/<int:session_id>/economics")
@login_required
def api_live_session_economics(session_id):
    """Get economics summary for the session"""
    from live_session_economics import get_session_economics_summary
    
    session_obj = LiveSession.query.get(session_id)
    if not session_obj:
        return jsonify({"error": "Session not found"}), 404
    
    try:
        economics = get_session_economics_summary(session_id)
        
        viewer_resource = LiveSessionViewerResource.query.filter_by(
            session_id=session_id,
            user_id=current_user.id
        ).first()
        
        user_resources = None
        if viewer_resource:
            user_resources = {
                "total_watch_time": viewer_resource.total_watch_time,
                "mccc_earned": float(viewer_resource.mccc_earned),
                "fuel_earned": float(viewer_resource.fuel_earned),
                "gas_burned": float(viewer_resource.gas_burned),
                "is_active": viewer_resource.is_active,
                "is_paused": viewer_resource.is_paused
            }
        
        return jsonify({
            "success": True,
            "economics": economics,
            "user_resources": user_resources,
            "is_host": session_obj.host_id == current_user.id
        })
        
    except Exception as e:
        app.logger.error(f"Error getting economics: {str(e)}")
        return jsonify({"error": "Failed to get economics data"}), 500
