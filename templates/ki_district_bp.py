from flask import Blueprint, jsonify, redirect, render_template, session, url_for, request, flash, current_app
from flask_login import current_user, login_required
from flask_wtf.csrf import CSRFProtect
from datetime import datetime
import random
import logging

from sqlalchemy import func, desc
from extensions import db
from blockchain_models import Track
from utils.audio_intelligence import analyze_audio_file, analyze_track_model
from utils.audio_clipping import create_track_clip_package

logger = logging.getLogger(__name__)

ki_district_bp = Blueprint("ki_district", __name__, url_prefix="/ki-musicchain-district")

try:
    from extensions import csrf
    csrf.exempt(ki_district_bp)
except Exception:
    pass

# Test route to verify blueprint is loading
@ki_district_bp.route("/test")
def test():
    return "KI District Blueprint is working!", 200


def _get_community_pulse():
    """Aggregate community listening preferences, genres, moods and top tracks."""
    try:
        # Top Genres by total listenings or track count
        top_genres_query = db.session.query(
            Track.genre,
            func.count(Track.id).label("track_count"),
            func.sum(Track.listenings).label("total_listens")
        ).filter(
            Track.genre.isnot(None),
            Track.genre != "",
            Track.genre != "—",
            Track.genre != "Unclassified"
        ).group_by(Track.genre).order_by(desc("total_listens"), desc("track_count")).limit(6).all()

        top_genres = [
            {"genre": g[0], "tracks": g[1], "listens": int(g[2] or 0)}
            for g in top_genres_query
        ]

        # Top Moods
        top_moods_query = db.session.query(
            Track.mood_tag,
            func.count(Track.id).label("mood_count")
        ).filter(
            Track.mood_tag.isnot(None),
            Track.mood_tag != ""
        ).group_by(Track.mood_tag).order_by(desc("mood_count")).limit(6).all()

        top_moods = [
            {"mood": m[0], "count": m[1]}
            for m in top_moods_query
        ]

        # Highest valuable tracks (top listens / stored MCCC)
        valuable_tracks_query = Track.query.order_by(
            Track.listenings.desc(),
            Track.stored_mccc.desc()
        ).limit(5).all()

        highest_valuable_tracks = [
            {
                "id": t.id,
                "title": t.title or "Untitled",
                "artistname": getattr(t, "artistname", "Unknown Artist"),
                "genre": t.genre or "—",
                "bpm": t.bpm,
                "energy": t.energy,
                "mood_tag": t.mood_tag or "—",
                "listenings": getattr(t, "listenings", 0) or 0,
                "stored_mccc": float(getattr(t, "stored_mccc", 0.0) or 0.0)
            }
            for t in valuable_tracks_query
        ]

        avg_bpm = db.session.query(func.avg(Track.bpm)).filter(Track.bpm.isnot(None), Track.bpm > 0).scalar()
        total_tracks = Track.query.count()
        analyzed_tracks = Track.query.filter(Track.bpm.isnot(None)).count()

        return {
            "top_genres": top_genres,
            "top_moods": top_moods,
            "highest_valuable_tracks": highest_valuable_tracks,
            "avg_bpm": int(round(avg_bpm)) if avg_bpm else 126,
            "total_tracks": total_tracks,
            "analyzed_tracks": analyzed_tracks
        }
    except Exception as e:
        logger.error(f"Error computing community pulse: {e}")
        return {
            "top_genres": [],
            "top_moods": [],
            "highest_valuable_tracks": [],
            "avg_bpm": 126,
            "total_tracks": 0,
            "analyzed_tracks": 0
        }


@ki_district_bp.route("/district-home/")
def district_home():
    """Main district home page - theater skeleton and creative intelligence hub"""
    title = "🎯 KI MusicChain District"
    user_status = session.get("user_status")
    
    # District rings structure
    rings_view = [
        {
            "key": "outer",
            "name": "Outer Ring", 
            "depth": 1,
            "description": "Public zone, basic discovery and KAI Guidance",
            "allowed": True,
            "url": url_for("ki_district.district_ring", ring_key="outer")
        },
        {
            "key": "member",
            "name": "Member Ring",
            "depth": 2, 
            "description": "Member-only recommendations and community pulse insights",
            "allowed": current_user.is_authenticated,
            "url": url_for("ki_district.district_ring", ring_key="member")
        },
        {
            "key": "theater",
            "name": "Hall of Fame Theater (AI-DJ)",
            "depth": 4,
            "description": "AI-DJ by DJ-I3LACKOUT: harmonic BPM sets & curated radio shows", 
            "allowed": current_user.is_authenticated,
            "url": url_for("ki_district.theater")
        }
    ]

    # Core Intelligence Modules (I3 Core)
    ai_modules = [
        {
            "id": "audio",
            "name": "I3 Audio & DJ-I3LACKOUT",
            "badge": "Active",
            "icon": "🎧",
            "desc": "Deterministic BPM detection, energy metrics, mood tagging & harmonic set mixing."
        },
        {
            "id": "motion",
            "name": "I3 Motion & Clipping",
            "badge": "In Development",
            "icon": "🎬",
            "desc": "Automatic 15-30s highlight clipping and 9:16 vertical video rendering for Studio Vault."
        },
        {
            "id": "canvas",
            "name": "I3 Canvas",
            "badge": "Planned",
            "icon": "🎨",
            "desc": "Visual artwork, cover generations and artist branding."
        },
        {
            "id": "guardian",
            "name": "I3 Guardian",
            "badge": "Security Layer",
            "icon": "🛡️",
            "desc": "Audio integrity, upload malware verification and bot defense."
        }
    ]

    community_pulse = _get_community_pulse()
    
    return render_template(
        "ki_district_home.html",
        title=title,
        user=current_user,
        user_status=user_status,
        rings=rings_view,
        ai_modules=ai_modules,
        community_pulse=community_pulse
    )


