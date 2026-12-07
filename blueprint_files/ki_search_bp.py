"""
KI Search Blueprint
Provides intelligent search functionality for MusicChain iThree
"""

from flask import Blueprint, request, jsonify, current_app
from flask_login import current_user
from sqlalchemy.orm import aliased
import json
import re
from typing import List, Dict, Any

ki_search_bp = Blueprint('ki_search', __name__, url_prefix='/ki')

def tokenize_text(text: str) -> List[str]:
    """Tokenize text for search indexing"""
    # Convert to lowercase and split on whitespace and punctuation
    text = text.lower()
    tokens = re.findall(r'\b\w+\b', text)
    return tokens

def build_stream_documents() -> List[Dict[str, Any]]:
    """Build document collection from streaming data"""
    documents = []
    
    # In a real implementation, this would query actual streaming data
    # For now, return demo documents
    demo_content = [
        {
            'id': 'stream_1',
            'title': 'Live Session: Electronic Music Production',
            'content': 'Learn electronic music production techniques with synthesizers and DAWs',
            'type': 'stream',
            'tags': ['music', 'production', 'electronic', 'synthesizer'],
            'timestamp': '2024-04-09T10:00:00Z'
        },
        {
            'id': 'stream_2',
            'title': 'Live Coding Session: Python Development',
            'content': 'Watch live Python coding and software development tutorials',
            'type': 'stream',
            'tags': ['coding', 'python', 'development', 'programming'],
            'timestamp': '2024-04-09T14:00:00Z'
        },
        {
            'id': 'stream_3',
            'title': 'MusicChain Blockchain Tutorial',
            'content': 'Understanding blockchain technology in music distribution',
            'type': 'stream',
            'tags': ['blockchain', 'music', 'tutorial', 'crypto'],
            'timestamp': '2024-04-09T16:00:00Z'
        }
    ]
    
    for doc in demo_content:
        # Create searchable text from title and content
        searchable_text = f"{doc['title']} {doc['content']} {' '.join(doc['tags'])}"
        tokens = tokenize_text(searchable_text)
        doc['tokens'] = tokens
        doc['search_vector'] = tokens  # Simple term frequency for demo
        documents.append(doc)
    
    current_app.logger.info(f"Built {len(documents)} stream documents for KI search")
    return documents

def build_live_session_documents() -> List[Dict[str, Any]]:
    """Build document collection from live session data"""
    documents = []

    try:
        from extensions import db
        from blockchain_models import LiveSession, User

        # First, try a simple query to see if we can access live sessions
        current_app.logger.info("🔍 KI: Testing live session access...")
        all_sessions = db.session.query(LiveSession).all()
        current_app.logger.info(f"🔍 KI: Found {len(all_sessions)} total live sessions in database")

        # Query live sessions with host information
        sessions = db.session.query(LiveSession, User.username).join(
            User, LiveSession.host_id == User.id
        ).all()
        
        current_app.logger.info(f"🔍 KI: Found {len(sessions)} live sessions with host info")

        for session, username in sessions:
            current_app.logger.info(f"🔍 KI: Processing live session - ID: {session.id}, Title: {session.title}, Username: {username}, Active: {session.is_active}")
            # Create searchable text from session details
            searchable_text = f"live {session.title or ''} {username or ''}"
            tokens = tokenize_text(searchable_text)

            doc = {
                'id': f"live_session_{session.id}",
                'title': session.title or f"Live Session by {username}",
                'content': f"Live session hosted by {username}",
                'type': 'live',
                'source': 'live',
                'tags': ['live', 'session', 'stream', 'broadcast'],
                'timestamp': session.start_time.isoformat() if session.start_time else '',
                'host_username': username,
                'is_active': session.is_active,
                'viewers_count': session.viewers_count or 0,
                'session_id': session.id,
                'tokens': tokens,
                'search_vector': tokens
            }
            documents.append(doc)

        current_app.logger.info(f"Built {len(documents)} live session documents for KI search")
    except Exception as e:
        current_app.logger.error(f"Error building live session documents: {e}")
        import traceback
        current_app.logger.error(traceback.format_exc())

    return documents

