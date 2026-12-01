"""统一 HTTP 封装：超时 20s、重试 4 次、指数退避、429/5xx 读 Retry-After。"""
from __future__ import annotations

import time
import logging
from typing import Any, Optional

import httpx

log = logging.getLogger("zjoss.http")

DEFAULT_UA = "zj-oss-monitor/0.1 (academic research; contact: set in config/scoring.yaml)"

RETRY_STATUS = {429, 500, 502, 503, 504}


class HttpClient:
    def __init__(
        self,
        base_url: str = "",
        timeout: float = 20.0,
        max_retries: int = 4,
        qps: float = 1.0,
        headers: Optional[dict] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.max_retries = max_retries
        self.min_interval = 1.0 / max(qps, 0.01)
        self._last = 0.0
        self.client = httpx.Client(
            timeout=timeout,
            headers={"User-Agent": DEFAULT_UA, **(headers or {})},
            follow_redirects=True,
        )
        self.last_status: Optional[int] = None

    def _pace(self):
        wait = self._last + self.min_interval - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()

    def request(self, method: str, path: str, **kw) -> httpx.Response:
        url = path if path.startswith("http") else self.base_url + path
        attempts = 0
        last_err = ""
        while attempts <= self.max_retries:
            attempts += 1
            self._pace()
            try:
                r = self.client.request(method, url, **kw)
                self.last_status = r.status_code
                if r.status_code < 400:
                    return r
                if r.status_code in RETRY_STATUS:
                    retry_after = r.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else min(2 ** attempts, 30)
                    last_err = f"HTTP {r.status_code}"
                    log.warning("HTTP %s %s, retry in %.1fs (attempt %d)", r.status_code, url, delay, attempts)
                    time.sleep(delay)
                    continue
                # 4xx 不重试，直接返回
                return r
            except (httpx.TransportError, httpx.TimeoutException) as e:
                last_err = f"{type(e).__name__}: {e}"
                delay = min(2 ** attempts, 30)
                log.warning("transport error %s, retry in %.1fs (attempt %d)", last_err, delay, attempts)
                # 连接池可能已损坏（WinError 10054 等），重建客户端
                try:
                    self.client.close()
                except Exception:
                    pass
                self.client = httpx.Client(
                    timeout=self.client.timeout,
                    headers=dict(self.client.headers),
                    follow_redirects=True,
                )
                time.sleep(delay)
        raise RuntimeError(f"request failed after {attempts} attempts: {url} :: {last_err}")

    def get(self, path: str, **kw) -> httpx.Response:
        return self.request("GET", path, **kw)

    def close(self):
        self.client.close()
