import json
import logging
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any

import piexif
import typer
from PIL import Image
from typing_extensions import Annotated

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


meta_image_formats = {
    ".bmp",
    ".dib",
    ".heic",
    ".heif",
    ".iff",
    ".jfif",
    ".jp2",
    ".jpe",
    ".jpeg",
    ".jpg",
    ".png",
    ".psd",
    ".tif",
    ".tiff",
    ".wbmp",
    ".webp",
    ".xbm",
}

meta_video_formats = {
    ".3g2",
    ".3gp",
    ".3gpp",
    ".asf",
    ".avi",
    ".dat",
    ".divx",
    ".dv",
    ".flv",
    ".f4v",
    ".gif",
    ".m2ts",
    ".m4v",
    ".mkv",
    ".mod",
    ".mov",
    ".mp4",
    ".mpe",
    ".mpeg",
    ".mpeg4",
    ".mpg",
    ".mts",
    ".nsv",
    ".ogm",
    ".ogv",
    ".qt",
    ".tod",
    ".ts",
    ".vob",
    ".wmv",
}


class ExportType(Enum):
    UNKNOWN = 0
    HTML = 1
    JSON = 2


@dataclass
class Config:
    force_replace: bool = False
    include_videos: bool = False


C = Config()
app = typer.Typer()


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
    date = datetime.fromtimestamp(int(data["creation_timestamp"]), timezone.utc)
    description = data.get("description") or data.get("title")

    if uri_suffix in meta_image_formats:
        populate_exif_on_image(uri, date, description)
        logger.debug(f"Updated EXIF data for {uri} with date {date} and description '{description}'.")

    elif uri_suffix in meta_video_formats and C.include_videos:
        populate_creation_date_on_video(uri, date)
        logger.debug(f"Updated creation_time metadata for {uri} with date {date}.")

    else:
        logger.warning(f"Skipping unrecognized filetype {uri}")


def populate_exif_on_image(filename: str, date: datetime, description: str = None):
    """Populate EXIF data in a given image.

    Args:

        filename: image file to copy

        date: datetime to insert into EXIF DateTime and DateTimeOriginal

        description: text to insert into EXIF ImageDescription
    """
    try:
        im = Image.open(filename)
    except IOError:
        logger.warning(f"Could not open {filename} - skipping.")
        return

    exif_dict = piexif.load(filename)
    date_str = date.strftime("%Y:%m:%d %H:%M:%S")

    update_exif_value(exif_dict, "Exif", piexif.ExifIFD.DateTimeOriginal, date_str)
    update_exif_value(exif_dict, "0th", piexif.ImageIFD.DateTime, date_str)
    if description is not None:
        update_exif_value(exif_dict, "0th", piexif.ImageIFD.ImageDescription, description)

    exif_bytes = piexif.dump(exif_dict)
    im.save(filename, exif=exif_bytes)


def update_exif_value(exif_dict: dict, ifd_name: str, tag_type: int, new_value: str) -> bool:
    """Adds a given value to an exif dictionary.

    Returns:
        True if the value was inserted.  False if the value already existed and was not replaced.
    """

    if not C.force_replace and tag_type in exif_dict[ifd_name]:
        return False
    exif_dict[ifd_name][tag_type] = new_value
    return True


def populate_creation_date_on_video(filename: str, date: datetime):
    backup_file = None
    try:
        backup_file = Path(filename).rename(filename + ".bak")  # backup original file
        subprocess.run(
            [
                "ffmpeg",
                "-i",
                str(backup_file),
                "-metadata",
                f"creation_time={date.isoformat()}",
                "-codec",
                "copy",
                filename,
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
            creationflags=subprocess.CREATE_NO_WINDOW if subprocess.sys.platform == "win32" else 0,
        )
    except subprocess.CalledProcessError as e:
        logger.error(f"Error processing video {filename}: {e.stderr.decode('utf-8')}")
        raise typer.Abort() from e
    finally:
        output_file = Path(filename)
        if not output_file.exists():
            logger.error(f"Failed to process video {filename}. Restoring backup.")
            backup_file.rename(filename)
        elif backup_file and backup_file.exists() and output_file.exists():
            backup_file.unlink()


def detect_export_type(path: Path) -> ExportType:
    """Detects if an export is HTML or JSON"""
    if path.is_file():
        match path.suffix:
            case ".html":
                export_type = ExportType.HTML
            case ".json":
                export_type = ExportType.JSON
            case _:
                export_type = ExportType.UNKNOWN

    elif path.is_dir():
        if any(path.glob("**/*.html")):
            export_type = ExportType.HTML
        elif any(path.glob("**/*.json")):
            export_type = ExportType.JSON
        else:
            export_type = ExportType.UNKNOWN
    else:
        export_type = ExportType.UNKNOWN

    match export_type:
        case ExportType.JSON:
            return export_type
        case ExportType.HTML:
            raise Exception("HTML exports are no longer supported! Please use JSON export instead.")
        case ExportType.UNKNOWN:
            raise Exception(f"Unrecognized export type for {path}")


def set_debug_mode(value: bool) -> None:
    if value:
        logger.setLevel(logging.DEBUG)
        logger.debug("Debug mode enabled.")


DebugMode: bool = typer.Option(False, callback=set_debug_mode, help="Enable debug mode for verbose logging")


def check_ffmpeg_installed():
    """
    Checks if FFmpeg is installed and accessible by trying to run 'ffmpeg -version'.
    Returns True if FFmpeg is found, False otherwise.
    """
    try:
        # creationflags=subprocess.CREATE_NO_WINDOW prevents a console window from appearing on Windows
        subprocess.run(
            ["ffmpeg", "-version"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW if subprocess.sys.platform == "win32" else 0,
        )
        # If the command runs successfully, FFmpeg is likely installed
        return True
    except FileNotFoundError:
        return False


@app.command()
def process_all_files(
    path: Annotated[Path, typer.Argument(help="Path to the Facebook export directory")],
    force_replace: Annotated[bool, typer.Option(help="Force replace existing EXIF data")] = False,
    include_videos: Annotated[
        bool,
        typer.Option(help="EXPERIMENTAL: Include videos in the processing."),
    ] = False,
    debug_mode: bool = DebugMode,
):
    """
    Finds all albums and processes every image in each album

    Args:
        export_dir: directory where the Facebook export is located
    """
    global C
    C.force_replace = force_replace
    C.include_videos = include_videos
    if include_videos:
        if not typer.confirm(
            "Including videos in processing. This may take a long time and increase disk usage."
            + "Do you want to proceed?"
        ):
            raise typer.Abort()
        if not check_ffmpeg_installed():
            logger.error(
                "FFmpeg is not installed. Please install it to process videos.https://ffmpeg.org/download.html"
            )
            raise typer.Abort()

    if not path.exists():
        raise FileNotFoundError(f"{path} not found!")

    _ = detect_export_type(path)

    for file in path.glob("**/*.json"):
        logger.info(f"Processing {file}...")
        process_json_album_file(file)


if __name__ == "__main__":
    app()
