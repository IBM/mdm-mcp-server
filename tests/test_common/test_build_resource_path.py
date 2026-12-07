# Copyright [2026] [IBM]
# Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0)
# See the LICENSE file in the project root for license information.

"""Unit tests for BaseMDMAdapter._build_resource_path."""

import pytest

from common.core.base_adapter import BaseMDMAdapter

build = BaseMDMAdapter._build_resource_path


def test_prefix_and_value():
    assert build("algorithms", "person") == "algorithms/person"


def test_slashes_are_encoded():
    assert build("algorithms", "../entities/x") == "algorithms/..%2Fentities%2Fx"


def test_non_string_segment_is_stringified():
    assert build("groups", 42) == "groups/42"


def test_percent_is_encoded_so_double_decoding_is_not_possible():
    assert build("x", "%2e%2e") == "x/%252e%252e"


@pytest.mark.parametrize("segment", ["..", ".", "", None])
def test_unsafe_segments_are_rejected(segment):
    with pytest.raises(ValueError):
        build("algorithms", segment)


@pytest.mark.parametrize(
    "segment, expected",
    [
        ("...", "x/..."),
        (" ..", "x/%20.."),
        ("..\\x", "x/..%5Cx"),
        ("a?b=c", "x/a%3Fb%3Dc"),
        ("a#frag", "x/a%23frag"),
        ("http://evil.com", "x/http%3A%2F%2Fevil.com"),
        ("//evil.com", "x/%2F%2Fevil.com"),
        ("a\x00b", "x/a%00b"),
        ("a\r\nHost: evil", "x/a%0D%0AHost%3A%20evil"),
    ],
)
def test_hostile_segments_stay_a_single_segment(segment, expected):
    result = build("x", segment)
    assert result == expected
    assert result.count("/") == 1
