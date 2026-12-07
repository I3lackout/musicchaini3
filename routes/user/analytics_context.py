"""Full analytics template context for analytics.html."""

from collections import defaultdict

from sqlalchemy import func

from extensions import db
from routes.helpers.helpers import safe_decimal
from routes.tier.tier_functions import compute_track_reward_totals
from routes.user.listening_stats import listening_stats_for_user, listening_listened_timeline
from routes.interactions.pia_economics import summarize_user_pia_stats
from routes.user.sia_aia_analytics import summarize_user_aia_stats, summarize_user_sia_stats
from blockchain_models import (
    Track,
    UserLike,
    UserBoost,
    TrackFollower,
    Downloadings,
    Commentings,
    UserComments,
    UserFollower,
    UserListening,
    PInteraction,
)

MCCC_RATES_LISTENER = {
    'per_sec': 0.00000000361,
    'like_count': 0.00016,
    'boost_count': 0.00016,
    'track_followers_count': 0.025,
    'downloads_count': 0.231,
    'comment_count': 0.00016,
}
MCCC_RATES_LISTENING = {
    'per_sec': 0.0000003521316,
    'like_count': 0.00023,
    'boost_count': 0.00023,
    'track_followers_count': -0.025,
    'downloads_count': -0.231,
    'comment_count': 0.00023,
}
MCCC_RATES_CHAIN = {
    'per_sec': 0.00000000301,
    'like_count': 0.00120,
    'boost_count': 0.00120,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': 0.00120,
}

FUEL_RATES_LISTENING = {
    'per_sec': 0.0000000045313,
    'like_count': 0.00620,
    'boost_count': 0.00120,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': 0.00370,
}
FUEL_RATES_LISTENER = {
    'per_sec': -0.0000007,
    'like_count': -0.00850,
    'boost_count': -0.00350,
    'track_followers_count': -0.00380,
    'downloads_count': -0.00350,
    'comment_count': -0.00100,
}
FUEL_RATES_CHAIN = {
    'per_sec': 0.0000000274,
    'like_count': 0.00120,
    'boost_count': 0.00120,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': 0.00120,
}

GAS_RATES_LISTENER = {
    'per_sec': 0.00000000361,
    'like_count': -0.00280,
    'boost_count': 0.00220,
    'track_followers_count': -0.00280,
    'downloads_count': -0.00280,
    'comment_count': -0.00280,
}
GAS_RATES_LISTENING = {
    'per_sec': -0.0000000131,
    'like_count': 0.00120,
    'boost_count': -0.00380,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': -0.00130,
}
GAS_RATES_CHAIN = {
    'per_sec': 0.0000000381,
    'like_count': 0.00120,
    'boost_count': 0.00120,
    'track_followers_count': 0.00120,
    'downloads_count': 0.00120,
    'comment_count': 0.00120,
}

def tracks_data_for_user(user):
    if user is None:
        return []
    # Track already imported from main blockchain_models
    user_tracks = Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False).all()
    if not user_tracks:
        return []
    return [(track, user) for track in user_tracks]

def all_tracks_data():
    """
    Query all tracks along with their owners (users).
    Returns a list of tuples: (Track, User)
    """
    results = (
        db.session.query(Track, User)
        .join(User, Track.user_id == User.id)
        .all()
    )
    return results

def compute_received_tokens(track):
    safe_playtime = max(track.playtime or 0, 0)

    playtime_mccc = round(safe_playtime * 0.00000000361, 10)
    playtime_fuel = round(safe_playtime * 0.0000000045313, 10)
    playtime_gas = round(safe_playtime * -0.0000000131, 10)

    # Interaction counts
    likes = track.like_count or 0
    boosts = track.boost_count or 0
    follows = track.track_followers_count or 0
    downloads = track.downloads_count or 0
    comments = track.comment_count or 0

    # Interaction McCC (receiver)
    mccc = playtime_mccc \
        + likes * 0.00016 \
        + boosts * 0.00016 \
        + follows * 0.025 \
        + downloads * 0.231 \
        + comments * 0.00016

    # Interaction Fuel (receiver)
    fuel = playtime_fuel \
        + likes * 0.00620 \
        + boosts * 0.00120 \
        + follows * 0.00120 \
        + downloads * 0.00120 \
        + comments * 0.00370

    # Interaction Gas (receiver)
    gas = playtime_gas \
        + likes * -0.00280 \
        + boosts * 0.00220 \
        + follows * -0.00280 \
        + downloads * -0.00280 \
        + comments * -0.00280

    return {
        "McCC": round(mccc, 10),
        "Fuel": round(fuel, 10),
        "Gas": round(gas, 10)
    }

