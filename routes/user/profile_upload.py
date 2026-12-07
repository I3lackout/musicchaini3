"""Profile and background picture uploads (legacy root paths)."""

from __future__ import annotations

import os
import time

from flask import current_app, jsonify, redirect, request
from flask_login import current_user
from werkzeug.utils import secure_filename

from application.legacy_routing import legacy_url_for
from blockchain_models import User, db
from routes.helpers.helpers_complete import safe_commit

PROFILE_UPLOAD_SUCCESS = (
    "🎉 Profile picture updated — your avatar is live across MusicChain."
)
BACKGROUND_UPLOAD_SUCCESS = (
    "🎉 Background picture updated — your profile banner has been refreshed."
)


def _upload_folder() -> str:
    folder = current_app.config.get("UPLOAD_FOLDER")
    if folder:
        return folder
    return os.path.join(current_app.root_path, "static", "uploads")


def _wants_json_response() -> bool:
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    accept = (request.headers.get("Accept") or "").lower()
    if "application/json" in accept and "text/html" not in accept:
        return True
    path = (request.path or "").rstrip("/")
    return path.endswith("/upload-profile-picture") or path.endswith(
        "/upload-background-picture"
    )


def _page_redirect(*, uploaded: str) -> str:
    if uploaded == "background":
        base = legacy_url_for("upload_background_picture_page")
    else:
        base = legacy_url_for("upload_profile_picture_page")
    sep = "&" if "?" in base else "?"
    return f"{base}{sep}uploaded={uploaded}"


def _success_payload(*, user_attr: str, unique_filename: str) -> dict:
    if user_attr == "background_picture_path":
        return {
            "success": True,
            "messages": [BACKGROUND_UPLOAD_SUCCESS],
            "message": BACKGROUND_UPLOAD_SUCCESS,
            "background_picture_path": unique_filename,
            "redirect_url": _page_redirect(uploaded="background"),
        }
    return {
        "success": True,
        "messages": [PROFILE_UPLOAD_SUCCESS],
        "message": PROFILE_UPLOAD_SUCCESS,
        "profile_picture_path": unique_filename,
        "redirect_url": _page_redirect(uploaded="profile"),
    }


def _save_user_image(*, file_field: str, user_attr: str):
    if "profile_picture" in file_field:
        page_endpoint = "upload_profile_picture_page"
        uploaded_kind = "profile"
    else:
        page_endpoint = "upload_background_picture_page"
        uploaded_kind = "background"

    if file_field not in request.files:
        message = "No file part"
        if _wants_json_response():
            return jsonify({"success": False, "message": message, "messages": [message]}), 400
        return redirect(legacy_url_for(page_endpoint))

    file = request.files[file_field]
    if not file or not file.filename:
        message = "No selected file"
        if _wants_json_response():
            return jsonify({"success": False, "message": message, "messages": [message]}), 400
        return redirect(legacy_url_for(page_endpoint))

    filename = secure_filename(file.filename)
    unique_filename = f"{current_user.username}_{int(time.time())}_{filename}"
    upload_dir = _upload_folder()
    os.makedirs(upload_dir, exist_ok=True)
    filepath = os.path.join(upload_dir, unique_filename)

    try:
        file.save(filepath)
        user = db.session.get(User, int(current_user.id))
        if not user:
            raise RuntimeError("User not found")
        setattr(user, user_attr, unique_filename)
        if not safe_commit(db.session):
            raise RuntimeError("Database commit failed")
        db.session.refresh(user)
        if user_attr == "profile_picture_path":
            try:
                from musicchain.core.trust_block_emitters import emit_profile_avatar

                emit_profile_avatar(int(user.id))
            except Exception:
                pass
            # Bonus when avatar + bio present
            bio = (getattr(user, "bio", None) or getattr(user, "biography", None) or "").strip()
            if bio:
                try:
                    from musicchain.core.trust_block_emitters import emit_profile_complete

                    emit_profile_complete(int(user.id))
                except Exception:
                    pass
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Profile image upload failed for user %s", current_user.id)
        message = "Profile picture update failed — please try again."
        if user_attr == "background_picture_path":
            message = "Background picture update failed — please try again."
        if _wants_json_response():
            return jsonify({"success": False, "message": message, "messages": [message]}), 500
        return redirect(legacy_url_for(page_endpoint))

    payload = _success_payload(user_attr=user_attr, unique_filename=unique_filename)

    if _wants_json_response():
        return jsonify(payload), 200

    return redirect(payload["redirect_url"])


def upload_profile_picture():
    return _save_user_image(
        file_field="profile_picture",
        user_attr="profile_picture_path",
    )


def upload_background_picture():
    return _save_user_image(
        file_field="background_picture",
        user_attr="background_picture_path",
    )
