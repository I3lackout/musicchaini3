import json
import os
import shutil
import struct
import subprocess
from pathlib import Path


def _low_priority_preexec() -> None:
    """Lower subprocess CPU priority so encoding does not starve HTTP workers."""
    try:
        os.nice(10)
    except OSError:
        pass


def _subprocess_priority_kwargs() -> dict:
    return {"preexec_fn": _low_priority_preexec} if os.name == "posix" else {}


def _mp4_has_faststart(source: Path) -> bool:
    """Return True when top-level MP4 boxes place 'moov' before 'mdat'."""
    try:
        file_size = source.stat().st_size
        with source.open("rb") as fh:
            offset = 0
            saw_moov = False
            while offset + 8 <= file_size:
                fh.seek(offset)
                header = fh.read(8)
                if len(header) < 8:
                    break
                box_size, box_type = struct.unpack(">I4s", header)
                header_len = 8
                if box_size == 1:
                    ext = fh.read(8)
                    if len(ext) < 8:
                        break
                    box_size = struct.unpack(">Q", ext)[0]
                    header_len = 16
                elif box_size == 0:
                    box_size = file_size - offset
                if box_size < header_len:
                    return False
                if box_type == b"moov":
                    saw_moov = True
                elif box_type == b"mdat":
                    return saw_moov
                offset += box_size
            return saw_moov
    except OSError:
        return False


def _can_copy_track_video(source: Path) -> bool:
    if source.suffix.lower() != ".mp4":
        return False
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(source)],
            check=True, capture_output=True, timeout=10,
        )
        streams = json.loads(probe.stdout).get("streams", [])
    except (OSError, subprocess.SubprocessError, ValueError):
        return False
    video = next((stream for stream in streams if stream.get("codec_type") == "video"), {})
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    return (
        video.get("codec_name") == "h264"
        and video.get("pix_fmt") == "yuv420p"
        and not video.get("disposition", {}).get("attached_pic")
        and (audio is None or audio.get("codec_name") == "aac")
    )


def can_fast_copy_track_video(src_path) -> bool:
    """Return True if the video stream/audio can be copied without re-encoding."""
    return _can_copy_track_video(Path(src_path))


def encode_track_video(src_path, dst_path):
    """Encode a browser-compatible MP4 while preserving the source aspect ratio."""
    source = Path(src_path)
    dst = Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(source),
        "-map", "0:v:0", "-map", "0:a:0?",
    ]
    output = ["-movflags", "+faststart", str(dst)]
    priority_kwargs = _subprocess_priority_kwargs()
    if _can_copy_track_video(source):
        if _mp4_has_faststart(source):
            shutil.copy2(source, dst)
            return
        subprocess.run(
            [*command, "-c", "copy", *output],
            check=True, capture_output=True, timeout=60,
            **priority_kwargs,
        )
        return

    subprocess.run(
        [
            *command,
            "-threads", "0",
            "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p",
            "-c:v", "libx264", "-preset", "superfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", *output,
        ],
        check=True, capture_output=True, timeout=300,
        **priority_kwargs,
    )

def convert_video_pad_1100x413(src_path: str, dst_path: str) -> None:
    """
    Convert video to 1100x413 with padding to preserve aspect ratio.
    Uses FFmpeg to scale down and add black bars for consistent sizing.
    """
    src = Path(src_path)
    dst = Path(dst_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    vf = (
        "scale=1100:413:force_original_aspect_ratio=decrease,"
        "pad=1100:413:(ow-iw)/2:(oh-ih)/2,"
        "format=yuv420p"
    )

    cmd = [
        "ffmpeg", "-y",
        "-i", str(src),
        "-vf", vf,
        "-c:v", "libx264",
        "-preset", "veryfast",
        "-crf", "20",
        "-c:a", "aac",
        "-b:a", "160k",
        "-movflags", "+faststart",
        str(dst),
    ]

    # Run FFmpeg and capture output for error handling
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=300)
        if p.returncode != 0:
            raise RuntimeError(f"FFmpeg conversion failed:\n{p.stderr}")
        return True
    except subprocess.TimeoutExpired:
        raise RuntimeError("FFmpeg conversion timed out after 5 minutes")
    except FileNotFoundError:
        raise RuntimeError("FFmpeg not found. Please install FFmpeg on the server.")