def build_blockchain_documents() -> List[Dict[str, Any]]:
    """Build document collection from blockchain data (blocks)"""
    documents = []

    try:
        from extensions import db
        # Attempt to import the correct block model.
        # In some deployments, `blockchain_models` intentionally does NOT export `BlockModel`
        # (to avoid SQLAlchemy conflicts) and instead exposes `_BlockModel`.
        try:
            from blockchain_models import BlockModel  # type: ignore
        except ImportError:
            from blockchain_models import _BlockModel as BlockModel  # type: ignore

        # Query recent blocks
        blocks = db.session.query(BlockModel).order_by(BlockModel.id.desc()).limit(50).all()

        for block in blocks:
            block_hash = getattr(block, "hash", "") or ""
            block_type = getattr(block, "block_type", None) or getattr(block, "type", None) or "Standard"
            block_timestamp = getattr(block, "timestamp", None) or getattr(block, "created_at", None)

            # Create searchable text from block details
            searchable_text = f"block {getattr(block, 'id', '')} {block_hash} {block_type}"
            tokens = tokenize_text(searchable_text)

            doc = {
                'id': f"block_{block.id}",
                'title': f"Block #{block.id} [{block_type}]",
                'content': f"Hash: {block_hash[:16]}... Type: {block_type}",
                'type': 'blockchain',
                'source': 'blockchain',
                'tags': ['blockchain', 'block', 'ledger', str(block_type).lower() if block_type else 'standard'],
                'timestamp': block_timestamp.isoformat() if block_timestamp else '',
                'block_id': block.id,
                'block_type': block_type,
                'hash': block_hash,
                'tokens': tokens,
                'search_vector': tokens
            }
            documents.append(doc)

        current_app.logger.info(f"Built {len(documents)} blockchain documents for KI search")
    except Exception as e:
        current_app.logger.error(f"Error building blockchain documents: {e}")
        # import traceback
        # current_app.logger.error(traceback.format_exc())

    return documents

def build_trade_documents() -> List[Dict[str, Any]]:
    """Build document collection from trade data"""
    documents = []

    try:
        from extensions import db
        from blockchain_models import Trade, User

        User2 = aliased(User, name='user2')
        # Query trades with from and to user information
        trades = db.session.query(
            Trade,
            User.username.label('from_username'),
            User2.username.label('to_username')
        ).join(User, Trade.from_user_id == User.id).join(
            User2, Trade.to_user_id == User2.id
        ).all()

        for trade, from_username, to_username in trades:
            # Create searchable text from trade details
            searchable_text = f"{trade.trade_type or ''} {from_username or ''} {to_username or ''}"
            tokens = tokenize_text(searchable_text)

            doc = {
                'id': f"trade_{trade.id}",
                'title': f"Trade {trade.trade_type or ''} between {from_username} and {to_username}",
                'content': f"{trade.trade_type or ''} trade amount: {trade.amount or 0}",
                'type': 'trade',
                'tags': ['trade', 'transaction', 'exchange', 'blockchain'],
                'timestamp': trade.timestamp.isoformat() if trade.timestamp else '',
                'from_user': from_username,
                'to_user': to_username,
                'amount': trade.amount,
                'trade_type': trade.trade_type,
                'trade_id': trade.id,
                'tokens': tokens,
                'search_vector': tokens
            }
            documents.append(doc)

        current_app.logger.info(f"Built {len(documents)} trade documents for KI search")
    except Exception as e:
        current_app.logger.error(f"Error building trade documents: {e}")
        import traceback
        current_app.logger.error(traceback.format_exc())

    return documents

