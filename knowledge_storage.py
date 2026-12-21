"""Shared private file storage for review knowledge on Supabase Storage."""

from __future__ import annotations

from mimetypes import guess_type
from pathlib import PurePosixPath

import streamlit as st
from supabase import create_client

ALLOWED_SUFFIXES = {".docx", ".pdf", ".txt", ".md"}


class KnowledgeStorageNotConfigured(RuntimeError):
    """Raised when the shared knowledge storage secrets are missing."""


@st.cache_resource(show_spinner=False)
def _client_and_bucket():
    try:
        config = st.secrets["knowledge_storage"]
        url = str(config["url"]).strip()
        key = str(config["secret_key"]).strip()
        bucket = str(config.get("bucket", "review-knowledge")).strip()
    except (FileNotFoundError, KeyError, TypeError) as error:
        raise KnowledgeStorageNotConfigured(
            "尚未配置共享资料库。请在两个 Streamlit 应用的 Secrets 中填写知识库连接信息。"
        ) from error

    if not url or not key or not bucket:
        raise KnowledgeStorageNotConfigured(
            "共享资料库连接信息不完整，请检查 Secrets 中的 url、secret_key 和 bucket。"
        )
    return create_client(url, key), bucket


def list_knowledge_files() -> list[str]:
    client, bucket = _client_and_bucket()
    entries = client.storage.from_(bucket).list(
        "",
        {"limit": 1000, "offset": 0, "sortBy": {"column": "name", "order": "asc"}},
    )
    names = [entry["name"] for entry in entries if entry.get("name")]
    return sorted(
        name for name in names
        if PurePosixPath(name).suffix.lower() in ALLOWED_SUFFIXES
    )


def download_knowledge_file(name: str) -> bytes:
    client, bucket = _client_and_bucket()
    return client.storage.from_(bucket).download(name)


def upload_knowledge_file(name: str, content: bytes) -> None:
    safe_name = PurePosixPath(name.replace("\\", "/")).name
    if PurePosixPath(safe_name).suffix.lower() not in ALLOWED_SUFFIXES:
        raise ValueError("资料只支持 DOCX、PDF、TXT 或 Markdown 文件。")
    client, bucket = _client_and_bucket()
    content_type = guess_type(safe_name)[0] or "application/octet-stream"
    client.storage.from_(bucket).upload(
        safe_name,
        content,
        file_options={"content-type": content_type, "upsert": "true"},
    )


def delete_knowledge_file(name: str) -> None:
    safe_name = PurePosixPath(name.replace("\\", "/")).name
    client, bucket = _client_and_bucket()
    client.storage.from_(bucket).remove([safe_name])


def describe_storage_error(error: Exception) -> str:
    """Return a short diagnostic while redacting the configured secret key."""
    message = str(error).replace("\r", " ").replace("\n", " ")[:500]
    try:
        secret = str(st.secrets["knowledge_storage"]["secret_key"]).strip()
    except (FileNotFoundError, KeyError, TypeError):
        secret = ""
    if secret:
        message = message.replace(secret, "[已隐藏]")
    return f"{type(error).__name__}: {message or '服务未返回详细说明'}"
