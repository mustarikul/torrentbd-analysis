"""Network transports.

The scraper never downloads .torrent payloads or media.  It only fetches HTML
pages, AJAX HTML fragments and one POST endpoint that returns the description
HTML.  Two transports are provided:

* RdpTransport (default): evaluates same-origin fetch() inside a real,
  authenticated Firefox tab through Firefox's remote debugging server.
* RequestsTransport (optional): plain HTTP using requests.Session and an
  optional Netscape cookie jar.  On Cloudflare-protected networks this may
  receive a 403 "Just a moment..." challenge; that is reported as an error.
"""
from __future__ import annotations

import json
import os
import random
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode, urljoin, urlsplit

from .rdp import RDP, RDPError


class TransportError(RuntimeError):
    pass


class ChallengeError(TransportError):
    pass


class RetryableError(TransportError):
    pass


@dataclass
class Response:
    ok: bool
    status: int | None
    url: str
    headers: dict[str, str] = field(default_factory=dict)
    text: str = ""
    error: str | None = None


def _looks_like_challenge(resp: Response) -> bool:
    head = (resp.text or "")[:6000].lower()
    if resp.status == 403 and ("just a moment" in head or "cf-mitigated" in " ".join(f"{k}:{v}" for k, v in resp.headers.items()).lower()):
        return True
    if "just a moment..." in head and "cloudflare" in head:
        return True
    return False


def _serialize_form(data: dict[str, Any] | list[tuple[str, Any]] | None) -> str:
    if not data:
        return ""
    items = data.items() if isinstance(data, dict) else data
    return urlencode([(str(k), str(v)) for k, v in items])


class BaseTransport:
    base_url: str
    delay: float
    jitter: float

    def __init__(self, base_url: str, delay: float = 1.0, jitter: float = 0.2, retries: int = 3, backoff: float = 2.0, seed: int | None = 20261223):
        self.base_url = base_url.rstrip("/") + "/"
        self.delay = max(0.0, float(delay))
        self.jitter = max(0.0, float(jitter))
        self.retries = max(0, int(retries))
        self.backoff = max(0.0, float(backoff))
        self._rng = random.Random(seed)

    def _throttle(self) -> None:
        wait = self.delay
        if self.jitter:
            wait += self._rng.uniform(0, self.jitter)
        if wait > 0:
            time.sleep(wait)

    def close(self) -> None:  # pragma: no cover - overridden
        pass

    def fetch(self, path_or_url: str, method: str = "GET", data: Any = None, *, ajax: bool = False, timeout: float = 90.0) -> Response:
        raise NotImplementedError

    def fetch_with_retries(self, path_or_url: str, method: str = "GET", data: Any = None, *, ajax: bool = False, timeout: float = 90.0) -> Response:
        last_err: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                self._throttle()
                resp = self.fetch(path_or_url, method=method, data=data, ajax=ajax, timeout=timeout)
                if not resp.ok:
                    raise TransportError(resp.error or f"HTTP {resp.status}")
                if resp.status in (403, 408, 425, 429, 500, 502, 503, 504) or _looks_like_challenge(resp):
                    if _looks_like_challenge(resp):
                        raise ChallengeError("Cloudflare challenge returned instead of site content")
                    raise RetryableError(f"HTTP {resp.status}")
                if resp.status and resp.status >= 400:
                    raise TransportError(f"HTTP {resp.status}")
                return resp
            except ChallengeError as exc:
                last_err = exc
                # Retrying a Cloudflare challenge inside the same browser is
                # occasionally useful after clearance refreshes, but usually
                # indicates the tab is not on a valid authenticated session.
            except (TransportError, RDPError, TimeoutError, EOFError, OSError, ValueError) as exc:
                last_err = exc
            if attempt < self.retries:
                time.sleep(self.backoff * (2**attempt))
        raise TransportError(f"request failed after {self.retries + 1} attempts: {last_err}")