def build_ad_documents() -> List[Dict[str, Any]]:
    """Build document collection from advertising campaign data"""
    documents = []

    try:
        from extensions import db
        from blockchain_models import AdvertisingCampaign, Advertiser

        # Query ads with advertiser information
        ads = db.session.query(AdvertisingCampaign, Advertiser).outerjoin(
            Advertiser, AdvertisingCampaign.advertiser_id == Advertiser.id
        ).all()

        for ad, advertiser in ads:
            advertiser_name = advertiser.brand_name if advertiser else "Unknown"
            # Create searchable text from ad details
            searchable_text = f"{ad.title or ''} {advertiser_name or ''} {ad.description or ''}"
            tokens = tokenize_text(searchable_text)

            doc = {
                'id': f'ad_{ad.id}',
                'title': ad.title or '',
                'content': ad.description or '',
                'type': 'ad',
                'tags': ['advertisement', 'campaign', 'promo', 'marketing'],
                'timestamp': ad.created_at.isoformat() if ad.created_at else '',
                'advertiser': advertiser_name,
                'reward_mccc': ad.reward_mccc or 0,
                'total_views': ad.total_views or 0,
                'ad_id': ad.id,
                'tokens': tokens,
                'search_vector': tokens
            }
            documents.append(doc)

        current_app.logger.info(f"Built {len(documents)} ad documents for KI search")
    except Exception as e:
        current_app.logger.error(f"Error building ad documents: {e}")
        import traceback
        current_app.logger.error(traceback.format_exc())

    return documents

def build_library_documents() -> List[Dict[str, Any]]:
    """Build document collection from live non-deleted Track rows (fallback to demo if empty)."""
    try:
        from extensions import db
        from musicchain.ai.ki_search_engine import build_live_track_documents

        live_docs = build_live_track_documents(db.session, limit=250)
        if live_docs:
            current_app.logger.debug("Built %d live library track documents for KI search", len(live_docs))
            return live_docs
    except Exception as exc:
        current_app.logger.warning("KI search live track indexing fallback: %s", exc)

    documents = []
    # Fallback demo library content when DB has zero active tracks
    demo_content = [
        {
            'id': 'track_1',
            'title': 'FiestaM — 13LACKOUT Minimal Tech House',
            'artist': '13LACKOUT',
            'genre': 'Tech House',
            'bpm': 126,
            'mood_tag': 'Energetic Groove',
            'thermal_state': 'rising',
            'content': 'Minimal tech house track with clean production and driving beats',
            'type': 'track',
            'source': 'library',
            'tags': ['tech', 'house', 'minimal', 'electronic'],
            'timestamp': '2024-04-01T12:00:00Z'
        },
        {
            'id': 'track_2',
            'title': 'Summer Vibes',
            'artist': 'Various Artists',
            'genre': 'Electronic',
            'bpm': 120,
            'mood_tag': 'Bright / Uplifting',
            'thermal_state': 'warm',
            'content': 'Upbeat electronic compilation for summer 2024',
            'type': 'track',
            'source': 'library',
            'tags': ['electronic', 'compilation', 'summer', 'upbeat'],
            'timestamp': '2024-04-05T18:00:00Z'
        },
        {
            'id': 'track_3',
            'title': 'Deep Learning in Music',
            'artist': 'AI Research Lab',
            'genre': 'Experimental',
            'bpm': 110,
            'mood_tag': 'Chill / Deep',
            'thermal_state': 'emerging',
            'content': 'Exploring the intersection of artificial intelligence and music creation',
            'type': 'track',
            'source': 'library',
            'tags': ['ai', 'experimental', 'research', 'innovation'],
            'timestamp': '2024-04-08T20:00:00Z'
        }
    ]

    for doc in demo_content:
        searchable_text = f"{doc['title']} {doc['artist']} {doc['genre']} {doc.get('mood_tag', '')} {doc.get('thermal_state', '')} {doc['content']} {' '.join(doc['tags'])}"
        tokens = tokenize_text(searchable_text)
        doc['tokens'] = tokens
        doc['search_vector'] = tokens
        documents.append(doc)

    current_app.logger.debug("Built %d fallback library documents for KI search", len(documents))
    return documents


def search_documents(
    query: str,
    documents: List[Dict[str, Any]],
    source_filter: str = '',
    *,
    bpm_min=None,
    bpm_max=None,
    thermal: str = '',
    mood: str = '',
) -> List[Dict[str, Any]]:
    """Search and rank documents using semantic intent + BPM/mood/thermal awareness."""
    from musicchain.ai.ki_search_engine import rank_and_filter_documents

    ranked = rank_and_filter_documents(
        query,
        documents,
        source_filter=source_filter,
        bpm_min=bpm_min,
        bpm_max=bpm_max,
        thermal=thermal or None,
        mood=mood or None,
    )
    return ranked["results"]

