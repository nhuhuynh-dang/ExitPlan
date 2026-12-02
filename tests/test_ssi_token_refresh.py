"""Offline checks of bounded SSI token refresh; no credentials or network."""
from datetime import date
from unittest.mock import Mock, patch

import pytest

from src.ingest.ssi_fastconnect_v3 import SSIReadOnlyClient, SSIAuthError, SSIResponseError


def response(status, payload=None):
    r = Mock()
    r.status_code = status
    r.json.return_value = payload
    return r


def client_with_session(*replies, refresh=True):
    session = Mock()
    session.post.side_effect = [
        response(200, {"accessToken": "mock-first"}),
        response(200, {"accessToken": "mock-renewed"}),
    ]
    session.get.side_effect = replies
    return SSIReadOnlyClient(session=session, api_key="mock-key",
                             api_secret="mock-secret", refresh_on_401=refresh), session


@pytest.mark.parametrize("unauthorized", [response(401), response(200, {"code": "401"})])
def test_refresh_retries_same_history_page(unauthorized):
    c, session = client_with_session(
        response(200, {"data": [{"tradingDate": "2026/11/30"}], "pageCount": 2}),
        unauthorized,
        response(200, {"data": [{"tradingDate": "2026/12/01"}], "pageCount": 2}),
    )
    with patch("src.ingest.ssi_fastconnect_v3.time.sleep"):
        rows = c.ohlc_daily("HPG", date(2026, 11, 30), date(2026, 12, 1), page_size=1)
    assert len(rows) == 2
    assert session.post.call_count == 2
    calls = session.get.call_args_list
    assert [call.kwargs["params"]["pageIndex"] for call in calls] == [1, 2, 2]
    assert calls[1].kwargs["headers"]["Authorization"] == "Bearer mock-first"
    assert calls[2].kwargs["headers"]["Authorization"] == "Bearer mock-renewed"


def test_repeated_401_stops_after_one_refresh():
    c, session = client_with_session(response(401), response(401))
    with patch("src.ingest.ssi_fastconnect_v3.time.sleep"):
        with pytest.raises(SSIAuthError, match="401"):
            c.securities_by_board("HOSE")
    assert session.post.call_count == 2
    assert session.get.call_count == 2
    assert c._token is None


@pytest.mark.parametrize("status,error", [(403, SSIAuthError), (429, SSIResponseError)])
def test_permission_and_rate_limit_are_not_retried(status, error):
    c, session = client_with_session(response(status))
    with pytest.raises(error):
        c.securities_by_board("HOSE")
    assert session.post.call_count == session.get.call_count == 1


def test_refresh_is_opt_in():
    c, session = client_with_session(response(401), refresh=False)
    with pytest.raises(SSIAuthError, match="401"):
        c.securities_by_board("HOSE")
    assert session.post.call_count == session.get.call_count == 1
