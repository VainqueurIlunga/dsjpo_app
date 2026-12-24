import uuid

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils import timezone
from django.utils.functional import LazyObject


class PrivateFileSystemStorage(FileSystemStorage):
    """Stockage sans adresse publique : le fichier n'est lisible qu'à travers une vue qui vérifie les droits."""

    def url(self, name):
        raise ValueError("Fichier privé : aucune adresse publique.")


def _private_s3_storage(bucket):
    from storages.backends.s3 import S3Storage

    class PrivateS3Storage(S3Storage):
        default_acl = "private"
        querystring_auth = True
        file_overwrite = False

        def url(self, name, *args, **kwargs):
            raise ValueError("Fichier privé : aucune adresse publique.")

    return PrivateS3Storage(bucket_name=bucket, custom_domain=None)


class _PrivateStorage(LazyObject):
    def _setup(self):
        bucket = getattr(settings, "PRIVATE_STORAGE_BUCKET_NAME", "")
        self._wrapped = _private_s3_storage(bucket) if bucket else PrivateFileSystemStorage(location=settings.PRIVATE_MEDIA_ROOT)


private_storage = _PrivateStorage()


def proof_upload_path(instance, filename):
    extension = (filename.rsplit(".", 1)[-1] if "." in filename else "jpg").lower()[:5]
    return f"payment_proofs/{timezone.now():%Y/%m}/{uuid.uuid4().hex}.{extension}"
