"""Exercise the real adapter and schema validator through an offline HTTP double."""

import http.client
import json
import ssl
from unittest.mock import Mock

import pytest

from ghost_guard import advice, providers
from ghost_guard.config import DEFAULT_MODEL
from ghost_guard.exceptions import OperationalError

MARKER = "GG_SYNTHETIC_FOR_TESTING_ONLY"


def envelope(choice):
    return json.dumps(
        {
            "candidates": [
                {
                    "finishReason": "STOP",
                    "content": {"parts": [{"text": json.dumps({"choice": choice})}]},
                }
            ]
        }
    ).encode()


@pytest.fixture
def transport(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", MARKER)
    connection = Mock()
    connect = Mock(return_value=connection)
    monkeypatch.setattr(http.client, "HTTPSConnection", connect)
    response = connection.getresponse.return_value
    response.status = 200
    response.read.return_value = envelope("update")
    return connect, connection, response


def test_tls_setup_failure_keeps_provider_and_local_details_private(transport, monkeypatch):
    connect, _, _ = transport

    def unavailable(_context):
        raise OSError(MARKER)

    monkeypatch.setattr(ssl.SSLContext, "load_default_certs", unavailable)
    with pytest.raises(OperationalError, match="Cannot initialize") as exc:
        providers._request(DEFAULT_MODEL, 5, b"{}")
    assert MARKER not in str(exc.value)
    connect.assert_not_called()


def test_commit_payload_contains_only_counts_and_no_auth_in_body(transport):
    connect, connection, response = transport
    result = providers.advise("commit", {}, 2, DEFAULT_MODEL, 7)
    assert result == "chore: update 2 staged files"
    connect.assert_called_once()
    assert connect.call_args.args == ("generativelanguage.googleapis.com",)
    assert connect.call_args.kwargs["timeout"] == 7
    ctx = connect.call_args.kwargs["context"]
    assert ctx.check_hostname and ctx.verify_mode == ssl.CERT_REQUIRED
    args, kwargs = connection.request.call_args
    assert args == ("POST", f"/v1beta/models/{DEFAULT_MODEL}:generateContent")
    assert kwargs["headers"]["x-goog-api-key"] == MARKER
    assert MARKER.encode() not in kwargs["body"]
    payload = json.loads(kwargs["body"])
    assert json.loads(payload["contents"][0]["parts"][0]["text"]) == {
        "task": "commit",
        "files": 2,
        "rule_counts": {},
        "categories": [],
    }
    assert payload["generationConfig"]["responseMimeType"] == "application/json"
    response.read.assert_called_once_with(providers._MAX_RESPONSE + 1)
    connection.close.assert_called_once_with()


def test_tls_key_log_environment_is_ignored(transport, tmp_path, monkeypatch):
    connect, _, _ = transport
    destination = tmp_path / "tls-secrets.txt"
    monkeypatch.setenv("SSLKEYLOGFILE", str(destination))
    providers.advise("commit", {}, 1, DEFAULT_MODEL, 1)
    assert connect.call_args.kwargs["context"].keylog_filename is None
    assert not destination.exists()


@pytest.mark.parametrize(
    "categories,expected_prefix",
    [
        (("docs",), "docs:"),
        (("tests",), "test:"),
        (("build",), "build:"),
        (("source",), "chore:"),
        (("other",), "chore:"),
        (("docs", "source"), "chore:"),
    ],
)
def test_local_and_external_drafts_respect_aggregate_scope(transport, categories, expected_prefix):
    _, connection, _ = transport
    message = advice.draft(3, categories)
    assert message.startswith(expected_prefix)
    assert providers.advise("commit", {}, 3, DEFAULT_MODEL, 1, categories) == message
    body = json.loads(connection.request.call_args.kwargs["body"])
    assert json.loads(body["contents"][0]["parts"][0]["text"])["categories"] == sorted(categories)


@pytest.mark.parametrize("categories", [(MARKER,), ("docs", "docs"), ("docs", "source"), [MARKER]])
def test_category_injection_and_invalid_shape_rejected(transport, categories):
    connect, _, _ = transport
    with pytest.raises(OperationalError) as exc:
        providers.advise("commit", {}, 1, DEFAULT_MODEL, 1, categories)
    assert MARKER not in str(exc.value)
    connect.assert_not_called()


@pytest.mark.parametrize("counts,choice", [({}, "inspect"), ({"private_key": 2}, "private_key")])
def test_review_recommendation(transport, counts, choice):
    _, _, response = transport
    response.read.return_value = envelope(choice)
    text = providers.advise("review", counts, 1, DEFAULT_MODEL, 1)
    assert ("Inspect" if not counts else "Rotate") in text


@pytest.mark.parametrize(
    ("status", "message"),
    [
        (302, "rejected"),
        (401, "authentication"),
        (403, "authentication"),
        (404, "rejected"),
        (429, "rate limit"),
        (503, "unavailable"),
    ],
)
def test_http_failures_do_not_read_body_or_follow_redirect(transport, status, message):
    connect, connection, response = transport
    response.status = status
    response.read.return_value = MARKER.encode()
    with pytest.raises(OperationalError, match=message) as error:
        providers.advise("review", {}, 5, DEFAULT_MODEL, 10)
    assert MARKER not in str(error.value)
    response.read.assert_not_called()
    assert connect.call_count == connection.request.call_count == 1
    connection.close.assert_called_once_with()


@pytest.mark.parametrize("error", [TimeoutError, OSError, http.client.IncompleteRead])
def test_transport_failures_are_sanitized(transport, error):
    _, connection, _ = transport
    connection.request.side_effect = error(MARKER)
    with pytest.raises(OperationalError) as exc:
        providers.advise("review", {}, 1, DEFAULT_MODEL, 1)
    assert MARKER not in str(exc.value)
    connection.close.assert_called_once_with()


@pytest.mark.parametrize(
    "raw",
    [
        b"not-json",
        b"{}",
        b"null",
        b'{"candidates":[]}',
        b'{"candidates":[{"finishReason":"SAFETY"}]}',
        envelope(MARKER),
        envelope([]),
        envelope(123),
        b'{"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":"{}"}]}}]}',
        b"0" * (providers._MAX_RESPONSE + 1),
    ],
)
def test_response_contract_rejects_invalid_and_oversized(transport, raw):
    _, _, response = transport
    response.read.return_value = raw
    with pytest.raises(OperationalError) as exc:
        providers.advise("commit", {}, 1, DEFAULT_MODEL, 5)
    assert MARKER not in str(exc.value)


@pytest.mark.parametrize(
    ("task", "counts", "files", "model", "timeout"),
    [
        ("review", {MARKER: 1}, 1, DEFAULT_MODEL, 5),
        ("review", {"github_token": True}, 1, DEFAULT_MODEL, 5),
        ("review", {}, True, DEFAULT_MODEL, 5),
        ("review", {}, -1, DEFAULT_MODEL, 5),
        ("review", {}, 1, MARKER, 5),
        ("review", {}, 1, DEFAULT_MODEL, float("nan")),
        ("review", {}, 1, DEFAULT_MODEL, 121),
        ("commit", {"jwt": 2}, 1, DEFAULT_MODEL, 5),
        (MARKER, {}, 1, DEFAULT_MODEL, 5),
    ],
)
def test_invalid_data_never_creates_connection(transport, task, counts, files, model, timeout):
    connect, _, _ = transport
    with pytest.raises(OperationalError) as exc:
        providers.advise(task, counts, files, model, timeout)
    assert MARKER not in str(exc.value)
    connect.assert_not_called()


def test_missing_key_ignores_dotenv(transport, monkeypatch, tmp_path):
    connect, _, _ = transport
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("GEMINI_API_KEY=" + MARKER, encoding="utf-8")
    with pytest.raises(OperationalError, match="GEMINI_API_KEY") as exc:
        providers.advise("review", {}, 1, DEFAULT_MODEL, 5)
    assert MARKER not in str(exc.value)
    connect.assert_not_called()
