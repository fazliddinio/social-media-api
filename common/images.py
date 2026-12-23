import io
import uuid

from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from rest_framework import serializers

ALLOWED_FORMATS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000


class UploadedImageField(serializers.ImageField):
    """Accepts JPEG, PNG and WebP, and stores a clean copy instead of the uploaded bytes.

    Phone photos carry GPS coordinates in their metadata. Re-encoding drops that, along with
    anything else hidden in the file, and the random name keeps the original filename private.
    """

    def to_internal_value(self, data):
        upload = super().to_internal_value(data)
        if upload.size > MAX_BYTES:
            raise serializers.ValidationError("Images must be 5 MB or smaller.")
        if upload.image.format not in ALLOWED_FORMATS:
            raise serializers.ValidationError("Use a JPEG, PNG or WebP image.")
        width, height = upload.image.size
        if width * height > MAX_PIXELS:
            raise serializers.ValidationError("This image has too many pixels.")
        return clean_copy(upload)


def clean_copy(upload):
    upload.seek(0)
    with Image.open(upload) as source:
        image_format = source.format
        pixels = ImageOps.exif_transpose(source)  # apply the rotation before dropping the tag
        pixels.info.clear()
        output = io.BytesIO()
        pixels.save(output, format=image_format, quality=88)
    name = f"{uuid.uuid4().hex}.{ALLOWED_FORMATS[image_format]}"
    return ContentFile(output.getvalue(), name=name)