@ki_district_bp.route("/ring/<ring_key>")
def district_ring(ring_key):
    """District ring pages"""
    if ring_key not in ["outer", "member"]:
        flash("Unknown district ring.", "warning")
        return redirect(url_for("ki_district.district_home"))
        
    ring_info = {
        "outer": {"name": "Outer Ring", "description": "Public zone and basic discovery"},
        "member": {"name": "Member Ring", "description": "Member-only recommendations and insights"}
    }
    
    title = f"District — {ring_info[ring_key]['name']}"
    user_status = session.get("user_status")
    
    return render_template(
        "ki_district_ring.html",
        title=title,
        user=current_user,
        user_status=user_status,
        ring={"key": ring_key, "name": ring_info[ring_key]['name'], "description": ring_info[ring_key]['description']}
    )


@ki_district_bp.route("/theater", methods=["GET", "POST"])
@login_required
def theater():
    """Hall of Fame Theater — Curated by AI-DJ DJ-I3LACKOUT with Harmonic BPM Progression"""
    title = "🎭 Hall of Fame Theater"
    user_status = session.get("user_status")
    
    # Get theater controls from UI
    mode = request.values.get("mode", "dj_set")
    genre = request.values.get("genre") or None
    mood = request.values.get("mood") or None
    limit = request.values.get("limit", "12")
    try:
        limit_i = max(3, min(30, int(limit)))
    except ValueError:
        limit_i = 12
    
    # Query building with filters
    query = Track.query
    if genre and genre.strip():
        query = query.filter(Track.genre.ilike(f"%{genre.strip()}%"))
    if mood and mood.strip() and mood != "any":
        query = query.filter(Track.mood_tag.ilike(f"%{mood.strip()}%"))

    # Mode-based curation
    if mode == "hot":
        tracks = query.order_by(desc(Track.listenings), desc(Track.energy)).limit(limit_i).all()
    elif mode == "chill":
        tracks = query.filter(
            (Track.energy <= 45) | (Track.mood_tag.in_(["Chill / Deep", "Melodic Flow"]))
        ).order_by(desc(Track.uploaded_at)).limit(limit_i).all()
    elif mode == "fresh":
        tracks = query.order_by(Track.uploaded_at.desc()).limit(limit_i).all()
    else:  # 'dj_set' -> DJ-I3LACKOUT Harmonic Ramp
        raw_tracks = query.order_by(Track.uploaded_at.desc()).limit(limit_i * 2).all()
        # Sort tracks by BPM progression for seamless set transition
        tracks = sorted(
            raw_tracks,
            key=lambda t: (getattr(t, "bpm", None) or 124, -(getattr(t, "energy", None) or 50))
        )[:limit_i]

    # Generate DJ-I3LACKOUT dynamic show notes
    show_notes_lines = [
        "🎧 DJ-I3LACKOUT — Hall of Fame Theater Radio",
        f"⏱️ Curated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
        f"🎚️ Set Mode: {mode.upper()} | Filter: {genre or 'District All-Styles'}",
        "",
        "⚡ Tracklist & Set Progression:",
    ]
    for idx, t in enumerate(tracks, start=1):
        artist = getattr(t, "artistname", "Unknown Artist")
        track_title = getattr(t, "title", "Untitled")
        t_genre = getattr(t, "genre", "—")
        bpm_str = f"{t.bpm} BPM" if getattr(t, "bpm", None) else "— BPM"
        energy_str = f"⚡ {t.energy}% Energy" if getattr(t, "energy", None) else ""
        mood_str = f"[{t.mood_tag}]" if getattr(t, "mood_tag", None) else ""
        show_notes_lines.append(f"{idx:02d}. {artist} — {track_title} ({bpm_str} | {t_genre} {energy_str} {mood_str})")

    if len(tracks) >= 2:
        bpm1 = getattr(tracks[0], "bpm", None) or 124
        bpm_last = getattr(tracks[-1], "bpm", None) or 128
        show_notes_lines.append("")
        show_notes_lines.append("🔥 DJ-I3LACKOUT Mix Notes:")
        show_notes_lines.append(f"• Set Curve: Opening at {bpm1} BPM ramping to {bpm_last} BPM peak.")
        show_notes_lines.append(f"• Dynamic Harmonic Blend: Seamless energy transitions optimized for KI-District.")

    show_notes = {"text": "\n".join(show_notes_lines)}

    # Prepare tracks data for player
    tracks_data = []
    for t in tracks:
        tracks_data.append({
            "id": t.id,
            "title": t.title,
            "artistname": getattr(t, "artistname", "Unknown Artist"),
            "genre": getattr(t, "genre", "Unknown"),
            "bpm": getattr(t, "bpm", None),
            "energy": getattr(t, "energy", None),
            "mood_tag": getattr(t, "mood_tag", None),
            "uploaded_at": t.uploaded_at,
            "audio_filename": t.audio_filename,
            "track_image_filename": t.track_image_filename,
            "listenings": getattr(t, "listenings", 0)
        })
    
    return render_template(
        "ki_district_theater.html",
        title=title,
        user=current_user,
        user_status=user_status,
        mode=mode,
        genre=genre,
        mood=mood,
        limit=limit_i,
        tracks_data=tracks_data,
        show_notes=show_notes
    )


