"""Where uploaded files live.

UPLOAD_STORAGE=disk  (default) files go to UPLOAD_DIR on the server's disk.
UPLOAD_STORAGE=mongo files go into the `files` collection. Use this on serverless hosts
                     (Vercel), where each request may run on a different machine and the
                     disk is temporary. Keep MAX_UPLOAD_MB under the host's request limit.
"""

from bson import Binary
from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse, Response

from .config import get_settings
from .db import db


async def save_upload(file: UploadFile, stored_name: str) -> int:
    """Store the upload under stored_name and return its size; 413 if too large."""
    s = get_settings()
    limit = s.max_upload_mb * 1024 * 1024
    size = 0
    if s.upload_storage == "mongo":
        chunks = []
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                raise HTTPException(413, f"File is larger than {s.max_upload_mb} MB")
            chunks.append(chunk)
        await save_bytes(stored_name, b"".join(chunks))
        return size

    s.upload_dir.mkdir(parents=True, exist_ok=True)
    dest = s.upload_dir / stored_name
    with dest.open("wb") as fh:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                fh.close()
                dest.unlink(missing_ok=True)
                raise HTTPException(413, f"File is larger than {s.max_upload_mb} MB")
            fh.write(chunk)
    return size


async def save_bytes(stored_name: str, data: bytes) -> None:
    s = get_settings()
    if s.upload_storage == "mongo":
        await db().files.replace_one({"_id": stored_name}, {"_id": stored_name, "data": Binary(data)}, upsert=True)
        return
    s.upload_dir.mkdir(parents=True, exist_ok=True)
    (s.upload_dir / stored_name).write_bytes(data)


async def delete_file(stored_name: str) -> None:
    s = get_settings()
    if s.upload_storage == "mongo":
        await db().files.delete_one({"_id": stored_name})
    else:
        (s.upload_dir / stored_name).unlink(missing_ok=True)


async def file_response(stored_name: str, filename: str) -> Response:
    s = get_settings()
    missing = HTTPException(404, "File is missing on the server")
    if s.upload_storage == "mongo":
        doc = await db().files.find_one({"_id": stored_name})
        if not doc:
            raise missing
        return Response(
            bytes(doc["data"]),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    path = s.upload_dir / stored_name
    if not path.exists():
        raise missing
    return FileResponse(path, filename=filename)
