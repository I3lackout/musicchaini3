"""Download one external track and publish a completed, playable audio file."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from uuid import uuid4


def download_external_audio(url, upload_folder, *, user=None, session=None, request_host=None):
    import yt_dlp

    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Enter a valid HTTP or HTTPS media link.")

    if user is not None:
        from musicchain.security.upload_ownership_guard import (
            OwnershipViolationError,
            check_external_url_preflight,
            record_ownership_waf_event,
            verify_extracted_media_ownership,
        )

        preflight = check_external_url_preflight(
            url,
            user,
            session=session,
            request_host=request_host,
        )
        if not preflight.allowed:
            record_ownership_waf_event(preflight, url=url)
            raise OwnershipViolationError(preflight.message, reason=preflight.reason, verdict=preflight)

    with TemporaryDirectory(prefix=".media-import-", dir=upload_folder) as staging:
        staged_audio = Path(staging) / "track.mp3"
        options = {
            "format": "bestaudio/best",
            "outtmpl": str(staged_audio.with_suffix(".%(ext)s")),
            "noplaylist": True,
            "playlistend": 1,
            "quiet": True,
            "socket_timeout": 20,
            "retries": 2,
            "cachedir": False,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }],
        }
        youtube_hosts = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be"}
        cookies = Path(os.getenv("YT_DLP_YOUTUBE_COOKIEFILE", "/root/.config/yt-dlp/youtube-cookies.txt"))
        try:
            if parsed.hostname in youtube_hosts and cookies.is_file() and os.access(cookies, os.R_OK):
                options["cookiefile"] = str(cookies)
        except OSError:
            pass

        with yt_dlp.YoutubeDL(options) as downloader:
            if user is not None:
                probe_info = downloader.extract_info(url, download=False)
                if not probe_info or "entries" in probe_info:
                    raise ValueError("Use a link to a single track instead of a playlist or profile.")
                meta_verdict = verify_extracted_media_ownership(
                    url,
                    probe_info,
                    user,
                    session=session,
                    request_host=request_host,
                )
                if not meta_verdict.allowed:
                    record_ownership_waf_event(meta_verdict, url=url)
                    raise OwnershipViolationError(
                        meta_verdict.message,
                        reason=meta_verdict.reason,
                        verdict=meta_verdict,
                    )
            info = downloader.extract_info(url, download=True)
        if not info or "entries" in info:
            raise ValueError("Use a link to a single track instead of a playlist or profile.")
        if not staged_audio.is_file() or not staged_audio.stat().st_size:
            raise ValueError("The provider did not return a playable audio file.")

        audio_path = Path(upload_folder) / f"{uuid4().hex}.mp3"
        os.replace(staged_audio, audio_path)
        return info, audio_path
