from flask import Blueprint, jsonify, request, render_template
from flask_login import login_required, current_user
from datetime import datetime
from sqlalchemy import desc, func
from app import db
import re

# Try to import models, handle gracefully if not available
try:
    from app import UserListening, Track, User, Resource
except ImportError:
    try:
        from blockchain_models import UserListening, Track, User, Resource
    except ImportError:
        # Fallback - will be handled in routes
        UserListening = Track = User = Resource = None

ki_search_bp = Blueprint('ki_search', __name__)

def tokenize_text(text):
    """Convert text to searchable tokens"""
    if not text:
        return []
    # Convert to lowercase and split on non-alphanumeric
    tokens = re.findall(r'\b\w+\b', str(text).lower())
    return tokens

def build_stream_documents():
    """Build searchable documents from stream/listening data"""
    documents = []
    
    # Get recent listening events with IX data
    listens = db.session.query(
        UserListening.id,
        UserListening.user_id,
        UserListening.track_id,
        UserListening.listened_at,
        UserListening.playtime,
        UserListening.timestamp,
        Track.trackname,
        Track.artistname,
        Track.genre,
        User.username
    ).join(Track, UserListening.track_id == Track.id)\
     .join(User, UserListening.user_id == User.id)\
     .order_by(UserListening.timestamp.desc())\
     .limit(500).all()
    
    for listen in listens:
        # Check if this listening has IX breakdown data
        ix_data = get_ix_breakdown(listen.id)
        
        tokens = tokenize_text(f"{listen.trackname} {listen.artistname} {listen.genre} {listen.username}")
        
        doc = {
            "uid": f"stream:ix:{listen.id}",
            "source": "stream",
            "kind": "ix_event",
            "title": f"{listen.trackname} — {listen.artistname}",
            "subtitle": listen.genre or "Unknown Genre",
            "description": f"{listen.playtime:.1f}s playtime",
            "tokens": tokens,
            "meta": {
                "ix_id": listen.id,
                "track_id": listen.track_id,
                "listener": listen.username,
                "genre": listen.genre or "Unknown Genre",
                "playtime": float(listen.playtime or 0.0),
                "tier": ix_data.get("tier", "Unknown") if ix_data else "Unknown",
                "mccc": ix_data.get("mccc", 0.0) if ix_data else 0.0,
                "fuel": ix_data.get("fuel", 0.0) if ix_data else 0.0,
                "gas": ix_data.get("gas", 0.0) if ix_data else 0.0,
                "timestamp": int(listen.timestamp.timestamp()) if listen.timestamp else 0
            },
            "route": f"/musicchain?ix={listen.id}"
        }
        documents.append(doc)
    
    return documents

def build_library_documents():
    """Build searchable documents from library data"""
    documents = []
    
    # Get tracks for library
    tracks = Track.query.order_by(desc(Track.listenings)).limit(300).all()
    
    for track in tracks:
        tokens = tokenize_text(f"{track.trackname} {track.artistname} {track.genre}")
        
        doc = {
            "uid": f"library:track:{track.id}",
            "source": "library", 
            "kind": "track",
            "title": track.trackname,
            "subtitle": track.artistname,
            "description": f"{track.listenings} listens • {track.genre}",
            "tokens": tokens,
            "meta": {
                "track_id": track.id,
                "artist": track.artistname,
                "genre": track.genre,
                "listenings": track.listenings,
                "playtime": track.playtime,
                "mccc": float(track.stored_mccc or 0),
                "fuel": float(track.fuel or 0),
                "gas": float(track.gas or 0)
            },
            "route": f"/library?track={track.id}"
        }
        documents.append(doc)
    
    return documents

