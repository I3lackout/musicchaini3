"""POST /advertising/create — campaign creation (ported from app_monolith)."""

from __future__ import annotations

import logging
import os
import subprocess
from datetime import timedelta
from uuid import uuid4

from dateutil.parser import parse as parse_dt
from flask import current_app, flash, jsonify, redirect, request, url_for
from flask_login import current_user

from blockchain_models import AdvertisingCampaign
from crypto_bp import (
    determine_reward_mode_from_values,
    normalize_reward_mode,
    parse_float_field,
)
from datetime_utils import utc_now_naive
from extensions import db
from application.legacy_routing import legacy_url_for as _route_url_for
from routes.constants.constants import AD_ALLOWED_EXTENSIONS, AD_REWARD_MODES
from routes.helpers.advertising_helpers import (
    get_advertiser_for_user,
    resolve_or_create_advertiser,
    serialize_campaign,
)
from routes.helpers.helpers_complete import log_track_event, safe_commit
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger(__name__)

AD_UPLOAD_SUBDIR = os.path.join("ads")


def _url(endpoint: str, **values):
    return _route_url_for(endpoint, **values)


def _upload_folder():
    folder = current_app.config.get("AD_UPLOAD_FOLDER")
    if not folder:
        folder = os.path.join(current_app.static_folder or "static", "ads")
        current_app.config["AD_UPLOAD_FOLDER"] = folder
    os.makedirs(folder, exist_ok=True)
    return folder


def create_advertising_campaign_handler():
    """Create a new advertising campaign from multipart form, JSON, or XHR."""
    is_xhr = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    def respond_error(message, status=400):
        if request.is_json or is_xhr:
            return jsonify({"error": message}), status
        flash(message, "error")
        return redirect(_url("advertising_create"))

    try:
        return _create_advertising_campaign_impl(is_xhr, respond_error)
    except Exception as exc:
        db.session.rollback()
        logger.exception("Advertising campaign create failed: %s", exc)
        return respond_error(f"Failed to create campaign: {exc}", 500)


