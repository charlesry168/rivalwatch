import os
import anthropic

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    return _client


SYSTEM = (
    "You are a competitive intelligence analyst. "
    "Given a URL and a diff showing what changed on a competitor's webpage, "
    "write a 1-2 sentence plain-English summary of what changed and why it might matter "
    "to a SaaS founder. Be specific. If pricing changed, state the old and new price. "
    "If a plan was added or removed, say which one. Never write generic summaries."
)


def summarise_change(url: str, diff_snippet: str) -> str:
    client = _get_client()
    prompt = f"URL: {url}\n\nDiff:\n{diff_snippet}"
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=200,
        system=SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    return message.content[0].text.strip()