def compute_given_tokens(track):
    # Playtime contributions (listener)
    safe_playtime = max(track.playtime or 0, 0)

    playtime_mccc = round(safe_playtime * 0.0000003521316, 10)
    playtime_fuel = round(safe_playtime * -0.0000007, 10)
    playtime_gas = round(safe_playtime * 0.0000003, 10)

    # Interaction counts
    likes = track.like_count or 0
    boosts = track.boost_count or 0
    follows = track.track_followers_count or 0
    downloads = track.downloads_count or 0
    comments = track.comment_count or 0

    # Interaction McCC (sender)
    mccc = playtime_mccc \
        + likes * 0.00023 \
        + boosts * 0.00023 \
        + follows * -0.025 \
        + downloads * -0.231 \
        + comments * 0.00023

    # Interaction Fuel (sender)
    fuel = playtime_fuel \
        + likes * -0.00850 \
        + boosts * -0.00350 \
        + follows * -0.00380 \
        + downloads * -0.00350 \
        + comments * -0.00100

    # Interaction Gas (sender)
    gas = playtime_gas \
        + likes * 0.00120 \
        + boosts * -0.00380 \
        + follows * 0.00120 \
        + downloads * 0.00120 \
        + comments * -0.00130

    return {
        "McCC": round(mccc, 10),
        "Fuel": round(fuel, 10),
        "Gas": round(gas, 10)
    }