def _create_advertising_campaign_impl(is_xhr, respond_error):
    # TrustBlock Level 3+ — advertising is monetization
    try:
        from musicchain.core.eligibility_engine import assert_can_monetize

        assert_can_monetize(current_user)
    except PermissionError as exc:
        return respond_error(str(exc), 403)
    except Exception:
        pass

    advertiser, created = resolve_or_create_advertiser(current_user, auto_create=True)
    if not advertiser:
        if request.is_json or is_xhr:
            return jsonify({"error": "User not registered as advertiser"}), 403
        flash("You need to register as an advertiser first.", "warning")
        return redirect(_url("advertising_settings"))

    if created:
        try:
            if not safe_commit(db.session):
                db.session.rollback()
                advertiser = get_advertiser_for_user(current_user)
        except IntegrityError:
            db.session.rollback()
            advertiser = get_advertiser_for_user(current_user)
        if not advertiser:
            return respond_error("Could not create advertiser profile.", 500)

    data = request.get_json(silent=True) if request.is_json else (request.form.to_dict() if request.form else {})

    title = (data.get("title") or "").strip()
    if not title:
        return respond_error("Campaign title is required")

    try:
        reward_mccc = parse_float_field(data.get("reward_mccc", 0.000001), 0.000001)
        reward_fuel = parse_float_field(data.get("reward_fuel", 0.0), 0.0)
        reward_gas = parse_float_field(data.get("reward_gas", 0.0), 0.0)
        budget_mccc = parse_float_field(data.get("budget_mccc", 0.0), 0.0)
        budget_fuel = parse_float_field(data.get("budget_fuel", 0.0), 0.0)
        budget_gas = parse_float_field(data.get("budget_gas", 0.0), 0.0)
    except (TypeError, ValueError):
        return respond_error("Reward and budget fields must be numeric")

    try:
        max_views = int(data.get("max_views", 10000) or 0)
    except (TypeError, ValueError):
        return respond_error("Max views must be a whole number")

    if any(value < 0 for value in (reward_mccc, reward_fuel, reward_gas, budget_mccc, budget_fuel, budget_gas)):
        return respond_error("Rewards and budget must be non-negative")
    if max_views <= 0:
        max_views = 10000

    description = (data.get("description") or "").strip() or None
    creative_url = (data.get("creative_url") or "").strip()
    poster_image_url = (data.get("poster_image_url") or "").strip() or None
    audio_background_url = (data.get("audio_background_url") or "").strip() or None
    ad_genre = (data.get("ad_genre") or "").strip() or None
    ad_subgenre = (data.get("ad_subgenre") or "").strip() or None

    creative_file = request.files.get("creative") if request.files else None
    poster_file = request.files.get("poster_image") if request.files else None
    audio_background_file = request.files.get("audio_background") if request.files else None

    requested_mode = data.get("reward_mode")
    selected_mode = normalize_reward_mode(requested_mode) if requested_mode else determine_reward_mode_from_values(
        reward_mccc, reward_fuel, reward_gas
    )
    allowed_resources = set(AD_REWARD_MODES[selected_mode]["resources"])
    if "mccc" not in allowed_resources:
        reward_mccc = 0.0
    if "fuel" not in allowed_resources:
        reward_fuel = 0.0
    if "gas" not in allowed_resources:
        reward_gas = 0.0
    selected_mode = determine_reward_mode_from_values(
        reward_mccc, reward_fuel, reward_gas, fallback=selected_mode
    )

    ad_type = (data.get("ad_type") or "video").lower()
    if ad_type not in {"video", "audio", "banner"}:
        return respond_error("Invalid ad type")

    upload_folder = _upload_folder()

    if creative_file and creative_file.filename:
        _, ext = os.path.splitext(creative_file.filename)
        ext = ext.lower()
        allowed_exts = AD_ALLOWED_EXTENSIONS.get(ad_type, set())
        if ext not in allowed_exts:
            return respond_error("Unsupported file type for the selected ad type.")

        unique_name = f"{uuid4().hex}{ext}"
        save_path = os.path.join(upload_folder, unique_name)
        creative_file.save(save_path)

        if ad_type == "video" and ext in {".mp4", ".mov", ".avi", ".mkv", ".flv"}:
            try:
                probe_cmd = [
                    "ffprobe", "-v", "error", "-select_streams", "v:0",
                    "-show_entries", "stream=codec_name,profile",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    save_path,
                ]
                subprocess.run(probe_cmd, capture_output=True, text=True, timeout=30)

                normalized_name = f"{uuid4().hex}.mp4"
                normalized_path = os.path.join(upload_folder, normalized_name)
                ffmpeg_cmd = [
                    "ffmpeg", "-i", save_path,
                    "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                    "-profile:v", "baseline", "-level", "3.0",
                    "-c:a", "aac", "-b:a", "128k", "-ac", "2",
                    "-movflags", "+faststart",
                    "-y", normalized_path,
                ]
                result = subprocess.run(ffmpeg_cmd, capture_output=True, text=True, timeout=120)

                if result.returncode != 0:
                    current_app.logger.error("FFmpeg normalization failed: %s", result.stderr)
                    raise RuntimeError(f"FFmpeg failed with return code {result.returncode}")

                if not os.path.exists(normalized_path) or os.path.getsize(normalized_path) < 1000:
                    raise RuntimeError("Normalized file is empty or too small")

                os.remove(save_path)
                save_path = normalized_path
                unique_name = normalized_name
                ext = ".mp4"
                current_app.logger.info(
                    "Successfully normalized video file to browser-compatible format: %s",
                    normalized_name,
                )
            except FileNotFoundError:
                current_app.logger.error(
                    "FFmpeg not found - video normalization skipped. "
                    "Video may not be compatible with all browsers."
                )
            except Exception as exc:
                current_app.logger.warning("Video normalization failed, using original: %s", exc)

        creative_url = _url("static", filename=f"{AD_UPLOAD_SUBDIR}/{unique_name}")
    else:
        if creative_url.startswith("/"):
            creative_url = creative_url
        elif creative_url and not creative_url.startswith("http"):
            return respond_error("Creative URL must be a valid hosted path or full URL.")
        elif not creative_url:
            return respond_error("Provide either a Creative URL or upload a creative file.")

    image_exts = AD_ALLOWED_EXTENSIONS.get("banner", set())
    if poster_file and poster_file.filename:
        _, ext = os.path.splitext(poster_file.filename)
        ext = ext.lower()
        if ext not in image_exts:
            return respond_error("Unsupported file type for the poster image.")
        poster_name = f"{uuid4().hex}{ext}"
        poster_path = os.path.join(upload_folder, poster_name)
        poster_file.save(poster_path)
        poster_image_url = _url("static", filename=f"{AD_UPLOAD_SUBDIR}/{poster_name}")

    if audio_background_file and audio_background_file.filename:
        _, ext = os.path.splitext(audio_background_file.filename)
        ext = ext.lower()
        if ext not in image_exts:
            return respond_error("Unsupported file type for the audio background image.")
        background_name = f"{uuid4().hex}{ext}"
        background_path = os.path.join(upload_folder, background_name)
        audio_background_file.save(background_path)
        audio_background_url = _url("static", filename=f"{AD_UPLOAD_SUBDIR}/{background_name}")

    start_date = utc_now_naive()
    end_date_raw = data.get("end_date")
    if end_date_raw:
        try:
            end_date = parse_dt(end_date_raw)
        except Exception:
            return respond_error("Invalid end_date format")
    else:
        try:
            duration_days = int(data.get("duration_days", 30) or 30)
        except (TypeError, ValueError):
            return respond_error("Duration must be a whole number of days")
        end_date = start_date + timedelta(days=duration_days)

    campaign = AdvertisingCampaign(
        advertiser_id=advertiser.id,
        title=title,
        campaign_name=title,
        ad_type=ad_type,
        content_url=creative_url,
        description=description,
        reward_mccc=reward_mccc,
        reward_fuel=reward_fuel,
        reward_gas=reward_gas,
        budget_mccc=budget_mccc,
        budget_fuel=budget_fuel,
        budget_gas=budget_gas,
        poster_image_url=poster_image_url,
        audio_background_url=audio_background_url,
        ad_genre=ad_genre,
        ad_subgenre=ad_subgenre,
        max_views=max_views,
        entry_ticket=str(uuid4()),
        start_date=start_date,
        end_date=end_date,
        region_target=data.get("region_target"),
        genre_target=data.get("genre_target"),
        emoji=data.get("emoji", "📢"),
        reward_mode=selected_mode,
    )
    db.session.add(campaign)
    if not safe_commit(db.session):
        return respond_error("Could not save campaign. Please try again.", 500)

    log_track_event(
        "advertising.campaign.created",
        advertiser_id=advertiser.id,
        campaign_id=campaign.id,
        title=campaign.title,
        reward_mccc=reward_mccc,
    )
    try:
        from routes.helpers.creator_alerts import notify_creator_new_ad

        notify_creator_new_ad(current_user, campaign)
    except Exception as exc:
        logger.warning("Ad campaign follower alerts skipped: %s", exc)

    if request.is_json or is_xhr:
        return jsonify({
            "message": "Campaign created successfully",
            "campaign": serialize_campaign(campaign),
        }), 201

    flash("🚀 Campaign created successfully!", "success")
    return redirect(_url("advertising_manage"))