class RdpTransport(BaseTransport):
    """Fetch pages from inside a real Firefox tab via the DevTools RDP server."""

    def __init__(self, base_url: str = "https://www.torrentbd.net/", host: str = "127.0.0.1", port: int = 6000, tab_actor: str | None = None, **kwargs):
        super().__init__(base_url=base_url, **kwargs)
        self.host = host
        self.port = int(port)
        self.tab_actor = tab_actor or os.environ.get("TBD_RDP_TAB_ACTOR") or None
        self._rdp: RDP | None = None
        self._console: str | None = None
        self._candidates: list[dict] = []
        self._candidate_idx = 0

    def _connect(self) -> None:
        self._drop()
        self._rdp = RDP(self.host, self.port, timeout=90)
        tabs = self._rdp.request("root", "listTabs").get("tabs") or []
        host = urlsplit(self.base_url).hostname or "torrentbd.net"
        if self.tab_actor:
            ordered = [t for t in tabs if t.get("actor") == self.tab_actor]
            if not ordered:
                raise TransportError(f"RDP tab actor {self.tab_actor!r} not found; available: {[t.get('actor') for t in tabs]}")
        else:
            matches = [t for t in tabs if host in (t.get("url") or "") or "torrentbd" in (t.get("title") or "").lower()]
            if not matches:
                raise TransportError(
                    "No TorrentBD tab found in the Firefox debugging session. Open https://www.torrentbd.net/ and log in first."
                )
            # Prefer background TorrentBD tabs (newest first) so the user's selected
            # tab is left untouched; the selected tab is the last fallback.
            ordered = [t for t in reversed(matches) if not t.get("selected")] + [t for t in matches if t.get("selected")]
        self._candidates = ordered
        self._candidate_idx = 0
        self._activate(0)

    def _activate(self, index: int) -> None:
        self._candidate_idx = index
        tab = self._candidates[index]
        target = self._rdp.request(tab["actor"], "getTarget")
        frame = target.get("frame", target)
        console = frame.get("consoleActor")
        if not console:
            raise TransportError("Could not resolve the tab console actor")
        self._console = console

    def _rotate(self) -> bool:
        """Switch to the next candidate tab.  Returns False if none is left."""
        if self._candidate_idx + 1 >= len(self._candidates):
            return False
        self._rdp.close()
        self._rdp = RDP(self.host, self.port, timeout=90)
        self._activate(self._candidate_idx + 1)
        return True

    def _drop(self) -> None:
        if self._rdp is not None:
            self._rdp.close()
        self._rdp = None
        self._console = None
        self._candidates = []
        self._candidate_idx = 0

    def _ensure(self) -> None:
        if self._rdp is None or self._console is None:
            self._connect()

    def _read_longstring(self, actor: str, length: int, chunk: int = 200_000) -> str:
        parts: list[str] = []
        start = 0
        while start < length:
            end = min(length, start + chunk)
            rep = self._rdp.request(actor, "substring", timeout=60, start=start, end=end)
            val = rep.get("substring", "")
            if not val:
                break
            parts.append(val)
            start = end
        try:
            self._rdp.request(actor, "release", timeout=10)
        except Exception:
            pass
        return "".join(parts)

    def _eval(self, text: str, *, await_promise: bool = False, timeout: float = 90.0):
        self._ensure()
        fields: dict[str, Any] = {"text": text, "eager": False}
        if await_promise:
            fields["mapped"] = {"await": True}
        self._rdp.send(self._console, "evaluateJSAsync", **fields)
        deadline = time.time() + timeout
        while time.time() < deadline:
            msg = self._rdp._read_packet()
            if msg.get("type") == "evaluationResult" and msg.get("from") == self._console:
                if msg.get("hasException") or msg.get("exception"):
                    raise TransportError(f"JavaScript exception: {msg.get('exception')}")
                res = msg.get("result")
                if isinstance(res, dict) and res.get("type") == "longString" and res.get("actor"):
                    res = self._read_longstring(res["actor"], int(res.get("length") or len(res.get("initial", ""))))
                return res
            self._rdp.events.append(msg)
        raise TimeoutError("JavaScript evaluation timed out")

    def fetch(self, path_or_url: str, method: str = "GET", data: Any = None, *, ajax: bool = False, timeout: float = 90.0) -> Response:
        tried = 0
        while True:
            resp = self._fetch_once(path_or_url, method=method, data=data, ajax=ajax, timeout=timeout)
            tried += 1
            blocked = (not resp.ok) or resp.status == 403 or _looks_like_challenge(resp)
            if blocked and tried < len(self._candidates):
                try:
                    if self._rotate():
                        continue
                except Exception:
                    pass
            return resp

    def _fetch_once(self, path_or_url: str, method: str = "GET", data: Any = None, *, ajax: bool = False, timeout: float = 90.0) -> Response:
        url = urljoin(self.base_url, path_or_url)
        method = method.upper()
        body = _serialize_form(data)
        script = """
        (async () => {
          try {
            const opts = {method: %s, credentials: 'include', redirect: 'follow', headers: %s};
            const body = %s;
            if (opts.method !== 'GET' && opts.method !== 'HEAD' && body !== null) opts.body = body;
            const r = await fetch(%s, opts);
            const text = await r.text();
            const headers = {};
            r.headers.forEach((v, k) => { headers[k] = v; });
            return JSON.stringify({ok: true, status: r.status, url: r.url, redirected: r.redirected, headers: headers, text: text});
          } catch (e) {
            return JSON.stringify({ok: false, error: String(e)});
          }
        })()
        """ % (
            json.dumps(method),
            json.dumps({
                "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
                **({"X-Requested-With": "XMLHttpRequest"} if ajax else {}),
                **({"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"} if body else {}),
            }),
            json.dumps(body if body else None),
            json.dumps(url),
        )
        raw = self._eval(script, await_promise=True, timeout=timeout)
        try:
            payload = json.loads(raw)
        except Exception as exc:
            raise TransportError(f"invalid response from page fetch: {exc}") from exc
        return Response(
            ok=bool(payload.get("ok")),
            status=payload.get("status"),
            url=payload.get("url") or url,
            headers=payload.get("headers") or {},
            text=payload.get("text") or "",
            error=payload.get("error"),
        )

    def close(self) -> None:
        self._drop()


