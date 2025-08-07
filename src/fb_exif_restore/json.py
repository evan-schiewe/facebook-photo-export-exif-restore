import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fb_exif_restore import meta_supported_formats
from fb_exif_restore.config import C
from fb_exif_restore.exif import populate_exif_on_image
from fb_exif_restore.ffmpeg import populate_creation_date_on_video

logger = logging.getLogger(__name__)


def process_json_album_file(path: Path):
    """Process a single exported album .json file"""
    text = path.read_text(encoding="utf8")
    parsed_json = json.loads(text)

    # instead of encoding the specific json schema, just search for the "uri" key
    # and process all occurrences
    recursively_process_json(parsed_json, "uri")


def recursively_process_json(data: Any, target_key: str):
    """Recursively find occurrences of a key in a nested data structure and apply process_json_object"""
    if isinstance(data, dict):
        for key, value in data.items():
            if key == target_key:
                process_json_object(data)
            recursively_process_json(value, target_key)

    elif isinstance(data, list):
        for item in data:
            recursively_process_json(item, target_key)


def process_json_object(data: dict[str, Any]):
    uri = data["uri"]
    uri_suffix = Path(uri).suffix.lower()
    if "creation_timestamp" not in data and "emptyalbum" in uri:
        # default cover photo for an album - nothing to do here
        return

    # make uri absolute
    uri = str(C.path.parent / uri)
    date = datetime.fromtimestamp(int(data["creation_timestamp"]), timezone.utc)
    description = data.get("description") or data.get("title")

    if uri_suffix in meta_supported_formats.images:
        populate_exif_on_image(uri, date, description)
        logger.debug(f"Updated EXIF data for {uri} with date {date} and description '{description}'.")

    elif uri_suffix in meta_supported_formats.videos:
        if C.include_videos:
            populate_creation_date_on_video(uri, date)
            logger.debug(f"Updated creation_time metadata for {uri} with date {date}.")

    else:
        logger.warning(f"Skipping unrecognized filetype {uri}")
