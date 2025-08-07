import logging
from datetime import datetime

import piexif
from PIL import Image

from fb_exif_restore.config import C

logger = logging.getLogger(__name__)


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
