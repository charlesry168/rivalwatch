import pytest
from app.scraper import _strip_noise, content_hash, make_diff_snippet


def test_strip_noise_removes_scripts():
    html = "<html><script>alert(1)</script><p>Hello world</p></html>"
    result = _strip_noise(html)
    assert "alert" not in result
    assert "Hello world" in result


def test_strip_noise_removes_styles():
    html = "<style>body{color:red}</style><p>Content</p>"
    result = _strip_noise(html)
    assert "color:red" not in result
    assert "Content" in result


def test_content_hash_deterministic():
    assert content_hash("hello") == content_hash("hello")
    assert content_hash("hello") != content_hash("world")


def test_content_hash_length():
    h = content_hash("test")
    assert len(h) == 64  # sha256 hex


def test_make_diff_snippet_detects_additions():
    old = "price is 29 per month"
    new = "price is 49 per month annual plan available"
    snippet = make_diff_snippet(old, new)
    assert "Added" in snippet
    assert "49" in snippet or "annual" in snippet


def test_make_diff_snippet_detects_removals():
    old = "free tier available unlimited users"
    new = "no free tier"
    snippet = make_diff_snippet(old, new)
    assert "Removed" in snippet


def test_make_diff_snippet_max_length():
    old = "a " * 100
    new = "b " * 100
    snippet = make_diff_snippet(old, new)
    assert len(snippet) <= 600