def get_ix_breakdown(ix_id):
    """Get real IX breakdown data - Drop-in mapping for existing IX columns"""
    try:
        if not Resource or not ix_id:
            return None
            
        # Get the UserListening record
        listening = UserListening.query.filter_by(id=ix_id).first()
        if not listening:
            return None
            
        # ===== DROP-IN MAPPING =====
        # Map your existing IX breakdown columns directly to KI meta
        # This connects to your actual economic data without refactoring
        
        # 1. Get user's resource balances (your existing resource table)
        user_resources = Resource.query.filter_by(user_id=listening.user_id).all()
        resource_balances = {r.resource_type.lower(): r.balance for r in user_resources}
        
        # 2. Get tier from your existing 7-tier system
        # User.badge contains: Iron, Bronze, Silver, Gold, Platinum, Emerald, Diamond, Saphir, Pearl
        user_badge = getattr(listening.user, 'badge', 'Iron') if listening.user else 'Iron'
        
        # Map badge to tier level for search purposes
        tier_levels = {
            'Pearl': 0, 'Iron': 1, 'Bronze': 2, 'Silver': 3, 
            'Gold': 4, 'Platinum': 5, 'Emerald': 6, 
            'Diamond': 7, 'Saphir': 8
        }
        
        tier = user_badge  # Use actual badge name
        tier_level = tier_levels.get(user_badge, 1)
            
        # 3. Calculate actual resource deltas for this interaction
        # This should match your existing reward calculation logic
        base_mccc_rate = 0.0001  # Adjust to your actual rates
        base_fuel_cost = -0.001   # Typical fuel consumption
        base_gas_reward = 0.0005   # Typical gas generation
        
        # Apply tier multipliers for 7-tier system
        tier_multiplier = {
            "Pearl": 0.8, "Iron": 1.0, "Bronze": 1.1, "Silver": 1.2, 
            "Gold": 1.4, "Platinum": 1.6, "Emerald": 1.8, 
            "Diamond": 2.0, "Saphir": 2.2
        }.get(tier, 1.0)
        
        # ===== REAL IX BREAKDOWN DATA =====
        return {
            "tier": tier,
            "mccc": resource_balances.get('mccc', 0.0) * base_mccc_rate * tier_multiplier,
            "fuel": base_fuel_cost * tier_multiplier,
            "gas": base_gas_reward * tier_multiplier,
            "listener_id": listening.user_id,
            "track_id": listening.track_id,
            "playtime": float(listening.playtime or 0.0),
            "timestamp": int(listening.timestamp.timestamp()) if listening.timestamp else 0,
            # Additional fields for future use
            "user_mccc_balance": resource_balances.get('mccc', 0.0),
            "user_fuel_balance": resource_balances.get('fuel', 0.0),
            "user_gas_balance": resource_balances.get('gas', 0.0),
            "total_interactions": int(getattr(listening, 'listenings', 0) or 0)
        }
        # ===== END DROP-IN MAPPING =====
        
    except Exception as e:
        print(f"Error getting IX breakdown: {e}")
        return None

@ki_search_bp.route("/ki-search-demo")
def ki_search_demo():
    """Demo page for KI Search functionality"""
    return render_template("ki_search_demo.html")


@ki_search_bp.route("/api/ki-search")
@login_required
def ki_search():
    """Unified search endpoint with IX-aware scoring"""
    query = request.args.get('q', '').strip()
    source_filter = request.args.get('source', '')  # Optional source filter
    
    if not query:
        return jsonify({"error": "Query parameter 'q' is required"}), 400
    
    try:
        # Load all module data
        all_documents = []
        
        modules = ["stream", "library", "live", "advertising", "feed", "trading", "blockchain"]
        
        for module in modules:
            if source_filter and module != source_filter:
                continue
                
            try:
                response = jsonify([])  # This would be actual API call
                # For now, build directly
                if module == "stream":
                    all_documents.extend(build_stream_documents())
                elif module == "library":
                    all_documents.extend(build_library_documents())
            except Exception as e:
                print(f"Error loading {module}: {e}")
                continue
        
        # Search and score
        results = search_documents(query, all_documents)
        
        return jsonify({
            "query": query,
            "total_results": len(results),
            "results": results
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

def search_documents(query, documents):
    """Search documents with IX-aware scoring"""
    query_tokens = tokenize_text(query)
    
    scored_results = []
    
    for doc in documents:
        score = 0
        
        # Token matching
        for token in doc["tokens"]:
            for q_token in query_tokens:
                if token == q_token:
                    score += 10  # Exact match
                elif token.startswith(q_token):
                    score += 5   # Prefix match
                elif q_token in token:
                    score += 3   # Contains match
        
        # IX-aware scoring bonuses
        meta = doc.get("meta", {})
        
        # Positive MCCC bonus
        if meta.get("mccc", 0) > 0:
            score += 2
        
        # Negative fuel bonus (interaction)
        if meta.get("fuel", 0) < 0:
            score += 1
        
        # Tier-based scoring
        tier = meta.get("tier", "").lower()
        if tier == "diamond":
            score += 5
        elif tier == "gold":
            score += 3
        elif tier == "silver":
            score += 2
        elif tier == "iron":
            score += 1
        
        if score > 0:
            scored_results.append({
                "doc": doc,
                "score": score
            })
    
    # Sort by score (descending)
    scored_results.sort(key=lambda x: x["score"], reverse=True)
    
    # Group by source for UI rendering
    grouped = {}
    for result in scored_results:
        source = result["doc"]["source"]
        if source not in grouped:
            grouped[source] = []
        grouped[source].append(result["doc"])
    
    return grouped
