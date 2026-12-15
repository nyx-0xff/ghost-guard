import math
from dataclasses import asdict

import pytest

from ghost_guard import core
from ghost_guard.exceptions import OperationalError
from ghost_guard.git import Change


@pytest.mark.parametrize(
    ("rule", "value"),
    [
        ("aws_access_key", "AKIA" + "Z" * 16),
        ("aws_access_key", "ASIA" + "X" * 16),
        ("github_token", "ghp_" + "Q" * 36),
        ("github_pat", "github_pat_" + "Q" * 24),
        ("google_api_key", "AIza" + "1" * 34 + "-"),
        ("openai_or_stripe_key", "sk-proj-" + "X" * 21),
        ("openai_or_stripe_key", "sk_test_" + "X" * 21),
        ("slack_token", "xoxb-" + "0" * 12),
        ("private_key", "-----BEGIN " + "PGP PRIVATE KEY BLOCK-----"),
        ("private_key", "-----BEGIN " + "ENCRYPTED PRIVATE KEY-----"),
        ("jwt", "eyJ" + ".".join(["Z" * 12] * 3)),
        ("high_risk_assignment", 'secret = "' + "6789abcdefghijkl" + '"'),
        ("high_entropy_string", '"0123456789abcdefghijklmnopqrstuvwxyz"'),
    ],
)
def test_signatures_and_heuristics(rule, value):
    assert list(core.detect(value, 4.3)) == [rule]


def test_deduplicates_repeated_occurrences_and_scans_other_fields():
    token = "ghp_" + "Q" * 36
    value = 'secret="' + token + '", password="6789abcdefghijkl" ' + token
    assert list(core.detect(value, 4.3)) == ["github_token", "high_risk_assignment"]


def test_heuristic_threshold_does_not_override_signatures():
    value = '"0123456789abcdefghijklmnopqrstuvwxyz"'
    assert list(core.detect(value, 6)) == []
    assert list(core.detect('secret="dummy_0123456789abcdefghijkl"', 0)) == []
    assert list(core.detect('"' + "0123456789abcdef" * 2 + '"', 0)) == []
    assert list(core.detect('"abcdefghijklmnopqrstuv"', 0)) == []
    assert list(core.detect("ghp_" + "X" * 36, 8)) == ["github_token"]


def test_entropy_in_bits_is_invariant_to_repetition_order_and_alphabet():
    assert core.shannon_entropy("") == core.shannon_entropy("aa") == 0
    assert core.shannon_entropy("é字é字") == 1
    for count in (2, 10, 35, 128):
        value = "".join(map(chr, range(count)))
        assert core.shannon_entropy(value * 3) == pytest.approx(math.log2(count))
        assert core.shannon_entropy(value[::-1]) == core.shannon_entropy(value)


@pytest.mark.parametrize("threshold", [float("nan"), float("inf"), -1.0, 9.0, True, "4"])
def test_invalid_threshold_is_operational(tmp_path, threshold):
    with pytest.raises(OperationalError, match="Entropy"):
        core.scan(tmp_path, threshold)


def test_paths_with_sensitive_components_or_controls_are_opaque():
    assert core.public_path(b"src/main.py", 1) == "src/main.py"
    for path in (
        b"dir/\x1b[2J",
        b"go/\xff",
        b"AKIA" + b"X" * 16 + b"/file",
        b"p/;cmd",
        b"hello.txt",
        b"short/config.txt",
        b"docs/src/main.py",
        "código local/ação.txt".encode(),
    ):
        assert core.public_path(path, 5) == "[staged-file-0005]"


@pytest.mark.parametrize(
    ("path", "category"),
    [
        (b"tests/private.py", "tests"),
        (b"README.md", "docs"),
        (b".github/private.yml", "build"),
        (b"private.js", "source"),
        (b"private", "other"),
    ],
)
def test_categories_are_public_labels(path, category):
    assert core.change_category(path) == category


def test_patch_header_lookalikes_crlf_and_unicode_line_separator():
    content = b"+++ b/file\n@@ -0,0 +13,2 @@\n+++xyz\r\n+" + "a\u2028b\n".encode()
    assert list(core._lines(content, True)) == [(13, "++xyz"), (14, "a\u2028b")]
    assert list(core._lines(b"@@ -2 +2,2 @@\n-a\n a\n+b\n", True)) == [(3, "b")]


@pytest.mark.parametrize(
    ("content", "patch", "reason"),
    [
        (b"a\0", False, "binary"),
        (b"Binary files a and b differ\n", True, "binary"),
        (b"\xff", False, "encoding"),
        (b"x" * (core.MAX_LINE + 1), False, "line exceeds"),
        (b"invalid", True, "missing"),
        (b"@@ -0,0 +1,2 @@\n+x\n", True, "incomplete"),
        (b"@@ -0,0 +1,2 @@\n+x\n@@ -0,0 +8 @@\n+b\n", True, "incomplete"),
    ],
)
def test_partial_input_never_returns_clean(content, patch, reason):
    with pytest.raises(core._CannotScan, match=reason):
        list(core._lines(content, patch))


def test_budget_status_and_priority(tmp_path, monkeypatch):
    token = b"ghp_" + b"Q" * 36
    files = [Change(n, "000000", "100644", "0" * 40, "a" * 40, "A") for n in (b"x", b"y")]
    monkeypatch.setattr(core.git, "staged_changes", lambda _: files)
    monkeypatch.setattr(core.git, "ignore_id", lambda _: None)
    monkeypatch.setattr(core.git, "blob_sizes", lambda _, ids: {oid: len(token) for oid in ids})
    monkeypatch.setattr(core.git, "added_blob", lambda *args: token + b"\n" + token)
    monkeypatch.setattr(core, "MAX_FINDINGS", 1)
    result = core.scan(tmp_path)
    assert result.exit_code == 2 and result.state == "incomplete" and len(result.findings) == 1
    assert "finding limit" in result.skipped[0].reason
    assert token.decode() not in repr(asdict(result))
    monkeypatch.setattr(core, "MAX_TOTAL", 0)
    result = core.scan(tmp_path)
    assert len(result.skipped) == 2 and result.lines_scanned == 0
    assert all("size limit" in item.reason for item in result.skipped)


def test_time_budget_during_file(tmp_path, monkeypatch):
    change = Change(b"x", "000000", "100644", "0", "a", "A")
    monkeypatch.setattr(core.git, "staged_changes", lambda _: [change])
    monkeypatch.setattr(core.git, "ignore_id", lambda _: None)
    monkeypatch.setattr(core.git, "blob_sizes", lambda *_: {"a": 1})
    monkeypatch.setattr(core.git, "added_blob", lambda *_: b"x")
    ticks = iter((0, 1, 31, 32))
    monkeypatch.setattr(core.time, "monotonic", lambda: next(ticks))
    result = core.scan(tmp_path)
    assert result.exit_code == 2 and result.skipped[0].reason == "scan time limit"