def build_user_analytics_context(user, user_status=None, *, apply_continuity_overlay: bool = True):
    tracks_data_list = tracks_data_for_user(user)
    resource_tokens = ('mccc', 'fuel', 'gas')
    listening_rewards_totals = {
        'listener': {token: 0.0 for token in resource_tokens},
        'creator': {token: 0.0 for token in resource_tokens},
        'musicchain': {token: 0.0 for token in resource_tokens},
    }
    for track, owner in tracks_data_list:
        reward_summary = compute_track_reward_totals(track)
        listenings_breakdown = reward_summary['breakdown'].get('listenings')
        if listenings_breakdown:
            for token in resource_tokens:
                listening_rewards_totals['listener'][token] += listenings_breakdown['listener'][token]
                listening_rewards_totals['creator'][token] += listenings_breakdown['creator'][token]
                listening_rewards_totals['musicchain'][token] += listenings_breakdown['chain'][token]

    processed_tracks_data = []
    totals = defaultdict(lambda: {'mccc': 0.0, 'fuel': 0.0, 'gas': 0.0, 'total': 0.0})
    guest = None
    title = "MusicChain - Analytics"
    track = Track.query.filter_by(user_id=user.id, is_deleted=False).first() or Track.query.first()

    given_playtime = (
        db.session.query(db.func.sum(UserListening.playtime))
        .join(Track)
        .filter(Track.user_id != user.id)
        .scalar() or 0  # Ensure fallback to 0 if None
    )

    given_playtime_d = safe_decimal(given_playtime)

    listened_mccc = (given_playtime_d * safe_decimal('0.0000003521316'))
    listened_fuel = (given_playtime_d * safe_decimal('-0.0000007'))
    listened_gas = (given_playtime_d * safe_decimal('0.0000003'))
    liked_count_mccc = safe_decimal(UserLike.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('0.00023')
    liked_count_fuel = safe_decimal(UserLike.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('-0.00850')
    liked_count_gas = safe_decimal(UserLike.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('0.00120')
    boosted_count_mccc = safe_decimal(UserBoost.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('0.00023')
    boosted_count_fuel = safe_decimal(UserBoost.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('-0.00350')
    boosted_count_gas = safe_decimal(UserBoost.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('-0.00380')
    followed_count_mccc = safe_decimal(TrackFollower.query.filter(TrackFollower.followed_id != user.id).count()) * safe_decimal('-0.025')
    followed_count_fuel = safe_decimal(TrackFollower.query.filter(TrackFollower.followed_id != user.id).count()) * safe_decimal('-0.00350')
    followed_count_gas = safe_decimal(TrackFollower.query.filter(TrackFollower.followed_id != user.id).count()) * safe_decimal('0.00120')
    downloaded_count_mccc = safe_decimal(Downloadings.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('-0.231')
    downloaded_count_fuel = safe_decimal(Downloadings.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('-0.00350')
    downloaded_count_gas = safe_decimal(Downloadings.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('0.00120')
    commented_count_mccc = safe_decimal(Commentings.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('0.00023')
    commented_count_fuel = safe_decimal(Commentings.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('-0.00100')
    commented_count_gas = safe_decimal(Commentings.query.join(Track).filter(Track.user_id != user.id).count()) * safe_decimal('-0.00130')


    # Total playtime of current user's tracks that others listened to
    listening_mccc = safe_decimal(listening_rewards_totals['creator']['mccc'])
    listening_fuel = safe_decimal(listening_rewards_totals['creator']['fuel'])
    listening_gas = safe_decimal(listening_rewards_totals['creator']['gas'])
    like_count_mccc = safe_decimal(UserLike.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00016')
    like_count_fuel = safe_decimal(UserLike.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00620')
    like_count_gas = safe_decimal(UserLike.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('-0.00280')
    boost_count_mccc = safe_decimal(UserBoost.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00016')
    boost_count_fuel = safe_decimal(UserBoost.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00120')
    boost_count_gas = safe_decimal(UserBoost.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00220')
    follow_count_mccc = safe_decimal(TrackFollower.query.filter(TrackFollower.followed_id == user.id).count()) * safe_decimal('0.025')
    follow_count_fuel = safe_decimal(TrackFollower.query.filter(TrackFollower.followed_id == user.id).count()) * safe_decimal('0.00120')
    follow_count_gas = safe_decimal(TrackFollower.query.filter(TrackFollower.followed_id == user.id).count()) * safe_decimal('-0.00280')
    download_count_mccc = safe_decimal(Downloadings.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.231')
    download_count_fuel = safe_decimal(Downloadings.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00120')
    download_count_gas = safe_decimal(Downloadings.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00120')
    comment_count_mccc = safe_decimal(Commentings.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00016')
    comment_count_fuel = safe_decimal(Commentings.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00370')
    comment_count_gas = safe_decimal(Commentings.query.join(Track).filter(Track.user_id == user.id).count()) * safe_decimal('0.00030')

    total_mccc = safe_decimal(listened_mccc) + safe_decimal(listening_mccc)
    total_fuel = safe_decimal(listened_fuel) + safe_decimal(listening_fuel)
    total_gas = safe_decimal(listened_gas) + safe_decimal(listening_gas)

    # LIKES
    total_like_mccc = safe_decimal(liked_count_mccc) + safe_decimal(like_count_mccc)
    total_like_fuel = safe_decimal(liked_count_fuel) + safe_decimal(like_count_fuel)
    total_like_gas = safe_decimal(liked_count_gas) + safe_decimal(like_count_gas)

    # BOOSTS
    total_boost_mccc = safe_decimal(boosted_count_mccc) + safe_decimal(boost_count_mccc)
    total_boost_fuel = safe_decimal(boosted_count_fuel) + safe_decimal(boost_count_fuel)
    total_boost_gas = safe_decimal(boosted_count_gas) + safe_decimal(boost_count_gas)

    # FOLLOWS
    total_follow_mccc = safe_decimal(followed_count_mccc) + safe_decimal(follow_count_mccc)
    total_follow_fuel = safe_decimal(followed_count_fuel) + safe_decimal(follow_count_fuel)
    total_follow_gas = safe_decimal(followed_count_gas) + safe_decimal(follow_count_gas)

    # DOWNLOADS
    total_download_mccc = downloaded_count_mccc + download_count_mccc
    total_download_fuel = downloaded_count_fuel + download_count_fuel
    total_download_gas = downloaded_count_gas + download_count_gas

    # COMMENTS
    total_comment_mccc = commented_count_mccc + comment_count_mccc
    total_comment_fuel = commented_count_fuel + comment_count_fuel
    total_comment_gas = commented_count_gas + comment_count_gas

    # GRAND TOTALS
    total_total_mccc = (
        total_mccc +
        total_like_mccc +
        total_boost_mccc +
        total_follow_mccc +
        total_download_mccc +
        total_comment_mccc
    )

    total_total_fuel = (
        total_fuel +
        total_like_fuel +
        total_boost_fuel +
        total_follow_fuel +
        total_download_fuel +
        total_comment_fuel
    )

    total_total_gas = (
        total_gas +
        total_like_gas +
        total_boost_gas +
        total_follow_gas +
        total_download_gas +
        total_comment_gas
    )

    # PIA stats from real DB counts × monolith economics (pia_economics.py)
    interaction_stats = summarize_user_pia_stats(user.id)

    received_data_pia = db.session.query(
            func.count(PInteraction.id).label("count"),
        ).filter_by(target_user_id=user.id).first()[0]

    given_data_pia = db.session.query(
            func.count(PInteraction.id).label("count"),
        ).filter_by(user_id=user.id).first()[0]

    summary = {"given": {"count": 0, "mccc": 0, "fuel": 0, "gas": 0},
       "received": {"count": 0, "mccc": 0, "fuel": 0, "gas": 0}}

    for stats in interaction_stats.values():
        for key in summary:
            for subkey in summary[key]:
                summary[key][subkey] += stats[key][subkey]

    # Add combined totals:
    summary['given']['total'] = summary['given']['mccc'] + summary['given']['fuel'] + summary['given']['gas']
    summary['received']['total'] = summary['received']['mccc'] + summary['received']['fuel'] + summary['received']['gas']

    # Optional grand total (all combined):
    summary['grand_total'] = summary['given']['total'] + summary['received']['total']

    total_received = {
        "mccc": summary['received']['mccc'],
        "fuel": summary['received']['fuel'],
        "gas": summary['received']['gas'],
        "total": summary['received']['total'],
    }

    total_given = {
        "mccc": summary['given']['mccc'],
        "fuel": summary['given']['fuel'],
        "gas": summary['given']['gas'],
        "total": summary['given']['total'],
    }

    total_overall = {
        "mccc": total_received['mccc'] - total_given['mccc'],
        "fuel": total_received['fuel'] - total_given['fuel'],
        "gas": total_received['gas'] - total_given['gas'],
        "total": summary['grand_total'],
    }

    sia_bundle = summarize_user_sia_stats(user.id)
    sia_stats = sia_bundle["stats"]
    sia_total_viewer = sia_bundle["total_viewer"]
    sia_total_host = sia_bundle["total_host"]
    sia_total_overall = sia_bundle["total_overall"]

    aia_bundle = summarize_user_aia_stats(user.id)
    aia_chart_stats = aia_bundle["chart_stats"]
    aia_creator_campaigns = aia_bundle["creator_campaigns"]
    aia_viewer_campaigns = aia_bundle["viewer_campaigns"]
    aia_total_creator = aia_bundle["total_creator"]
    aia_total_viewer = aia_bundle["total_viewer"]
    aia_total_overall = aia_bundle["total_overall"]

    # Basic metrics
    uploaded_tracks_count = Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False).count()
    num_followers = UserFollower.query.filter_by(profile_followed_id=user.id).count()
    num_followings = UserFollower.query.filter_by(profile_follower_id=user.id).count()

    upload_passes = []
    base_upload_quota = 5
    try:
        from economics.entitlements import get_user_upload_passes, base_upload_limit
        base_upload_quota = base_upload_limit(getattr(user, "badge", None))
        upload_passes = get_user_upload_passes(user.id)
    except Exception:
        pass
    active_upload_passes_count = sum(1 for p in upload_passes if p.get("is_active"))
    consumed_upload_passes_count = sum(1 for p in upload_passes if p.get("is_consumed"))
    listening = listening_stats_for_user(user)
    listen_timeline = listening_listened_timeline(user)
    just_listened_points = listen_timeline["points"]
    total_received_listenings = listening["total_received_listenings"]
    total_received_playtime = listening["total_received_playtime"]
    total_given_listenings = listening["total_given_listenings"]
    total_given_playtime = listening["total_given_playtime"]
    # Track interaction counts
    track_following_count = TrackFollower.query.filter_by(follower_id=user.id).count()
    track_follow_count = TrackFollower.query.filter_by(followed_id=user.id).count()

    likening_count = UserLike.query.filter_by(user_id=user.id).count()
    like_count = (
        db.session.query(db.func.count(UserLike.id))
        .join(Track, UserLike.track_id == Track.id)
        .filter(Track.user_id == user.id)
        .scalar() or 0
    )

    boosting_count = UserBoost.query.filter_by(user_id=user.id).count()
    boost_count = (
        db.session.query(db.func.count(UserBoost.id))
        .join(Track, UserBoost.track_id == Track.id)
        .filter(Track.user_id == user.id)
        .scalar() or 0
    )

    downloading_count = Downloadings.query.filter_by(user_id=user.id).count()
    download_count = (
        db.session.query(db.func.count(Downloadings.id))
        .join(Track, Downloadings.track_id == Track.id)
        .filter(Track.user_id == user.id)
        .scalar() or 0
    )

    commenting_count = UserComments.query.filter_by(user_id=user.id).count()
    comment_count = (
        db.session.query(db.func.count(UserComments.id))
        .join(Track, UserComments.track_id == Track.id)
        .filter(Track.user_id == user.id)
        .scalar() or 0
    )

    # Optional: List of tracks uploaded by the user
    user_tracks = Track.query.filter_by(user_id=user.id).filter(Track.is_deleted == False).all()

    ctx = {
        'guest': guest,
        'title': title,
        'user': user,
        'user_status': user_status,
        'track': track,
        'processed_tracks_data': processed_tracks_data,
        'MCCC_RATES_LISTENER': MCCC_RATES_LISTENER,
        'MCCC_RATES_LISTENING': MCCC_RATES_LISTENING,
        'MCCC_RATES_CHAIN': MCCC_RATES_CHAIN,
        'FUEL_RATES_LISTENER': FUEL_RATES_LISTENER,
        'FUEL_RATES_LISTENING': FUEL_RATES_LISTENING,
        'FUEL_RATES_CHAIN': FUEL_RATES_CHAIN,
        'GAS_RATES_LISTENER': GAS_RATES_LISTENER,
        'GAS_RATES_LISTENING': GAS_RATES_LISTENING,
        'GAS_RATES_CHAIN': GAS_RATES_CHAIN,
        'uploaded_tracks_count': uploaded_tracks_count,
        'upload_passes': upload_passes,
        'base_upload_quota': base_upload_quota,
        'active_upload_passes_count': active_upload_passes_count,
        'consumed_upload_passes_count': consumed_upload_passes_count,
        'num_followers': num_followers,
        'num_followings': num_followings,
        'total_received_listenings': total_received_listenings,
        'total_received_playtime': total_received_playtime,
        'total_given_listenings': total_given_listenings,
        'total_given_playtime': total_given_playtime,
        'track_following_count': track_following_count,
        'track_follow_count': track_follow_count,
        'likening_count': likening_count,
        'like_count': like_count,
        'boosting_count': boosting_count,
        'boost_count': boost_count,
        'downloading_count': downloading_count,
        'download_count': download_count,
        'commenting_count': commenting_count,
        'comment_count': comment_count,
        'user_tracks': user_tracks,
        'total_metrics': totals,
        'listening_rewards': listening_rewards_totals,
        'listening_mccc': listening_mccc,
        'listening_fuel': listening_fuel,
        'listening_gas': listening_gas,
        'like_count_mccc': like_count_mccc,
        'like_count_fuel': like_count_fuel,
        'like_count_gas': like_count_gas,
        'boost_count_mccc': boost_count_mccc,
        'boost_count_fuel': boost_count_fuel,
        'boost_count_gas': boost_count_gas,
        'follow_count_mccc': follow_count_mccc,
        'follow_count_fuel': follow_count_fuel,
        'follow_count_gas': follow_count_gas,
        'download_count_mccc': download_count_mccc,
        'download_count_fuel': download_count_fuel,
        'download_count_gas': download_count_gas,
        'comment_count_mccc': comment_count_mccc,
        'comment_count_fuel': comment_count_fuel,
        'comment_count_gas': comment_count_gas,
        'listened_mccc': listened_mccc,
        'listened_fuel': listened_fuel,
        'listened_gas': listened_gas,
        'liked_count_mccc': liked_count_mccc,
        'liked_count_fuel': liked_count_fuel,
        'liked_count_gas': liked_count_gas,
        'boosted_count_mccc': boosted_count_mccc,
        'boosted_count_fuel': boosted_count_fuel,
        'boosted_count_gas': boosted_count_gas,
        'followed_count_mccc': followed_count_mccc,
        'followed_count_fuel': followed_count_fuel,
        'followed_count_gas': followed_count_gas,
        'downloaded_count_mccc': downloaded_count_mccc,
        'downloaded_count_fuel': downloaded_count_fuel,
        'downloaded_count_gas': downloaded_count_gas,
        'commented_count_mccc': commented_count_mccc,
        'commented_count_fuel': commented_count_fuel,
        'commented_count_gas': commented_count_gas,
        'total_mccc': total_mccc,
        'total_fuel': total_fuel,
        'total_gas': total_gas,
        'total_like_mccc': total_like_mccc,
        'total_like_fuel': total_like_fuel,
        'total_like_gas': total_like_gas,
        'total_boost_mccc': total_boost_mccc,
        'total_boost_fuel': total_boost_fuel,
        'total_boost_gas': total_boost_gas,
        'total_follow_mccc': total_follow_mccc,
        'total_follow_fuel': total_follow_fuel,
        'total_follow_gas': total_follow_gas,
        'total_download_mccc': total_download_mccc,
        'total_download_fuel': total_download_fuel,
        'total_download_gas': total_download_gas,
        'total_comment_mccc': total_comment_mccc,
        'total_comment_fuel': total_comment_fuel,
        'total_comment_gas': total_comment_gas,
        'total_total_mccc': total_total_mccc,
        'total_total_fuel': total_total_fuel,
        'total_total_gas': total_total_gas,
        'interaction_stats': interaction_stats,
        'total_received': total_received,
        'total_given': total_given,
        'total_overall': total_overall,
        'received_data_pia': received_data_pia,
        'given_data_pia': given_data_pia,
        'just_listened_points': just_listened_points,
        'listen_timeline': listen_timeline,
        'sia_stats': sia_stats,
        'sia_total_viewer': sia_total_viewer,
        'sia_total_host': sia_total_host,
        'sia_total_overall': sia_total_overall,
        'aia_chart_stats': aia_chart_stats,
        'aia_creator_campaigns': aia_creator_campaigns,
        'aia_viewer_campaigns': aia_viewer_campaigns,
        'aia_total_creator': aia_total_creator,
        'aia_total_viewer': aia_total_viewer,
        'aia_total_overall': aia_total_overall,
    }
    if apply_continuity_overlay:
        from musicchain.continuity.analytics_snapshot import apply_analytics_overlay
        apply_analytics_overlay(user, ctx)
    return ctx
