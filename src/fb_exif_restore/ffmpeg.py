import logging
import subprocess
from datetime import datetime
from pathlib import Path

import typer

logger = logging.getLogger(__name__)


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
