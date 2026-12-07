"""Load TFPS readings for the tracks rendered on a Library page."""

from musicchain.core.track_field_pressure_loader import batch_compute_tfps_for_tracks


def tfps_for_library_tracks(session, tracks):
    readings = batch_compute_tfps_for_tracks(session, [track["id"] for track in tracks])
    return {track_id: reading.as_dict() for track_id, reading in readings.items()}
