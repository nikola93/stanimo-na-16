from io import BytesIO
from threading import Lock

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

MAX_SIDE = 2560
# One photo at a time, because a large one takes hundreds of megabytes when it is unpacked.
processing = Lock()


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
