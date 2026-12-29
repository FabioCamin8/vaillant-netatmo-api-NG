"""Heating anticipation and room temperature offset: request bodies and response checks."""

import httpx
import pytest

from test_shared_readonly import body, make_client
from vaillant_netatmo_api_ng import (
    MIGO_PROFILE,
    VAILLANT_PROFILE,
    NonOkResponseException,
    RequestClientException,
    TemperatureControlMode,
    ThermMode,
)

HOST = "https://app.netatmo.net/"

SUCCESSES = [
    {"status": "ok"},
    {"status": "ok", "time_server": 1},
    {"status": "ok", "body": {}},
    {"body": {}},  # no status and no error, accepted by the optional reads too
    {"status": "ok", "error": None, "errors": []},
    {"status": "ok", "body": {"error": {}, "errors": []}},
]
FAILURES = [
    {"status": "ok", "error": {"code": 21, "message": "invalid"}},
    {"status": "ok", "error": "invalid"},
    {"status": "ok", "errors": [{"code": 21}]},
    {"status": "ok", "body": {"error": {"code": 21}}},
    {"status": "ok", "body": {"errors": [{"code": 6, "id": "module"}]}},
    {"error": {"code": 21}},
    {"status": "error"},
    {"status": "failed", "errors": []},
    [],
]


async def set_anticipation(client):
    await client.async_set_heating_anticipation("home", True)


async def set_offset(client):
    await client.async_set_room_temperature_offset("home", "room", 0.5)


both_writes = pytest.mark.parametrize("write", [set_anticipation, set_offset])


# Request bodies


@pytest.mark.parametrize("profile", [VAILLANT_PROFILE, MIGO_PROFILE])
@pytest.mark.parametrize("anticipation", [True, False])
async def test_anticipation_sends_only_that_setting(profile, anticipation):
    client, calls = make_client(lambda request, n: {"status": "ok"}, profile=profile)
    assert await client.async_set_heating_anticipation("home", anticipation) is None
    assert [(call.method, str(call.url)) for call in calls] == [("POST", HOST + "api/sethomedata")]
    assert body(calls[0]) == {"home": {"id": "home", "anticipation": anticipation}}
    assert body(calls[0])["home"]["anticipation"] is anticipation


@pytest.mark.parametrize("profile", [VAILLANT_PROFILE, MIGO_PROFILE])
@pytest.mark.parametrize("offset", [0.1, 0, 0.0, -1.5])
async def test_offset_is_sent_in_degrees_as_a_single_object(profile, offset):
    client, calls = make_client(lambda request, n: {"status": "ok"}, profile=profile)
    assert await client.async_set_room_temperature_offset("home", "room", offset) is None
    assert [(call.method, str(call.url)) for call in calls] == [("POST", HOST + "api/setroommeasureoffset")]
    assert body(calls[0]) == {
        "home_id": "home",
        "room_id": "room",
        "data_type": "temperature",
        "device_type": "NAVaillant",
        "offset": offset,
    }


# Responses


@both_writes
@pytest.mark.parametrize("response", SUCCESSES)
async def test_success_and_empty_error_lists_are_accepted(write, response):
    client, calls = make_client(lambda request, n: response)
    await write(client)
    assert len(calls) == 1


@both_writes
@pytest.mark.parametrize("response", FAILURES)
async def test_application_error_on_http_200_is_raised_after_one_request(write, response):
    client, calls = make_client(lambda request, n: httpx.Response(200, json=response))
    with pytest.raises(NonOkResponseException):
        await write(client)
    assert len(calls) == 1


@both_writes
async def test_http_400_is_a_client_error(write):
    client, calls = make_client(lambda request, n: httpx.Response(400, json={"error": {"code": 21}}))
    with pytest.raises(RequestClientException):
        await write(client)
    assert len(calls) == 1


# Existing mode setting


async def test_mode_setting_does_not_send_anticipation():
    client, calls = make_client(lambda request, n: {"status": "ok"})
    await client.async_set_home_data("home", TemperatureControlMode.HEATING, ThermMode.SCHEDULE)
    assert body(calls[0]) == {
        "home": {"id": "home", "temperature_control_mode": "heating", "therm_mode": "schedule"},
        "app_identifier": "app_thermostat_vaillant",
    }