class RequestsTransport(BaseTransport):
    """Optional plain HTTP transport.

    Direct HTTP is known to receive Cloudflare's 403 challenge on some hosts.
    Use only with a valid session cookie jar and only where that is acceptable.
    """

    def __init__(self, base_url: str = "https://www.torrentbd.net/", cookie_file: str | None = None, user_agent: str | None = None, **kwargs):
        super().__init__(base_url=base_url, **kwargs)
        import requests  # local import keeps RDP-only usage dependency-free

        self._requests = requests
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": user_agent or "Mozilla/5.0 (X11; Linux x86_64; rv:142.0) Gecko/20100101 Firefox/142.0",
            "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        })
        if cookie_file:
            from http.cookiejar import MozillaCookieJar

            jar = MozillaCookieJar(cookie_file)
            jar.load(ignore_discard=True, ignore_expires=True)
            self.session.cookies = jar

    def fetch(self, path_or_url: str, method: str = "GET", data: Any = None, *, ajax: bool = False, timeout: float = 90.0) -> Response:
        url = urljoin(self.base_url, path_or_url)
        headers = {"X-Requested-With": "XMLHttpRequest"} if ajax else {}
        try:
            if method.upper() == "GET":
                r = self.session.get(url, headers=headers, timeout=timeout, allow_redirects=True)
            else:
                body = _serialize_form(data)
                if body:
                    headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8"
                r = self.session.request(method.upper(), url, data=body, headers=headers, timeout=timeout, allow_redirects=True)
            return Response(True, r.status_code, r.url, {k.lower(): v for k, v in r.headers.items()}, r.text, None)
        except Exception as exc:
            return Response(False, None, url, {}, "", str(exc))

    def close(self) -> None:
        try:
            self.session.close()
        except Exception:
            pass
