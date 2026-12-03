"""Documentos privados; los archivos anteriores en media siguen siendo legibles."""
import os
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class DocumentoStorage(FileSystemStorage):
    def __init__(self):
        super().__init__(file_permissions_mode=0o600, directory_permissions_mode=0o700)

    @property
    def base_location(self):
        return settings.PRIVATE_DOCUMENTS_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def _open(self, name, mode='rb'):
        try:
            return super()._open(name, mode)
        except FileNotFoundError:
            return FileSystemStorage(location=settings.MEDIA_ROOT).open(name, mode)

    def url(self, name):
        raise ValueError('Los documentos solo se descargan desde la ficha autorizada.')


def ruta_documento(instance, filename):
    return f'documentos_estudiantes/{instance.estudiante_id}/{uuid4().hex}{Path(filename).suffix.lower()}'