@ki_search_bp.route('/search')
def ki_search():
    """KI Search API endpoint"""
    try:
        query = request.args.get('q', '').strip()
        search_type = request.args.get('type', 'all')  # all, stream, library, live_session, trade, ad
        
        current_app.logger.info(f"KI Search request: query='{query}', type='{search_type}'")
        
        # Build document collections
        current_app.logger.info("🔍 KI: Building document collections...")
        stream_docs = build_stream_documents()
        current_app.logger.info(f"🔍 KI: Stream docs: {len(stream_docs)}")
        library_docs = build_library_documents()
        current_app.logger.info(f"🔍 KI: Library docs: {len(library_docs)}")
        live_session_docs = build_live_session_documents()
        current_app.logger.info(f"🔍 KI: Live session docs: {len(live_session_docs)}")
        trade_docs = build_trade_documents()
        current_app.logger.info(f"🔍 KI: Trade docs: {len(trade_docs)}")
        ad_docs = build_ad_documents()
        current_app.logger.info(f"🔍 KI: Ad docs: {len(ad_docs)}")
        blockchain_docs = build_blockchain_documents()
        current_app.logger.info(f"🔍 KI: Blockchain docs: {len(blockchain_docs)}")
        
        # Select documents to search based on type
        if search_type == 'stream':
            documents = stream_docs
            current_app.logger.info(f"🔍 KI: Selected stream documents: {len(documents)}")
        elif search_type == 'library':
            documents = library_docs
            current_app.logger.info(f"🔍 KI: Selected library documents: {len(documents)}")
        elif search_type == 'live' or search_type == 'live_session':
            documents = live_session_docs
            current_app.logger.info(f"🔍 KI: Selected live session documents: {len(documents)}")
        elif search_type == 'trade':
            documents = trade_docs
            current_app.logger.info(f"🔍 KI: Selected trade documents: {len(documents)}")
        elif search_type == 'ad' or search_type == 'advertising':
            documents = ad_docs
            current_app.logger.info(f"🔍 KI: Selected ad documents: {len(documents)}")
        elif search_type == 'blockchain':
            documents = blockchain_docs
            current_app.logger.info(f"🔍 KI: Selected blockchain documents: {len(documents)}")
        else:  # all
            documents = stream_docs + library_docs + live_session_docs + trade_docs + ad_docs + blockchain_docs
            current_app.logger.info(f"🔍 KI: Selected ALL documents: {len(documents)}")
        
        # Perform intent-aware search (never pass 'all' as a literal source filter)
        from musicchain.ai.ki_search_engine import rank_and_filter_documents

        def _opt_int(param_name: str):
            raw = request.args.get(param_name)
            if raw is None or str(raw).strip() == "":
                return None
            try:
                return int(raw)
            except (TypeError, ValueError):
                return None

        bpm_min = _opt_int('bpm_min')
        bpm_max = _opt_int('bpm_max')
        thermal_filter = (request.args.get('thermal') or '').strip()
        mood_filter = (request.args.get('mood') or '').strip()

        source_arg = '' if search_type == 'all' else search_type
        ranked = rank_and_filter_documents(
            query,
            documents,
            source_filter=source_arg,
            bpm_min=bpm_min,
            bpm_max=bpm_max,
            thermal=thermal_filter or None,
            mood=mood_filter or None,
        )
        results = ranked['results']
        current_app.logger.debug("KI Search returned %d results for %r", len(results), query)

        return jsonify({
            'success': True,
            'query': query,
            'type': search_type,
            'parsed_intent': ranked['intent'],
            'results': results,
            'total_results': len(results),
            'indexed_documents': len(documents)
        })
        
    except Exception as e:
        current_app.logger.error(f"KI Search error: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@ki_search_bp.route('/index')
def ki_search_index():
    """Get search index status"""
    try:
        stream_docs = build_stream_documents()
        library_docs = build_library_documents()
        live_session_docs = build_live_session_documents()
        trade_docs = build_trade_documents()
        ad_docs = build_ad_documents()
        total_docs = len(stream_docs) + len(library_docs) + len(live_session_docs) + len(trade_docs) + len(ad_docs)
        
        return jsonify({
            'success': True,
            'indexed_documents': total_docs,
            'stream_documents': len(stream_docs),
            'library_documents': len(library_docs),
            'live_session_documents': len(live_session_docs),
            'trade_documents': len(trade_docs),
            'ad_documents': len(ad_docs),
            'status': 'ready'
        })
        
    except Exception as e:
        current_app.logger.error(f"KI Search index error: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


# Register API endpoint directly in app to avoid prefix conflicts
def register_api_routes(app):
    """Register API routes outside the ki prefix"""
    
    @app.route('/api/ki-index/<module>', methods=['GET'])
    def api_ki_index_global(module):
        """API endpoint for individual module indexing (compatible with backup frontend)"""
        try:
            if module == 'stream':
                docs = build_stream_documents()
            elif module == 'library':
                docs = build_library_documents()
            elif module == 'live':
                docs = build_live_session_documents()
            elif module == 'advertising':
                docs = build_ad_documents()
            elif module == 'trading':
                docs = build_trade_documents()
            elif module == 'blockchain':
                docs = build_blockchain_documents()
            else:
                return jsonify({'error': f'Unknown module: {module}'}), 404
            
            # Ensure all docs have required fields to prevent undefined values
            formatted_docs = []
            for doc in docs:
                formatted_doc = {
                    'id': doc.get('id', ''),
                    'uid': doc.get('id', ''),  # Add uid for compatibility
                    'title': doc.get('title', ''),
                    'content': doc.get('content', ''),
                    'type': doc.get('type', module),
                    'source': doc.get('source', module),
                    'tags': doc.get('tags', []),
                    'timestamp': doc.get('timestamp', ''),
                    # Add additional fields to prevent undefined values
                    'url': doc.get('url', ''),
                    'route': doc.get('route', doc.get('url', '')),
                    'artist': doc.get('artist', ''),
                    'artistname': doc.get('artistname', doc.get('artist', '')),
                    'genre': doc.get('genre', ''),
                    'bpm': doc.get('bpm'),
                    'energy': doc.get('energy'),
                    'mood_tag': doc.get('mood_tag', ''),
                    'thermal_state': doc.get('thermal_state', ''),
                    'listenings': doc.get('listenings', 0),
                    'unique_listeners': doc.get('unique_listeners', 0),
                    'playtime': doc.get('playtime', 0),
                    'tier': doc.get('tier', 'iron'),
                    'mccc': doc.get('mccc', 0.0),
                    'fuel': doc.get('fuel', 0.0),
                    'gas': doc.get('gas', 0.0),
                    'user_id': doc.get('user_id', ''),
                    'username': doc.get('username', ''),
                    'host_id': doc.get('host_id', ''),
                    'host_username': doc.get('host_username', ''),
                    'session_id': doc.get('session_id', ''),
                    'track_id': doc.get('track_id', ''),
                    'status': doc.get('status', 'active'),
                    'meta': {
                        'genre': doc.get('genre', ''),
                        'bpm': doc.get('bpm'),
                        'energy': doc.get('energy'),
                        'mood_tag': doc.get('mood_tag', ''),
                        'thermal_state': doc.get('thermal_state', ''),
                        'listenings': doc.get('listenings', 0),
                        'unique_listeners': doc.get('unique_listeners', 0),
                        'playtime': doc.get('playtime', 0),
                        'mccc': doc.get('mccc', 0.0),
                        'tier': doc.get('tier', 'iron'),
                    },
                }
                formatted_docs.append(formatted_doc)
            
            return jsonify(formatted_docs)
            
        except Exception as e:
            current_app.logger.error(f"API KI Index error for {module}: {str(e)}")
            return jsonify([]), 500
