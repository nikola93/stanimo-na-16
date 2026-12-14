from datetime import date, datetime
from io import BytesIO
from threading import Lock

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.utils import timezone
from PIL import ExifTags, Image, ImageOps

MAX_PHOTO_MB = 10
# Formats and their most megapixels. A small file can hold a huge image, which takes a lot of memory to unpack.
# Phones take JPEGs of up to 64 megapixels within the size limit; the other formats need several times more memory.
PHOTO_MEGAPIXELS = {"JPEG": 65, "PNG": 25, "WEBP": 25}
MAX_SIDE = 2560
# One photo at a time, because a large one takes hundreds of megabytes when it is unpacked.
processing = Lock()


def validate_photo(photo):
    """Checks an uploaded photo. Django's and REST framework's image fields have already opened it as photo.image."""
    if photo.size > MAX_PHOTO_MB * 1024 * 1024:
        raise ValidationError(f"Fotografija može da ima najviše {MAX_PHOTO_MB} MB.")
    max_megapixels = PHOTO_MEGAPIXELS.get(photo.image.format)
    if not max_megapixels:
        raise ValidationError("Fotografija mora da bude u formatu JPEG, PNG ili WebP.")
    if photo.image.width * photo.image.height > max_megapixels * 1_000_000:
        raise ValidationError(f"Fotografija može da ima najviše {max_megapixels} megapiksela.")


def taken_on(upload):
    """The day on which the photo was taken, as the camera wrote it, or None. Only the day is kept, without the time.

    The inspection gets it with the photos, because a dated photo is a stronger proof. Call it before the metadata is
    removed. A camera can have a wrong clock, so the date is never older than 2000 or later than today."""
    upload.seek(0)
    try:
        with Image.open(upload) as image:
            exif = image.getexif()
            taken = exif.get_ifd(ExifTags.IFD.Exif).get(ExifTags.Base.DateTimeOriginal)
            value = taken or exif.get(ExifTags.Base.DateTime)
        day = datetime.strptime(str(value).strip()[:10], "%Y:%m:%d").date()
    except (OSError, ValueError):
        return None
    return day if date(2000, 1, 1) <= day <= timezone.localdate() else None


def anonymize_photo(upload):
    """Re-encode a photo so that GPS position, device data and other metadata are lost."""
    with processing:
        upload.seek(0)
        with Image.open(upload) as source:
            # Unpacks a large JPEG already scaled down; other formats do not support this.
            source.draft("RGB", (MAX_SIDE, MAX_SIDE))
            image = source if source.mode in ("RGB", "L") else source.convert("RGB")
            # Before the rotation and the copy, so that those work on a small image.
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            image = ImageOps.exif_transpose(image).convert("RGB")

        # Pillow carries comments and XMP over through Image.info, so copy only the pixels.
        clean = Image.new("RGB", image.size)
        clean.paste(image)

        buffer = BytesIO()
        clean.save(buffer, format="JPEG", quality=85, optimize=True)
    return ContentFile(buffer.getvalue(), name="photo.jpg")
