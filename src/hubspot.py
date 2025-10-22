import asyncio
import time
from typing import Dict, Any, Optional
import httpx


class ESClientError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class HubSpotClient:
    def __init__(self, base_url: str, token: str, timeout: int = 10):
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.timeout = timeout
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(timeout))

        # simple in-memory rate limiting
        self._lock = asyncio.Lock()
        self._last_window = int(time.time())
        self._window_count = 0
        self._max_per_sec = 10

    async def _acquire_slot(self):
        async with self._lock:
            now = int(time.time())
            if now != self._last_window:
                self._last_window = now
                self._window_count = 0
            if self._window_count >= self._max_per_sec:
                # sleep till next second
                await asyncio.sleep(0.1)
                return await self._acquire_slot()
            self._window_count += 1

    async def _request_with_retries(self, method: str, url: str, **kwargs) -> httpx.Response:
        await self._acquire_slot()
        attempts = 0
        backoff = 0.5
        while True:
            try:
                headers = kwargs.pop("headers", {})
                headers.update({
                    "Authorization": f"Bearer {self.token}",
                    "Content-Type": "application/json",
                })
                resp = await self._client.request(method, url, headers=headers, **kwargs)
                if 200 <= resp.status_code < 300:
                    return resp
                if 400 <= resp.status_code < 500:
                    # client error — alert (include status)
                    raise ESClientError(f"Client error: {resp.status_code} {resp.text}", status_code=resp.status_code)
                # 5xx -> retry
                attempts += 1
                if attempts > 3:
                    raise ESClientError(f"ES request failed after retries: {url}")
                await asyncio.sleep(backoff)
                backoff *= 2
                continue
            except httpx.RequestError as e:
                # network: retry once
                if attempts == 0:
                    attempts += 1
                    await asyncio.sleep(0.5)
                    continue
                raise ESClientError("Network error while connecting to ES")

    async def create_contact(self, properties: Dict[str, Any]) -> httpx.Response:
        payload = {"properties": properties}
        return await self._request_with_retries("POST", self.base_url, json=payload)

    async def update_contact_by_email(self, email: str, properties: Dict[str, Any]) -> httpx.Response:
        if not email:
            raise ESClientError("email is required to update contact")
        # HubSpot: use ?idProperty=email to locate by email
        url = f"{self.base_url}/{email}?idProperty=email"
        payload = {"properties": properties}
        return await self._request_with_retries("PATCH", url, json=payload)
