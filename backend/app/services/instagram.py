"""Instagram publishing with a Unified Login system-user token or a Facebook Page token."""
from __future__ import annotations

import json
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import httpx

from app.settings import get_settings

VERSION = "v27.0"
GRAPH = f"https://graph.facebook.com/{VERSION}"
UPLOAD = f"https://rupload.facebook.com/ig-api-upload/{VERSION}"
LoginMethod = Literal["unified", "page"]


class InstagramError(Exception):
    """Only safe, locally written messages may reach the UI or job logs."""


@dataclass(frozen=True)
class Connection:
    account_id: str
    username: str
    token: str = field(repr=False)
    method: LoginMethod = "page"  # Older saved connections only used Page tokens.


def credential_path() -> Path:
    return get_settings().database_path.with_suffix(".instagram.json")


def load_connection() -> Connection | None:
    try:
        data = json.loads(credential_path().read_text(encoding="utf-8"))
        return Connection(**data)
    except (OSError, ValueError, TypeError):
        return None


def save_connection(connection: Connection) -> None:
    path = credential_path()
    # NamedTemporaryFile creates a private file (0600 on Unix). Never include it in backups.
    with tempfile.NamedTemporaryFile(
        mode="w", dir=path.parent, suffix=".instagram.json", delete_on_close=False
    ) as output:
        json.dump(vars(connection), output)
        output.close()
        Path(output.name).replace(path)


def _id(value: object) -> str:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,40}", value):
        raise InstagramError("Meta did not return a valid Instagram ID.")
    return value


class Instagram:
    def __init__(self, client: httpx.Client, token: str):
        self.client = client
        self.token = token

    def request(self, method: str, path: str, **kwargs) -> dict:
        try:
            response = self.client.request(
                method, path, headers={"Authorization": f"Bearer {self.token}", **kwargs.pop("headers", {})},
                **kwargs,
            )
            data = response.json()
        except (httpx.HTTPError, ValueError):
            raise InstagramError("Could not reach Meta or read its response. Check your connection.") from None
        if not isinstance(data, dict):
            raise InstagramError("Meta returned an unexpected response.")
        if not response.is_success or "error" in data:
            error = data.get("error")
            code = error.get("code") if isinstance(error, dict) else None
            if code in (10, 100, 190, 200) or response.status_code in (401, 403):
                raise InstagramError("Meta rejected the request. Check the login method, token and permissions in Settings.")
            raise InstagramError("Meta rejected the request. Check your Instagram account and posting limits.")
        return data

    def identify(self, method: LoginMethod, username: str = "") -> Connection:
        if method == "unified":
            return self._assigned_account(username)
        data = self.request("GET", f"{GRAPH}/me", params={"fields": "instagram_business_account{id,username}"})
        account = data.get("instagram_business_account")
        if not isinstance(account, dict) or not account.get("username"):
            raise InstagramError("Use a Page token linked to a professional Instagram account.")
        return Connection(_id(account.get("id")), account["username"], self.token)

    def _assigned_account(self, username: str) -> Connection:
        handle = username.strip().removeprefix("@").lower()
        if not re.fullmatch(r"[a-z0-9._]{1,30}", handle):
            raise InstagramError("Enter the Instagram username, for example @yourname.")
        params = {"fields": "id,username", "limit": "100"}
        # A portfolio can grant access to more than one account. Never pick the first by default.
        for _ in range(10):
            data = self.request("GET", f"{GRAPH}/me/assigned_instagram_accounts", params=params)
            for account in data.get("data", []):
                if isinstance(account, dict) and str(account.get("username", "")).lower() == handle:
                    return Connection(_id(account.get("id")), account["username"], self.token, "unified")
            paging = data.get("paging") or {}
            cursor = (paging.get("cursors") or {}).get("after")
            if not paging.get("next") or not cursor or cursor == params.get("after"):
                break
            # Keep the token on the fixed Graph host, even for paginated results.
            params["after"] = cursor
        raise InstagramError("Username not found. Check the handle and grant this Instagram account access in Unified Login.")

    def upload(self, account_id: str, caption: str, video: Path) -> str:
        data = self.request("POST", f"{GRAPH}/{_id(account_id)}/media", data={
            "media_type": "REELS", "upload_type": "resumable", "caption": caption,
        })
        container = _id(data.get("id"))
        size = str(video.stat().st_size)
        # Construct the upload URL ourselves so a response cannot redirect the token.
        with video.open("rb") as stream:
            result = self.request(
                "POST", f"{UPLOAD}/{container}", content=stream, timeout=180,
                headers={"Authorization": f"OAuth {self.token}", "offset": "0",
                         "file_size": size, "Content-Type": "application/octet-stream"},
            )
        if result.get("success") is not True:
            raise InstagramError("Instagram could not process the video upload.")
        return container

    def status(self, container: str) -> str:
        return self.request("GET", f"{GRAPH}/{_id(container)}", params={"fields": "status_code"}).get("status_code", "")

    def publish(self, account_id: str, container: str) -> str:
        result = self.request("POST", f"{GRAPH}/{_id(account_id)}/media_publish",
                              data={"creation_id": _id(container)})
        return _id(result.get("id"))
