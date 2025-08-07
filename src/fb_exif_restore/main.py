import logging
from enum import Enum
from pathlib import Path

import typer
from typing_extensions import Annotated

from fb_exif_restore.config import C, configure_logging
from fb_exif_restore.ffmpeg import check_ffmpeg_installed
from fb_exif_restore.json import process_json_album_file

logger = logging.getLogger(__name__)


class ExportType(Enum):
    UNKNOWN = 0
    HTML = 1
    JSON = 2


app = typer.Typer()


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


@app.command()
def process_all_files(
    path: Annotated[Path, typer.Argument(help="Path to the Facebook export directory")],
    force_replace: Annotated[bool, typer.Option(help="Force replace existing EXIF data")] = False,
    include_videos: Annotated[
        bool,
        typer.Option(help="EXPERIMENTAL: Include videos in the processing."),
    ] = False,
    debug_mode: Annotated[bool, typer.Option(help="Enable debug mode for verbose logging")] = False,
):
    """
    Finds all albums and processes every image in each album

    Args:
        export_dir: directory where the Facebook export is located
    """
    configure_logging(logging.DEBUG if debug_mode else logging.INFO)
    C.force_replace = force_replace
    C.include_videos = include_videos
    C.path = path
    if include_videos:
        if not typer.confirm(
            "Including videos in processing. This may take a long time and increase disk usage."
            + "Do you want to proceed?"
        ):
            raise typer.Abort()
        if not check_ffmpeg_installed():
            logger.error(
                "FFmpeg is not installed. Please install it to process videos: https://ffmpeg.org/download.html"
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
