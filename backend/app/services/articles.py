"""Bounded public article and lead-image retrieval for the local post editor."""
import ipaddress
import socket
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin

import httpx


class ArticleError(ValueError):
    pass


@dataclass
class Article:
    url: str
    text: str
    image: bytes | None


def public_address(host: str) -> str:
    addresses = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    ips = [ipaddress.ip_address(row[4][0]) for row in addresses]
    if not ips or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in ips):
        raise ArticleError("Use a publicly accessible article address.")
    return str(next((ip for ip in ips if ip.version == 4), ips[0]))


def fetch(url: str, *, image: bool = False) -> tuple[str, bytes, str]:
    limit = 8_000_000 if image else 3_000_000
    deadline = time.monotonic() + 20
    try:
        for _ in range(5):
            target = httpx.URL(url)
            if (target.scheme not in ("http", "https") or not target.host or target.userinfo
                    or target.port is not None or "%" in target.host):
                raise ArticleError("Use a public HTTP or HTTPS link without a login or custom port.")
            host = target.raw_host.decode("ascii")
            # Pin the connection to a checked IP. Preserve the original host for TLS and HTTP.
            pinned = target.copy_with(host=public_address(host))
            headers = {"Host": target.netloc.decode("ascii"), "Accept-Encoding": "identity",
                       "User-Agent": "MediaHub/1.0 (local article reader)"}
            with httpx.Client(timeout=8, trust_env=False) as client, client.stream(
                "GET", pinned, headers=headers, extensions={"sni_hostname": host}, follow_redirects=False
            ) as response:
                if response.has_redirect_location:
                    url = urljoin(str(target), response.headers["location"])
                    continue
                response.raise_for_status()
                kind = response.headers.get("content-type", "").split(";")[0].lower().strip()
                expected = {"image/jpeg", "image/png", "image/webp"} if image else {"text/html", "application/xhtml+xml"}
                if kind not in expected or response.headers.get("content-encoding", "identity") != "identity":
                    raise ArticleError("Unsupported content. Paste the article text into the prompt.")
                data = bytearray()
                for chunk in response.iter_raw():
                    if len(data) + len(chunk) > limit or time.monotonic() > deadline:
                        raise ArticleError("Page too large or slow. Paste its text into the prompt.")
                    data.extend(chunk)
                return str(target), bytes(data), response.charset_encoding or "utf-8"
    except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError) as exc:
        if isinstance(exc, ArticleError):
            raise
        raise ArticleError("Could not read that page. Remove the link and paste the article text instead.") from exc
    raise ArticleError("Too many redirects. Paste the article text instead.")


class ArticleParser(HTMLParser):
    ignored = {"script", "style", "nav", "footer", "aside", "noscript", "form", "svg", "template"}

    def __init__(self):
        super().__init__()
        self.skipping = 0
        self.in_article = False
        self.field = ""
        self.words = []
        self.title = ""
        self.heading = ""
        self.image_url = ""
        self.paragraphs = []
        self.article = []

    def handle_starttag(self, tag, attrs):
        if not self.skipping and self.field == "p" and tag in ("p", "div", "h1", "h2", "article", "footer"):
            self.handle_endtag("p")
        if tag in self.ignored:
            self.skipping += 1
        if self.skipping:
            return
        if tag == "meta":
            meta = dict(attrs)
            if (meta.get("property") or meta.get("name")) in ("og:image", "twitter:image"):
                self.image_url = self.image_url or meta.get("content") or ""
        if tag == "article":
            self.in_article = True
        if tag in ("p", "h1", "title"):
            self.field = tag
            self.words = []

    def handle_data(self, data):
        if self.field and not self.skipping:
            self.words.append(data)

    def handle_endtag(self, tag):
        if not self.skipping and self.field == "p" and tag in ("article", "main", "body", "div"):
            self.handle_endtag("p")
        if tag in self.ignored:
            self.skipping = max(0, self.skipping - 1)
        elif not self.skipping:
            if tag == "article":
                self.in_article = False
            if tag == self.field:
                text = " ".join("".join(self.words).split())
                if tag == "p" and text:
                    self.paragraphs.append(text)
                    if self.in_article:
                        self.article.append(text)
                elif tag == "h1":
                    self.heading = self.heading or text
                elif tag == "title":
                    self.title = self.title or text
                self.field = ""


def read_article(url: str, *, include_image: bool = True) -> Article:
    final, body, encoding = fetch(url)
    parser = ArticleParser()
    try:
        parser.feed(body.decode(encoding, errors="replace"))
        parser.close()
    except (LookupError, ValueError, AssertionError) as exc:
        raise ArticleError("Could not parse this article. Paste its text instead.") from exc
    text = "\n".join(parser.article or parser.paragraphs)
    if len(text) < 100:
        raise ArticleError("No readable article found. Remove the link and paste the article text instead.")
    image = None
    if include_image and parser.image_url:
        try:
            _, image, _ = fetch(urljoin(final, parser.image_url), image=True)
        except ValueError:
            pass  # A missing or blocked image should not prevent editing the story.
    return Article(final, f"{parser.heading or parser.title}\n{text}".strip()[:40000], image)