# --- Community Pulse & Audio Intelligence API Endpoints ---
@ki_district_bp.route("/api/district-pulse", methods=["GET"])
def api_district_pulse():
    """Return real-time community listening pulse, top genres, moods and top tracks."""
    pulse = _get_community_pulse()
    return jsonify({"success": True, "pulse": pulse})


@ki_district_bp.route("/api/track-feedback", methods=["POST"])
def api_track_feedback():
    """
    Receive community preference feedback from player or K-DJ Next Up Overlay:
    Payload: { track_id, bpm, energy, mood_tag, genre }
    """
    try:
        data = request.get_json(silent=True) or request.form.to_dict()
        if not data:
            return jsonify({"error": "No feedback payload provided"}), 400

        track_id = data.get("track_id")
        if not track_id:
            return jsonify({"error": "track_id is required"}), 400

        track = Track.query.get(track_id)
        if not track:
            return jsonify({"error": "Track not found"}), 404

        # Update metadata if not already filled or requested
        if data.get("bpm"):
            try:
                track.bpm = int(data["bpm"])
            except (ValueError, TypeError):
                pass

        if data.get("energy"):
            try:
                track.energy = int(data["energy"])
            except (ValueError, TypeError):
                pass

        if data.get("mood_tag") and str(data["mood_tag"]).strip() not in ["", "any"]:
            track.mood_tag = str(data["mood_tag"]).strip()

        if data.get("genre") and str(data["genre"]).strip() not in ["", "All"]:
            track.genre = str(data["genre"]).strip()

        db.session.commit()
        return jsonify({
            "success": True,
            "track_id": track.id,
            "bpm": track.bpm,
            "energy": track.energy,
            "mood_tag": track.mood_tag,
            "genre": track.genre
        })
    except Exception as e:
        db.session.rollback()
        logger.exception("Error saving track feedback: %s", e)
        return jsonify({"error": str(e)}), 500


@ki_district_bp.route("/api/analyze-track/<int:track_id>", methods=["POST"])
@login_required
def api_analyze_track(track_id):
    """Trigger deterministic I3 Audio analysis on a track."""
    track = Track.query.get(track_id)
    if not track:
        return jsonify({"error": "Track not found"}), 404

    upload_folder = current_app.config.get("UPLOAD_FOLDER")
    results = analyze_track_model(track, upload_folder=upload_folder, commit=True)
    if results.get("error"):
        return jsonify({"success": False, "error": results["error"]}), 400

    return jsonify({
        "success": True,
        "track_id": track.id,
        "bpm": track.bpm,
        "energy": track.energy,
        "mood_tag": track.mood_tag,
        "spectral_centroid": results.get("spectral_centroid")
    })


