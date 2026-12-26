"""The download of the pinned recordings tries again when the server is busy, and only then."""
import io
import urllib.error

import pytest

import capture_replay


def serve(monkeypatch, *replies):
    left, waits = list(replies), []

    def urlopen(url, timeout):
        reply = left.pop(0)
        if isinstance(reply, bytes):
            return io.BytesIO(reply)
        raise reply if isinstance(reply, Exception) else urllib.error.HTTPError(url, reply, "", {}, None)

    monkeypatch.setattr(capture_replay.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(capture_replay.time, "sleep", waits.append)
    return left, waits


def test_busy_server_is_tried_again(monkeypatch):
    left, waits = serve(monkeypatch, 503, urllib.error.URLError("reset"), 429, b"data")
    assert capture_replay.download("https://example.invalid/a") == b"data"
    assert not left and waits == [2, 5, 15]


def test_gives_up_in_the_end(monkeypatch):
    left, waits = serve(monkeypatch, *[503] * 5)
    with pytest.raises(urllib.error.HTTPError):
        capture_replay.download("https://example.invalid/a")
    assert not left and len(waits) == 4


def test_missing_file_is_not_tried_again(monkeypatch):
    left, waits = serve(monkeypatch, 404, b"data")
    with pytest.raises(urllib.error.HTTPError):
        capture_replay.download("https://example.invalid/a")
    assert len(left) == 1 and not waits


def test_wrong_file_is_still_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(capture_replay, "CACHE", tmp_path)
    serve(monkeypatch, b"not the recording")
    with pytest.raises(ValueError, match="hash mismatch"):
        capture_replay.fetch()
    assert not list(tmp_path.rglob("*.*"))
