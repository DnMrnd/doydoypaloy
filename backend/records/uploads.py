import hashlib
import warnings
from pathlib import PurePosixPath

from django.conf import settings
from PIL import Image
from pypdf import PdfReader
from rest_framework.exceptions import ValidationError

MIME_TYPES = {".pdf": "application/pdf", ".jpg": "image/jpeg",
              ".jpeg": "image/jpeg", ".png": "image/png"}


def inspect_upload(file):
    if not settings.ATTACHMENT_UPLOADS_ENABLED:
        raise ValidationError({"files": "Attachment uploads are disabled on this deployment."})
    suffix = PurePosixPath(file.name).suffix.lower()
    mime = MIME_TYPES.get(suffix)
    supplied = file.content_type or "application/octet-stream"
    if not mime or supplied not in (mime, "application/octet-stream"):
        raise ValidationError({"files": "Upload a PDF, JPEG or PNG with a matching file type."})
    if not 0 < file.size <= settings.UPLOAD_MAX_BYTES:
        raise ValidationError({"files": "Each attachment must be between 1 byte and 5 MB."})
    try:
        if suffix == ".pdf":
            if file.read(5) != b"%PDF-":
                raise ValueError("Invalid PDF signature")
            file.seek(0)
            reader = PdfReader(file, strict=True)
            if reader.is_encrypted or not len(reader.pages):
                raise ValueError("Unreadable PDF")
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(file) as image:
                    expected = "PNG" if suffix == ".png" else "JPEG"
                    if image.format != expected:
                        raise ValueError("Invalid image type")
                    image.verify()
    except Exception as exc:
        raise ValidationError({"files": "An attachment is invalid or unreadable."}) from exc
    finally:
        file.seek(0)
    digest = hashlib.sha256()
    for chunk in file.chunks():
        digest.update(chunk)
    file.seek(0)
    return mime, digest.hexdigest()
