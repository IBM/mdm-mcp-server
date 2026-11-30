# Copyright [2026] [IBM]
# Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0)
# See the LICENSE file in the project root for license information.

"""
Path traversal regression tests for MatchingMSAdapter.get_matching_algorithm.

``record_type`` is caller-supplied and used in the URL path, so it must never
be able to leave ``algorithms/``.
"""

from unittest.mock import MagicMock, patch
from urllib.parse import urlsplit

import pytest
import requests

from matching_ms.adapters.matching_ms_adapter import MatchingMSAdapter

CRN = "crn:v1:bluemix:public:mdm::::tenant"
BASE_URL = "https://mdm-backend.example.com/mdm/v1"
ALLOWED_PREFIX = "/mdm/v1/algorithms/"

TRAVERSAL_PAYLOADS = [
    "../entities/VICTIM-ENTITY-OTHER-TENANT",
    "../records/rec-1",
    "../../config",
    "rec/../../entities/secret",
    "../",
    "%2e%2e/admin",
    "..\\entities",
    "a?x=1",
    "a#frag",
    "//evil.com/algorithms/x",
]


@pytest.fixture
def adapter():
    adp = MatchingMSAdapter.__new__(MatchingMSAdapter)
    adp.api_base_url = BASE_URL
    adp.logger = MagicMock()
    adp.execute_get = MagicMock(return_value={})
    return adp


def _resolved_path(adapter, endpoint):
    """Path the HTTP client will actually request for this endpoint."""
    url = adapter.build_url(endpoint)
    return urlsplit(requests.Request("GET", url).prepare().url).path


@pytest.mark.parametrize("payload", TRAVERSAL_PAYLOADS)
def test_payload_cannot_leave_algorithms_prefix(adapter, payload):
    adapter.get_matching_algorithm(payload, CRN)
    endpoint = adapter.execute_get.call_args[0][0]
    prefix, _, rest = endpoint.partition("/")
    assert prefix == "algorithms"
    assert "/" not in rest
    assert _resolved_path(adapter, endpoint).startswith(ALLOWED_PREFIX)


def test_reported_payload_is_encoded(adapter):
    adapter.get_matching_algorithm("../entities/x", CRN)
    url = adapter.build_url(adapter.execute_get.call_args[0][0])
    assert url == f"{BASE_URL}/algorithms/..%2Fentities%2Fx"


@pytest.mark.parametrize("payload", ["..", ".", "", None])
def test_adapter_rejects_unsafe_record_type(adapter, payload):
    with pytest.raises(ValueError):
        adapter.get_matching_algorithm(payload, CRN)
    adapter.execute_get.assert_not_called()


def test_benign_record_type_unchanged(adapter):
    adapter.get_matching_algorithm("person", CRN, template=True)
    endpoint, params = adapter.execute_get.call_args[0]
    assert endpoint == "algorithms/person"
    assert params == {"crn": CRN, "template": "true"}


@pytest.mark.parametrize("payload", ["..", "."])
def test_service_returns_400_for_dot_segment_record_type(adapter, payload):
    from matching_ms.algorithm.service import AlgorithmService

    service = AlgorithmService(adapter=adapter)
    with patch.object(
        service, "validate_session_and_crn", return_value=("sid", CRN, "tenant")
    ):
        result = service.get_matching_algorithm(MagicMock(), payload, CRN)

    assert result["status_code"] == 400
    adapter.execute_get.assert_not_called()