@ki_district_bp.route("/api/generate-clip/<int:track_id>", methods=["POST"])
@login_required
def api_generate_clip(track_id):
    """Generate 15s or 30s audio & vertical 9:16 video reel highlight clip into Studio Vault."""
    track = Track.query.get(track_id)
    if not track:
        return jsonify({"error": "Track not found"}), 404

    data = request.get_json(silent=True) or request.form.to_dict() or {}
    duration = float(data.get("duration", 15.0))
    if duration not in [15.0, 30.0, 60.0]:
        duration = 15.0

    generate_video = bool(data.get("generate_video", True))
    package = create_track_clip_package(track, duration=duration, generate_video=generate_video)
    if package.get("error"):
        return jsonify({"success": False, "error": package["error"]}), 400

    package["clip"] = dict(package)
    return jsonify(package)




@ki_district_bp.route("/district-home")
@login_required
def legacy_district_home_redirect():
    return redirect(url_for("ki_district.district_home"))


# --- KAI - Knowledgeable AI Guide ---
def _get_user_membership_level() -> int:
    """Get user membership level"""
    if not current_user.is_authenticated:
        return 0
    # Simplified - adjust to your actual membership logic
    return 1  # Default authenticated user level


def _kai_generate_response(message: str, user_level: int) -> str:
    """
    Generate KAI responses based on user input and context.
    Rule-based system for Outer Ring guide.
    """
    message_lower = message.lower().strip()
    
    # Greeting responses
    if any(word in message_lower for word in ['hello', 'hi', 'hey', 'greetings']):
        return f"Hello there! I'm KAI, your guide to KI MusicChain District. I can see you're at membership level {user_level}. How can I help you explore the district today?"
    
    # Account creation questions
    if any(word in message_lower for word in ['create account', 'sign up', 'register', 'how to create', 'new account']):
        return """Creating an account on MusicChain is easy and free! Here's how:

📝 **Sign Up Steps:**
1. Click on "Sign Up" or "Register" button
2. Choose your username and secure password
3. Verify your email address
4. You're ready to explore the Outer Ring!

🎁 **What you get immediately:**
- Access to the Outer Ring (where you are now)
- Discover new music and artists
- Basic features and navigation

Ready to start your MusicChain journey?"""
    
    # Free account questions
    if any(word in message_lower for word in ['free', 'cost', 'price', 'how much', 'is it free']):
        return """Yes! MusicChain is **FREE to join**! 🎉

💰 **What's Free:**
- Account creation
- Outer Ring access
- Music discovery
- Basic features

💎 **Premium Features:**
- Member Ring (upgraded membership)
- Hall of Fame Theater access
- Advanced recommendations
- Special programming

You can start exploring right away at no cost. Upgrade anytime for premium features!"""
    
    # Security questions (moved up before theater)
    if any(word in message_lower for word in ['security', 'safe', 'secure', 'privacy', 'how safe']):
        return """MusicChain takes security very seriously! Here's how we protect you:

🔒 **Security Features:**
- **Blockchain Technology**: Your data and transactions are cryptographically secured
- **Encrypted Connections**: All data transfers use HTTPS encryption
- **Secure Authentication**: Password protection and session management
- **Regular Security Updates**: We continuously improve our security measures

🛡️ **Your Privacy:**
- Your personal information is protected
- Blockchain transactions are transparent but pseudonymous
- We follow industry best practices for data protection

Your music and data are in safe hands with MusicChain!"""
    
    # Earning money questions
    if any(word in message_lower for word in ['earn money', 'make money', 'how to earn', 'monetize', 'income']):
        return """Great question! Here's how you can earn on MusicChain:

💰 **Ways to Earn:**
- **Create & Upload Music**: Mint tracks as NFTs and earn from every play
- **Get Plays & Likes**: Earn McCC tokens when users interact with your music
- **Collect Royalties**: Smart contracts ensure creators get 100% of royalties
- **Trade Resources**: Buy/sell McCC, FUEL, and GAS on exchanges
- **Participate**: Earn through interactions and community engagement

🎵 **For Artists:**
- Keep 100% ownership of your music
- Earn McCC from every interaction
- Build your fanbase and monetize directly

Start creating and earning today!"""
    
    # iThree Resources questions
    if any(word in message_lower for word in ['resources', 'mccc', 'fuel', 'gas', 'ithree resources']):
        return """MusicChain has three main resources you can manage:

🪙 **McCC (MusicChain-Coin):**
- Primary currency for music transactions
- Earned from plays, likes, and boosts
- Can be traded for ITC or external crypto
- Used for premium features

⛽ **FUEL (Active Action-Points):**
- Used for active interactions (playing, liking, boosting)
- Consumed when you take actions
- Regenerates over time
- Can be collected and stacked

🛢️ **GAS (Passive Action-Points):**
- Used for passive operations
- Slowly burns during background processes
- Can be saved or let it burn naturally
- Affects your interaction limits

🔄 **Trading & Management:**
- Collect resources through activity
- Stack them for later use
- Trade on internal and external exchanges
- Convert McCC to ITC for better contracts

Each resource plays a unique role in MusicChain ecosystem!"""
    
    # Interaction Points (IA) questions
    if any(word in message_lower for word in ['interaction', 'ia', 'aia', 'sia', 'pia', 'tia', 'interaction points']):
        return """MusicChain has 4 types of Interaction Points (IAs):

⚡ **AIA (Advertising-Interactions):**
- Advertising engagement and interactions
- Ad campaign participation
- Promotional content interactions
- Marketing-related activities

🔥 **SIA (Live Session-Interactions):**
- Live session participation
- Real-time engagement
- Interactive live performances
- Session-based interactions

💥 **PIA (Profile-Interactions):**
- User profile interactions
- Following, messaging, profile visits
- Social engagement between users
- Community building activities

🚀 **TIA (Track-Interactions):**
- Track-based interactions
- Playing, liking, boosting tracks
- Commenting and sharing music
- Artist-fan connections

Each interaction type earns different rewards and contributes to your overall activity level!"""
    
    # Exchange questions
    if any(word in message_lower for word in ['exchange', 'trade', 'swap', 'itc', 'convert']):
        return """MusicChain offers flexible exchange options:

🔄 **Internal Exchanges:**
- **McCC → ITC**: Convert MusicChain-Coin to iThreeCoin for better contracts
- **ITC → McCC**: Trade ITC back for McCC when needed
- **Resource Trading**: Exchange FUEL/GAS for other resources

💱 **External Exchanges:**
- **ITC to External Crypto**: Trade ITC for Bitcoin, Ethereum, etc.
- **MoneySwap Integration**: Connect with external exchanges
- **Fiat Options**: Convert to traditional currencies

📈 **Benefits of ITC:**
- Better contract terms
- Enhanced platform features
- Premium membership benefits
- Lower transaction fees

Exchange through your dashboard or authorized trading partners!"""
    
    # Offchain questions
    if any(word in message_lower for word in ['offchain', 'off-chain', 'offchain operations', 'off chain']):
        return """⚡ **Off-Chain Operations on MusicChain:**

Off-chain operations allow ultra-fast, zero-gas interactions while preserving full cryptographic integrity:

💨 **Instant Playtime & Streaming Tracking:**
- High-frequency playback increments are buffered off-chain in real-time.
- Consolidates hundreds of microseconds into verifiable summary blocks.

🛡️ **State Channels & Deferred Commits:**
- Frequent interactions (likes, micro-rewards, listening pings) run with zero latency.
- Periodically batched and settled directly to the I3lockchain when thresholds are reached.

🔗 **Bridge to On-Chain:**
- Keeps user experiences instantaneous without network congestion or unnecessary gas fees!"""

    # IX3 bridge questions
    if any(word in message_lower for word in ['ix3 bridge', 'ix3 tunnel', 'bridge', 'ix3']):
        return """🌉 **The IX3 Smart Contract Tunnel & Bridge:**

The IX3 bridge connects MusicChain's native economy to external ecosystems and on-chain networks:

🚀 **Cross-Chain Liquidity & Settlement:**
- Safely bridges assets, McCC, and ITC tokens across chain boundaries.
- Uses cryptographic chunk audits and multi-node consensus.

🔒 **Smart Contract Tunneling:**
- Fast, automated asset swaps with verifiable proof-of-work/stake guarantees.
- Explore the bridge live via the [ix3 Smart Contract Tunnel](/ix3_sc_tunnel/) or [On-Chain Treasury](/on_chain/)!"""
    
    # I3lockchain questions
    if any(word in message_lower for word in ['i3lockchain', 'blockchain', 'block', 'genesis', 'pentablock', 'itc block']):
        return """The I3lockchain is MusicChain's innovative 5-layer blockchain system! Here's how it works:

🧱 **Genesis Block:**
- The very first block that started the entire chain
- Contains initial system setup and first transactions
- Foundation for all subsequent blocks

🌐 **Genesis PentaBlock:**
- First block in 5-layer PentaBlock system
- Initiates multi-layer architecture
- Handles complex multi-operation processing

🎯 **Block Types in I3lockchain:**

🎧 **Listenings Blocks:**
- Record track plays and listening sessions
- Generate rewards for artists and listeners
- Track music consumption patterns

🔁 **Interaction Blocks:**
- Handle user interactions (likes, follows, comments)
- Process AIA, SIA, PIA, and TIA interactions
- Generate McCC and activity rewards

🎼 **Generation Blocks:**
- Create new resources (McCC, FUEL, GAS)
- Handle staking and generation rewards
- Maintain ecosystem balance

🎼 **Daily Blocks:**
- Process daily rewards and statistics
- Handle recurring system operations
- Calculate daily activity bonuses

♻️ **Trade Blocks:**
- Process resource trades and exchanges
- Handle McCC ↔ ITC conversions
- Manage marketplace transactions

🛍️ **Shop Blocks:**
- Process shop purchases and transactions
- Handle premium feature acquisitions
- Manage commercial activities

🎥 **Live Session Blocks:**
- Record live session interactions
- Process SIA (Live Session Interactions)
- Handle real-time engagement data

🟥 **ITC Sub-Blocks:**
- Handle iThreeCoin transactions
- Process premium currency operations
- Manage ITC minting and transfers

🟪 **Main ITC Blocks:**
- Primary ITC transaction blocks
- Handle large-scale ITC operations
- Maintain ITC ledger integrity

🔍 **How to Explore:**
- Visit the I3lockchain view page to see all blocks
- Use search filters to find specific block types
- Each block shows transactions, timestamps, and hashes
- Blocks are cryptographically linked for security

The I3lockchain ensures transparency, security, and fair reward distribution across the entire MusicChain ecosystem!"""
    
    # Resource Generation questions
    if any(word in message_lower for word in ['generate', 'generation', 'how generated', 'pentablockchain']):
        return """MusicChain uses the innovative Pentablockchain system with 5 generation methods:

🏗️ **The Pentablockchain:**
1. **Play-Based Generation**: Earn from track plays
2. **Interaction Mining**: Generate through user interactions
3. **Creation Rewards**: Earn from uploading content
4. **Staking Yields**: Generate by holding resources
5. **Community Contributions**: Earn from platform participation

🔄 **How Resources Are Generated:**
- **McCC**: Generated through music interactions and plays
- **FUEL**: Active points from engagement
- **GAS**: Passive points from system operations
- **ITC**: Premium coin from conversions and staking

⛓️ **I3lockchain Technology:**
- 5-layer blockchain architecture
- Each layer handles different operations
- Optimized for music streaming
- Ensures fair distribution
- Maintains network security

Every action you take contributes to ecosystem and generates rewards!"""
    
    # Ring information
    if any(word in message_lower for word in ['rings', 'ring', 'levels', 'kugel']):
        return """Great question! The KI MusicChain District has 3 main rings:
        
🔵 **Outer Ring** (Level 1): Where you are now - Public discovery and basic features
🟡 **Member Ring** (Level 2): Member-only recommendations and insights  
🔴 **Hall of Fame Theater** (Level 4): Curated showcases and special programming

Each deeper ring requires higher membership levels. Would you like to know more about any specific ring?"""
    
    # Access questions
    if any(word in message_lower for word in ['access', 'how do i get', 'upgrade', 'membership']):
        if user_level >= 2:
            return f"You already have good access at level {user_level}! The Theater is available to you. For even more features, consider upgrading your membership."
        else:
            return "To access deeper rings like the Member Ring and Theater, you'll need to upgrade your membership. Check your account settings for upgrade options!"
    
    # Theater questions (moved to end)
    if any(word in message_lower for word in ['theater', 'dj', 'radio', 'music']):
        if user_level >= 2:
            return "The Hall of Fame Theater is amazing! It features AI-curated radio shows, dynamic track mixing, and special programming. You have access - would you like me to take you there?"
        else:
            return f"The Hall of Fame Theater is our premium AI DJ experience! It requires higher membership levels. You're currently at level {user_level}, so you'd need to upgrade to access this incredible music experience."
    
    # MusicChain questions
    if any(word in message_lower for word in ['musicchain', 'blockchain', 'tracks', 'music']):
        return "MusicChain is a revolutionary music platform built on blockchain technology! Tracks are minted as unique digital assets, artists get fair compensation, and fans can truly own and support the music they love."
    
    # Membership benefits questions
    if any(word in message_lower for word in ['membership benefits', 'benefits', 'higher level', 'premium benefits', 'what benefits', 'membership tiers']):
        return f"""Great question! Here are the membership benefits at different levels:

🏆 **Current Level {user_level} Benefits:**
- Outer Ring access
- Basic music discovery
- KAI chat assistance
- Profile creation
- Track listening

🎯 **Level 2+ Benefits:**
- Member Ring access
- Advanced recommendations
- Personalized insights
- Enhanced analytics
- Priority support

🎭 **Level 4+ Benefits:**
- Hall of Fame Theater access
- AI DJ experiences
- Curated programming
- Special events
- Premium content

💎 **Higher Level Benefits:**
- Lower transaction fees
- Better resource generation rates
- Exclusive features
- Advanced trading options
- Premium marketplace access

Ready to upgrade? Check your account settings for membership options!"""
    
    # Page library/navigation questions
    if any(word in message_lower for word in ['pages', 'library', 'sitemap', 'what pages', 'find page', 'go to', 'navigate', 'link to', 'navigate to another page', 'navigation', 'help navigate']):
        return """I can help you navigate to any page on MusicChain! Here's our complete page library:

🏠 **Main Pages:**
- **Frontpage**: Main landing page
- **Index**: Music discovery and streaming
- **Library**: Your personal music library
- **Live**: Live sessions and performances

🎵 **Music Features:**
- **Stream**: Music streaming interface
- **Feed**: Community feed and updates
- **Trading Market**: Music trading marketplace
- **Track Blockchain**: Blockchain explorer

👤 **User Pages:**
- **Profile**: Your personal profile page
- **Analytics**: Your music analytics
- **Notifications**: Your notifications
- **Wallet**: Your wallet management

💰 **Economy:**
- **Cash**: Cash management
- **Shop**: Music shop and marketplace
- **Membership**: Membership tiers and benefits

🎭 **KI District:**
- **KI District Home**: KAI guide and district hub
- **Theater**: AI DJ and radio shows

📊 **Insights & Analytics:**
- **Insights**: Platform insights and statistics
- **Insights Diary**: Personal insights diary
- **Dashboard**: Admin dashboard overview

🔗 **Blockchain & Tech:**
- **I3lockchain View**: Full blockchain explorer
- **On-Chain**: On-chain operations
- **MusicChain**: MusicChain information

🎮 **Interactive:**
- **Effectificienty**: Productivity tools
- **More**: Additional features and tools

🌐 **Community:**
- **Discord**: Join our Discord community
- **Advertising**: Advertising and discovery

Just tell me which page you'd like to visit, and I can provide the direct link! For example: "take me to the shop" or "I want to see the blockchain"."""
    
    # Specific page navigation requests
    if any(word in message_lower for word in ['take me to', 'go to', 'navigate to', 'show me', 'open']):
        # Main pages
        if any(word in message_lower for word in ['frontpage', 'home', 'main']):
            return f"Here's the link to Frontpage: {url_for('frontpage')} - This is our main landing page with an overview of MusicChain!"
        
        if any(word in message_lower for word in ['index', 'music', 'discover', 'streaming']):
            return f"Here's the link to Index page: {url_for('index')} - Discover and stream amazing music on MusicChain!"
        
        if any(word in message_lower for word in ['library', 'my music', 'collection']):
            return f"Here's the link to your Library: {url_for('library')} - Access your personal music collection and favorites!"
        
        if any(word in message_lower for word in ['live', 'session', 'live session']):
            return f"Here's the link to Live Sessions: {url_for('live_session')} - Join live music sessions and performances!"
        
        # Economy pages
        if any(word in message_lower for word in ['shop', 'buy', 'purchase', 'store']):
            return f"Here's the link to Shop: {url_for('shop')} - Browse and purchase music, features, and more!"
        
        if any(word in message_lower for word in ['cash', 'money', 'balance']):
            return f"Here's the link to Cash management: {url_for('cash')} - Manage your cash balance and transactions!"
        
        if any(word in message_lower for word in ['wallet', 'funds']):
            return f"Here's the link to your Wallet: {url_for('wallet')} - Manage your wallet and cryptocurrency!"
        
        if any(word in message_lower for word in ['membership', 'upgrade', 'tier']):
            return f"Here's the link to Membership: {url_for('membership')} - Explore membership tiers and upgrade your account!"
        
        # Blockchain pages
        if any(word in message_lower for word in ['blockchain', 'block', 'chain', 'explorer']):
            return f"Here's the link to Blockchain Explorer: {url_for('track_blockchain')} - Explore MusicChain blockchain and view transactions!"
        
        if any(word in message_lower for word in ['on chain', 'onchain']):
            return f"Here's the link to On-Chain operations: {url_for('on_chain_bp.on_chain')} - Access on-chain features and operations!"
        
        # Community pages
        if any(word in message_lower for word in ['discord', 'chat', 'community']):
            return f"Here's the link to our Discord: {url_for('discord')} - Join our Discord community and connect with other music lovers!"
        
        if any(word in message_lower for word in ['feed', 'social', 'updates']):
            return f"Here's the link to Feed: {url_for('feed')} - See the latest updates and community activity!"
        
        # Trading
        if any(word in message_lower for word in ['trading', 'market', 'trade', 'exchange']):
            return f"Here's the link to Trading Market: {url_for('trading_market')} - Trade music and resources in our marketplace!"
        
        # Analytics
        if any(word in message_lower for word in ['analytics', 'stats', 'statistics', 'insights']):
            return f"Here's the link to Insights: {url_for('insights')} - View platform insights and detailed statistics!"
        
        # KI District
        if any(word in message_lower for word in ['ki district', 'district', 'kai']):
            return f"Here's the link to KI District: {url_for('ki_district.district_home')} - Visit KI District and chat with me, KAI!"
        
        # Theater
        if any(word in message_lower for word in ['theater', 'dj', 'radio']):
            if user_level >= 2:
                return f"Here's the link to Theater: {url_for('ki_district.theater')} - Enjoy AI DJ and radio shows!"
            else:
                return f"The Theater requires membership level 2 or higher. You're currently at level {user_level}. Upgrade your membership to access the AI DJ experience: {url_for('membership')}"
    
    # Help/what can you do
    if any(word in message_lower for word in ['help', 'what can you do', 'features']):
        return """I can help you with:
🔍 Explaining district rings and features
🔑 Understanding access requirements  
🎭 Telling you about Theater and AI DJ
🎵 Answering questions about MusicChain
📊 Explaining membership benefits
👤 Account creation and sign-up help
🔒 Security and privacy information
💰 Earning money and monetization
🪙 Resources (McCC, FUEL, GAS) explained
⚡ Interaction Points (IA) details
💱 Trading and exchange information
🏗️ Resource generation and blockchain
🧱 I3lockchain and block types explained
🗺️ Page navigation and site links
🚀 Guiding you to any page on MusicChain

What would you like to know more about?"""
    
    # Default responses
    responses = [
        "That's interesting! While I focus on helping you navigate the KI MusicChain District, I'm always learning. Is there something specific about rings, resources, or features you'd like to explore?",
        "I appreciate your question! My main purpose is to guide you through the district's features, resources, and earning opportunities. Would you like to know more about accessing different areas or how to earn on MusicChain?",
        f"Thanks for chatting! I'm here to help you make the most of your level {user_level} access. What aspect of MusicChain interests you most - district features, earning opportunities, or resource management?"
    ]
    
    return random.choice(responses)


