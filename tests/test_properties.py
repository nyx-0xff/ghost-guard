"""Synthetic parser properties and controlled fuzz inputs."""

import random
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from hypothesis.database import InMemoryExampleDatabase

from ghost_guard import core, git
from ghost_guard.exceptions import OperationalError

LINE = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",), blacklist_characters="\r\n\x00"),
    max_size=70,
)
SIGNED_LINE = st.one_of(
    *(
        st.from_regex(pattern, fullmatch=True).map(lambda text: f"({text})")
        for pattern in core.PATTERNS.values()
    )
)


@given(SIGNED_LINE)
@settings(database=InMemoryExampleDatabase())
def test_signature_prefilter_preserves_all_matching_rules(line):
    expected = [rule for rule, pattern in core.PATTERNS.items() if pattern.search(line)]
    assert expected
    assert list(core.detect(line, 8)) == expected


@given(st.lists(st.binary(max_size=80), min_size=1, max_size=7), st.binary(min_size=1))
@settings(database=InMemoryExampleDatabase())
def test_git_batch_preserves_binary_boundaries_and_rejects_trailing_data(blobs, trailing):
    objects = {f"{index:040x}": blob for index, blob in enumerate(blobs)}
    sizes = {oid: len(blob) for oid, blob in objects.items()}
    response = b"".join(
        f"{oid} blob {len(blob)}\n".encode() + blob + b"\n" for oid, blob in objects.items()
    )
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(git, "run_git", lambda *_args, **_kwargs: response)
        assert git.added_blobs(Path("."), sizes) == objects
        patch.setattr(git, "run_git", lambda *_args, **_kwargs: response + trailing)
        with pytest.raises(OperationalError, match="unexpected staged blob data"):
            git.added_blobs(Path("."), sizes)


@given(st.lists(LINE, min_size=1, max_size=20), st.integers(min_value=1, max_value=1000))
@settings(database=InMemoryExampleDatabase())
def test_patch_reproduces_unicode_and_git_line_offsets(lines, start):
    patch = f"@@ -0,0 +{start},{len(lines)} @@\n".encode()
    patch += b"".join(b"+" + line.encode() + b"\r\n" for line in lines)
    assert list(core._lines(patch, True)) == list(enumerate(lines, start))


@given(st.binary(max_size=256))
@settings(database=InMemoryExampleDatabase())
def test_arbitrary_paths_remain_in_the_public_vocabulary(path):
    output = core.public_path(path, 7)
    assert output == "[staged-file-0007]" or output.encode("ascii") in core._PUBLIC_PATHS


@pytest.mark.parametrize(
    "data",
    [
        b"@@ -0,0 +0,1 @@\n+fixture\n",
        b"@@ -0,0 +" + b"9" * 5000 + b" @@\n+fixture\n",
        b"@@ -0,0 +1,1 @@\n+fixture\n+extra\n",
        b"@@ -0,0 +1,1 @@\ninvalid\n+fixture\n",
    ],
)
def test_invalid_patch_positions_fail_closed(data):
    with pytest.raises(core._CannotScan):
        list(core._lines(data, True))


def test_seeded_patch_fuzz_has_only_bounded_outcomes():
    randomizer = random.Random(62531)
    seed = b"@@ -2,1 +2,2 @@\n-old\n+fixture\n+new\n"
    for _ in range(400):
        offsets = randomizer.sample(range(len(seed)), k=randomizer.randint(1, 8))
        data = bytearray(seed)
        for position in offsets:
            data[position] = randomizer.randrange(256)
        try:
            lines = list(core._lines(bytes(data), True))
        except core._CannotScan:
            continue
        assert all(number > 0 and len(text.encode()) <= core.MAX_LINE for number, text in lines)
