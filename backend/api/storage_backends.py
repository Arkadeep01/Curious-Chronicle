import mimetypes
import os
from io import BytesIO
from urllib.parse import quote

from django.core.files.base import File
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class SupabaseStorage(Storage):
    """Minimal Django Storage backend for Supabase Storage (public bucket).

    Uses the Supabase service-role/secret key server-side only.
    """

    def __init__(self, url=None, key=None, bucket=None, location=""):
        self.supabase_url = (url or os.environ.get("SUPABASE_URL") or "").rstrip("/")
        self.supabase_key = (
            key
            or os.environ.get("SUPABASE_SECRET_KEY")
            or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
            or ""
        )
        self.bucket = bucket or os.environ.get("SUPABASE_STORAGE_BUCKET") or ""
        self.location = (location or "").strip("/")
        self._client = None

    @property
    def client(self):
        if self._client is None:
            from supabase import create_client

            if not self.supabase_url or not self.supabase_key or not self.bucket:
                raise RuntimeError("Supabase storage is not configured.")
            self._client = create_client(self.supabase_url, self.supabase_key)
        return self._client

    def _normalize_name(self, name):
        name = str(name or "").replace("\\", "/").lstrip("/")
        if self.location and not name.startswith(self.location + "/") and name != self.location:
            # keep names as stored in DB (they already include image/..., default/...)
            # but allow optional location prefixing when desired
            pass
        return name

    def _path(self, name):
        return self._normalize_name(name)

    def _open(self, name, mode="rb"):
        path = self._path(name)
        res = self.client.storage.from_(self.bucket).download(path)
        data = res if isinstance(res, (bytes, bytearray)) else bytes(res)
        f = File(BytesIO(data), name=os.path.basename(path))
        f.size = len(data)
        return f

    def _save(self, name, content):
        path = self._normalize_name(name)
        # read content
        if hasattr(content, "seek"):
            try:
                content.seek(0)
            except Exception:
                pass
        data = content.read()
        if hasattr(data, "encode"):
            data = data.encode()
        content_type = getattr(content, "content_type", None) or mimetypes.guess_type(path)[0] or "application/octet-stream"
        # upsert disabled by default to avoid accidental overwrite; Django get_available_name handles collisions
        self.client.storage.from_(self.bucket).upload(
            path,
            data,
            file_options={"content-type": content_type, "upsert": "false"},
        )
        return path

    def delete(self, name):
        path = self._path(name)
        if not path:
            return
        try:
            self.client.storage.from_(self.bucket).remove([path])
        except Exception:
            # best effort; missing object should not break deletion flows
            return

    def exists(self, name):
        path = self._path(name)
        if not path:
            return False
        directory, filename = os.path.split(path)
        try:
            items = self.client.storage.from_(self.bucket).list(
                path=directory or "",
                options={"search": filename, "limit": 100},
            ) or []
        except Exception:
            return False
        for item in items:
            # supabase-py returns dicts
            item_name = item.get("name") if isinstance(item, dict) else getattr(item, "name", None)
            if item_name == filename:
                return True
        return False

    def size(self, name):
        path = self._path(name)
        directory, filename = os.path.split(path)
        try:
            items = self.client.storage.from_(self.bucket).list(
                path=directory or "",
                options={"search": filename, "limit": 100},
            ) or []
        except Exception:
            return 0
        for item in items:
            item_name = item.get("name") if isinstance(item, dict) else getattr(item, "name", None)
            if item_name == filename:
                meta = item.get("metadata") if isinstance(item, dict) else getattr(item, "metadata", None)
                if isinstance(meta, dict):
                    return int(meta.get("size") or meta.get("ContentLength") or 0)
                # some SDK versions expose size differently
                size = item.get("size") if isinstance(item, dict) else getattr(item, "size", None)
                if size:
                    try:
                        return int(size)
                    except Exception:
                        pass
        return 0

    def url(self, name):
        path = self._path(name)
        # public bucket URL; do not expose secrets
        base = self.supabase_url
        quoted = "/".join(quote(part, safe="") for part in path.split("/") if part)
        return f"{base}/storage/v1/object/public/{quote(self.bucket, safe='')}/{quoted}"

    def get_available_name(self, name, max_length=None):
        # If object already exists, let Django create a new unique name.
        return super().get_available_name(name, max_length=max_length)
