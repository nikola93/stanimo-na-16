from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

MAX_SIDE = 2560


def anonymize_photo(upload):
    """Re-encode a photo so that GPS position, device data and other metadata are lost."""
    upload.seek(0)
    with Image.open(upload) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE))

    # Pillow carries comments and XMP over through Image.info, so copy only the pixels.
    clean = Image.new("RGB", image.size)
    clean.paste(image)

    buffer = BytesIO()
    clean.save(buffer, format="JPEG", quality=85, optimize=True)
    return ContentFile(buffer.getvalue(), name="photo.jpg")
