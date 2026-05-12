import hashlib
import re
import httpx


_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; RivalWatch/1.0; +https://rivalwatch.io/bot)"
    )
}


def _strip_noise(html: str) -> str:
    """Remove script/style/nav boilerplate so diffs are signal, not noise."""
    html = re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<style[^>]*>.*?</style>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)
    html = re.sub(r"<[^>]+>", " ", html)
    html = re.sub(r"\s+", " ", html).strip()
    return html


def fetch_page(url: str, timeout: int = 15) -> str:
    """Return cleaned text content of a URL."""
    with httpx.Client(headers=_HEADERS, follow_redirects=True, timeout=timeout) as client:
        r = client.get(url)
        r.raise_for_status()
    return _strip_noise(r.text)


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def make_diff_snippet(old: str, new: str, context_chars: int = 400) -> str:
    """Return a short snippet showing what changed (first meaningful difference)."""
    old_words = old.split()
    new_words = new.split()

    added = [w for w in new_words if w not in set(old_words)]
    removed = [w for w in old_words if w not in set(new_words)]

    parts = []
    if removed:
        parts.append("Removed: " + " ".join(removed[:30]))
    if added:
        parts.append("Added: " + " ".join(added[:30]))

    snippet = " | ".join(parts) if parts else new[:context_chars]
    return snippet[:600]
