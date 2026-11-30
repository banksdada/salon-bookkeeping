"""Receipt uploads: a photo or PDF kept against an expense."""
import os
import uuid

from django.core.exceptions import ValidationError

ALLOWED_EXTENSIONS = ('.pdf', '.jpg', '.jpeg', '.png')
MAX_BYTES = 5 * 1024 * 1024


def receipt_upload_path(instance, filename):
    """Random file name inside a folder per salon, so names never clash or reveal the original."""
    ext = os.path.splitext(filename)[1].lower()
    return f'receipts/{instance.tenant_id or "unassigned"}/{uuid.uuid4().hex}{ext}'


def validate_receipt(upload):
    ext = os.path.splitext(upload.name or '')[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError('Upload a PDF, JPG or PNG file.')
    if upload.size > MAX_BYTES:
        raise ValidationError('The file is too big. Keep receipts under 5 MB.')
