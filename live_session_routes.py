# Live Session API Routes - Added for blockchain integration
from flask import request, jsonify
from flask_login import login_required, current_user
from datetime import datetime, timezone
from decimal import Decimal
from app import app, db
from blockchain_models import LiveSession, LiveSessionViewerResource, LiveSessionChat
from flask_wtf.csrf import CSRFProtect

csrf = CSRFProtect(app)

@app.route("/api/live_session/<int:session_id>/chat/messages", methods=["GET"])
@login_required
def api_live_session_chat_messages(session_id):
    """Get chat messages for a live session"""
    try:
        # Verify session exists
        session_obj = LiveSession.query.get(session_id)
        if not session_obj:
            return jsonify({"error": "Session not found"}), 404
        
        # Get query parameters
        limit = request.args.get('limit', 50, type=int)
        offset = request.args.get('offset', 0, type=int)
        since = request.args.get('since')
        
        if since:
            # Get messages since timestamp
            since_timestamp = datetime.fromisoformat(since.replace('Z', '+00:00'))
            messages = LiveSessionChat.get_session_messages_since(session_id, since_timestamp)
        else:
            # Get paginated messages
            messages = LiveSessionChat.get_session_messages(session_id, limit, offset)
        
        # Convert to dict and reverse order for newest first (if not using since)
        if not since:
            messages = [msg.to_dict() for msg in reversed(messages)]
        else:
            messages = [msg.to_dict() for msg in messages]
        
        return jsonify({
            "success": True,
            "messages": messages,
            "total_count": len(messages)
        })
        
    except Exception as e:
        app.logger.error(f"Error getting chat messages: {str(e)}")
        return jsonify({"error": "Failed to get chat messages"}), 500

@app.route("/api/live_session/<int:session_id>/chat/send", methods=["POST"])
@login_required
def api_live_session_chat_send(session_id):
    """Send a text chat message"""
    try:
        # Verify session exists and is active
        session_obj = LiveSession.query.get(session_id)
        if not session_obj or not session_obj.is_active:
            return jsonify({"error": "Session not found or not active"}), 404
        
        data = request.get_json()
        message_text = data.get('message', '').strip()
        
        if not message_text:
            return jsonify({"error": "Message cannot be empty"}), 400
        
        # Create chat message
        chat_message = LiveSessionChat(
            session_id=session_id,
            user_id=current_user.id,
            username=current_user.username,
            message_type='text',
            message=message_text,
            timestamp=datetime.now(timezone.utc)
        )
        
        db.session.add(chat_message)
        db.session.commit()
        
        return jsonify({
            "success": True,
            "message": "Message sent successfully",
            "chat_message": chat_message.to_dict()
        })
        
    except Exception as e:
        app.logger.error(f"Error sending chat message: {str(e)}")
        return jsonify({"error": "Failed to send message"}), 500

@app.route("/api/live_session/multipliers", methods=["GET"])
def api_live_session_multipliers():
    """Get available multipliers for interactions"""
    try:
        from live_session_economics import INTERACTION_MULTIPLIERS, INTERACTION_COSTS
        
        return jsonify({
            "success": True,
            "multipliers": INTERACTION_MULTIPLIERS,
            "interaction_costs": {
                "love": {k: float(v) for k, v in INTERACTION_COSTS["love"].items()},
                "boost": {k: float(v) for k, v in INTERACTION_COSTS["boost"].items()},
                "tip": {k: float(v) for k, v in INTERACTION_COSTS["tip"].items()}
            }
        })
        
    except Exception as e:
        app.logger.error(f"Error getting multipliers: {str(e)}")
        return jsonify({"error": "Failed to get multipliers"}), 500

@app.route("/api/live_session/<int:session_id>/interact", methods=["POST"])
@login_required
def api_live_session_interact(session_id):
    """Process viewer interactions (love, boost, tip) with multipliers and custom amounts"""
    from live_session_economics import process_interaction, INTERACTION_MULTIPLIERS
    
    session_obj = LiveSession.query.get(session_id)
    if not session_obj or not session_obj.is_active:
        return jsonify({"error": "Session not found or not active"}), 404
    
    try:
        data = request.get_json()
        interaction_type = data.get("interaction_type")
        resource_type = data.get("resource_type", "MCCC")
        multiplier = data.get("multiplier", 1)
        custom_amount = data.get("custom_amount")  # For custom amounts
        message = data.get("message", "")
        
        if interaction_type not in ["love", "boost", "tip"]:
            return jsonify({"error": "Invalid interaction type"}), 400
        
        # Validate multiplier
        if multiplier not in INTERACTION_MULTIPLIERS and custom_amount is None:
            return jsonify({"error": "Invalid multiplier. Use 1, 3, 5, 8, 13 or provide custom_amount"}), 400
        
        # Convert to appropriate types
        if multiplier not in INTERACTION_MULTIPLIERS:
            # Custom amount provided, use it as the base amount
            amount = Decimal(str(custom_amount)) if custom_amount else None
            multiplier = 1  # Don't multiply custom amounts
        else:
            # Use standard multiplier
            amount = None  # Will use base costs from INTERACTION_COSTS
            multiplier = Decimal(str(multiplier))
        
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
            return jsonify({"error": "Failed to process interaction - insufficient balance or invalid parameters"}), 500
            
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
    """Get economics summary for session"""
    from live_session_economics import get_session_economics_summary
    
    try:
        session_obj = LiveSession.query.get(session_id)
        if not session_obj:
            return jsonify({"error": "Session not found"}), 404
        
        economics = get_session_economics_summary(session_id)
        
        # Get current user's viewer resource data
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
        
        # Check if user is host and add host resource gains
        is_host = session_obj.host_id == current_user.id
        host_resources = None
        if is_host:
            # Calculate host resource gains from viewer activity
            active_viewers = LiveSessionViewerResource.query.filter_by(
                session_id=session_id,
                is_active=True,
                is_paused=False
            ).all()
            
            total_viewer_mccc = sum(v.mccc_earned for v in active_viewers)
            total_viewer_fuel = sum(abs(v.fuel_earned) for v in active_viewers)
            total_viewer_gas = sum(v.gas_burned for v in active_viewers)
            
            # Host gains based on viewer activity (before fees)
            host_mccc_gain = total_viewer_mccc * Decimal('0.05')  # 5% of viewer MCCC
            host_fuel_gain = total_viewer_fuel * Decimal('0.10')  # 10% of viewer fuel spent
            host_gas_cost = total_viewer_gas * Decimal('0.20')  # 20% of viewer gas as cost
            
            # Apply 13% fee to host
            fee_multiplier = (Decimal('1') - FEE_RATE)
            
            net_host_mccc = host_mccc_gain * fee_multiplier
            net_host_fuel = host_fuel_gain * fee_multiplier
            net_host_gas = host_gas_cost * fee_multiplier
            
            host_resources = {
                "host_mccc_earned": float(net_host_mccc),
                "host_fuel_earned": float(net_host_fuel),
                "host_gas_spent": float(net_host_gas),
                "total_viewer_mccc": str(total_viewer_mccc),
                "total_viewer_fuel": str(total_viewer_fuel),
                "total_viewer_gas": str(total_viewer_gas),
                "fee_rate": str(FEE_RATE)
            }
        
        return jsonify({
            "success": True,
            "economics": economics,
            "user_resources": user_resources,
            "host_resources": host_resources,
            "is_host": is_host
        })
        
    except Exception as e:
        app.logger.error(f"Error getting economics: {str(e)}")
        return jsonify({"error": "Failed to get economics data"}), 500