@ki_district_bp.route("/kai-chat", methods=["POST"])
@ki_district_bp.route("/member-chat", methods=["POST"])
def kai_chat():
    """KAI chat endpoint - handles user messages and returns AI responses for outer & member rings"""
    try:
        data = request.get_json()
        if not data or 'message' not in data:
            return jsonify({"error": "No message provided"}), 400
        
        user_message = data['message'].strip()
        if not user_message:
            return jsonify({"error": "Empty message"}), 400
        
        # Get user context
        user_level = _get_user_membership_level()
        
        # Check if member-specific query or recommendation
        msg_lower = user_message.lower()
        if any(w in msg_lower for w in ['recommend', 'recommendation', 'recommend music', 'music for me']):
            try:
                # Curate personalized recommendations from top tracks
                top_tracks = Track.query.filter(Track.title.isnot(None)).order_by(
                    Track.listenings.desc(),
                    Track.stored_mccc.desc()
                ).limit(3).all()
                if top_tracks:
                    rec_lines = [f"🎵 **{t.title}** by {getattr(t, 'artistname', 'Unknown Artist')} (Genre: {t.genre or 'All'}, BPM: {t.bpm or 'N/A'})" for t in top_tracks]
                    kai_response = "🎧 **KAI Member Music Recommendations:**\n\n" + "\n".join(rec_lines) + f"\n\n👉 Head over to the [Stream]({url_for('stream')}) or [Library]({url_for('library')}) to listen now!"
                else:
                    kai_response = f"🎧 Check out the hottest tracks currently streaming on MusicChain in our [Stream]({url_for('stream')})!"
                return jsonify({"response": kai_response})
            except Exception as ex:
                logger.warning(f"Error fetching track recommendations: {ex}")

        if any(w in msg_lower for w in ['playlist', 'create a playlist', 'create playlist']):
            return jsonify({"response": f"🎶 As an Iron-tier member, you have access to create and manage personal playlists! Visit [Playlists]({url_for('playlists')}) to build your collection."})

        if any(w in msg_lower for w in ['analytics', 'show my analytics', 'my analytics', 'insights']):
            user_analytics_url = url_for('user_analytics', username=current_user.username) if (current_user.is_authenticated and hasattr(current_user, 'username')) else url_for('insights')
            return jsonify({"response": f"📊 Here is your analytics hub: [My Analytics]({user_analytics_url}). You can inspect listenings, IA points, and resource earnings in real time."})

        if any(w in msg_lower for w in ['member benefits', 'trading benefits', 'exclusive content']):
            return jsonify({"response": f"🌟 **Iron Member Benefits:**\n- Up to 2 Playlists (31 tracks per playlist)\n- Real-time Analytics & Token tracking\n- Trading in the [Trading Market]({url_for('trading_market')})\n- Community Pulse & AI Guidance in KI District!"})

        # Generate KAI response
        kai_response = _kai_generate_response(user_message, user_level)
        
        return jsonify({"response": kai_response})
        
    except Exception as e:
        return jsonify({"error": f"Server error: {str(e)}"}), 500
