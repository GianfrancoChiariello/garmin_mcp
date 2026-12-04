"""Integration tests for jarvis_extras write tools (mocked Garmin client)."""

import json
from unittest.mock import MagicMock

import pytest
from mcp.server.fastmcp import FastMCP

from garmin_mcp import jarvis_extras


@pytest.fixture
def app(mock_garmin_client):
    jarvis_extras.configure(mock_garmin_client)
    return jarvis_extras.register_tools(FastMCP("Test Jarvis"))


def _text(result):
    return result[0][0].text


def _resp(status=200, body=None):
    r = MagicMock(status_code=status)
    r.content = b"x" if body is not None else b""
    r.json.return_value = body
    return r


@pytest.mark.asyncio
async def test_send_scheduled_workouts(app, mock_garmin_client):
    mock_garmin_client.client.put.return_value = _resp(204)
    data = json.loads(_text(await app.call_tool("send_scheduled_workouts_to_devices", {})))
    assert data["status"] == "success"
    assert mock_garmin_client.client.put.call_args.args[1] == "/workout-service/schedule/sendtodevices"


@pytest.mark.asyncio
async def test_send_scheduled_workouts_http_error(app, mock_garmin_client):
    mock_garmin_client.client.put.return_value = _resp(500)
    assert json.loads(_text(await app.call_tool("send_scheduled_workouts_to_devices", {})))["status"] == "failed"


@pytest.mark.asyncio
async def test_create_note(app, mock_garmin_client):
    mock_garmin_client.client.post.return_value = {"id": 42}
    data = json.loads(_text(await app.call_tool(
        "create_calendar_note", {"date": "2026-11-24", "name": "Ajuste", "content": "x"})))
    assert data["note_id"] == 42
    assert mock_garmin_client.client.post.call_args.kwargs["json"]["noteName"] == "Ajuste"


@pytest.mark.asyncio
async def test_create_note_bad_date(app, mock_garmin_client):
    out = _text(await app.call_tool("create_calendar_note", {"date": "24/11", "name": "x"}))
    assert "YYYY-MM-DD" in out
    mock_garmin_client.client.post.assert_not_called()


@pytest.mark.asyncio
async def test_update_note(app, mock_garmin_client):
    mock_garmin_client.client.put.return_value = _resp(204)
    data = json.loads(_text(await app.call_tool(
        "update_calendar_note", {"note_id": 42, "date": "2026-11-25", "name": "Ajuste"})))
    assert data["status"] == "success"
    assert mock_garmin_client.client.put.call_args.args[1] == "/calendar-service/note/42"


@pytest.mark.asyncio
async def test_delete_note_requires_confirm(app, mock_garmin_client):
    data = json.loads(_text(await app.call_tool("delete_calendar_note", {"note_id": 42})))
    assert data["status"] == "preview"
    mock_garmin_client.client.delete.assert_not_called()


@pytest.mark.asyncio
async def test_delete_note(app, mock_garmin_client):
    mock_garmin_client.client.delete.return_value = _resp(204)
    data = json.loads(_text(await app.call_tool("delete_calendar_note", {"note_id": 42, "confirm": True})))
    assert data["status"] == "success"


@pytest.mark.asyncio
async def test_set_daily_goal(app, mock_garmin_client):
    mock_garmin_client.client.put.return_value = _resp(200, {"goalValue": 20})
    data = json.loads(_text(await app.call_tool(
        "set_daily_goal", {"goal_type": "floors_climbed", "value": 20, "date": "2026-11-24"})))
    assert data["status"] == "success"
    assert mock_garmin_client.client.put.call_args.args[1] == "/goal-service/goal/user/effective/floors-climbed/2026-11-24"


@pytest.mark.asyncio
async def test_set_daily_goal_rejects_type(app, mock_garmin_client):
    out = _text(await app.call_tool("set_daily_goal", {"goal_type": "STEPS", "value": 1}))
    assert "goal_type must be one of" in out
    mock_garmin_client.client.put.assert_not_called()


@pytest.mark.asyncio
async def test_set_steps_goal_manual_and_auto(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.return_value = {"goalType": "STEPS", "userGoal": 0}
    mock_garmin_client.client.put.return_value = _resp(200, {})
    data = json.loads(_text(await app.call_tool("set_steps_goal", {"steps": 9000, "date": "2026-11-24"})))
    assert data["user_goal"] == 9000 and data["category"] == "manual"
    data = json.loads(_text(await app.call_tool("set_steps_goal", {"date": "2026-11-24"})))
    assert data["user_goal"] == 0 and data["category"] == "my-auto"


@pytest.mark.asyncio
async def test_copy_workout(app, mock_garmin_client):
    mock_garmin_client.client.post.return_value = {"workoutId": 9, "workoutName": "Copia"}
    data = json.loads(_text(await app.call_tool("copy_workout", {"workout_id": 5, "name": "Copia"})))
    assert data["workout_id"] == 9
    assert mock_garmin_client.client.post.call_args.kwargs["data"] == b"Copia"


@pytest.mark.asyncio
async def test_update_workout_requires_segments(app, mock_garmin_client):
    out = _text(await app.call_tool("update_workout", {"workout_id": 5, "workout_json": "{}"}))
    assert "workoutSegments" in out
    mock_garmin_client.client.put.assert_not_called()


@pytest.mark.asyncio
async def test_update_workout(app, mock_garmin_client):
    mock_garmin_client.client.put.return_value = _resp(204)
    wj = json.dumps({"workoutId": 1, "workoutSegments": [{"segmentOrder": 1}]})
    data = json.loads(_text(await app.call_tool("update_workout", {"workout_id": 5, "workout_json": wj})))
    assert data["status"] == "success"
    assert mock_garmin_client.client.put.call_args.kwargs["json"]["workoutId"] == 5


@pytest.mark.asyncio
async def test_read_tools_exception(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.side_effect = Exception("boom")
    for name in ("get_effective_goals", "get_steps_goal", "get_user_settings"):
        assert "failed" in _text(await app.call_tool(name, {}))


@pytest.mark.asyncio
async def test_set_sleep_schedule(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.return_value = {
        "id": 1, "userData": {}, "userSleep": {"sleepTime": 79200, "wakeTime": 21600}}
    mock_garmin_client.client.put.return_value = _resp(204)
    data = json.loads(_text(await app.call_tool("set_sleep_schedule", {"sleep_time": "00:00", "wake_time": "08:00"})))
    assert data["status"] == "success"
    sent = mock_garmin_client.client.put.call_args.kwargs["json"]
    assert sent["userSleep"]["sleepTime"] == 0 and sent["userSleep"]["wakeTime"] == 28800
    assert sent["userData"] == {}


@pytest.mark.asyncio
async def test_set_sleep_schedule_bad_time(app, mock_garmin_client):
    out = _text(await app.call_tool("set_sleep_schedule", {"sleep_time": "25:00", "wake_time": "08:00"}))
    assert "HH:MM" in out
    mock_garmin_client.client.put.assert_not_called()


# --- Lecturas: caso feliz -------------------------------------------------------


@pytest.mark.asyncio
async def test_get_effective_goals(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.return_value = [{"goalType": "HYDRATION", "goalValue": 2500}]
    data = json.loads(_text(await app.call_tool("get_effective_goals", {"date": "2026-11-24"})))
    assert data["date"] == "2026-11-24"
    assert data["goals"][0]["goalValue"] == 2500
    assert mock_garmin_client.client.connectapi.call_args.args[0] == "/goal-service/goal/user/effective/2026-11-24"


@pytest.mark.asyncio
async def test_get_effective_goals_defaults_to_today(app, mock_garmin_client):
    import datetime

    mock_garmin_client.client.connectapi.return_value = []
    data = json.loads(_text(await app.call_tool("get_effective_goals", {})))
    assert data["date"] == datetime.date.today().isoformat()


@pytest.mark.asyncio
async def test_get_steps_goal(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.return_value = {"goalType": "STEPS", "userGoal": 8000}
    data = json.loads(_text(await app.call_tool("get_steps_goal", {"date": "2026-11-24"})))
    assert data["goal"]["userGoal"] == 8000
    assert mock_garmin_client.client.connectapi.call_args.args[0].endswith("/consolidated/steps/2026-11-24")


@pytest.mark.asyncio
async def test_get_user_settings(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.return_value = {"userSleep": {"sleepTime": 0, "wakeTime": 28800}}
    data = json.loads(_text(await app.call_tool("get_user_settings", {})))
    assert data["userSleep"]["wakeTime"] == 28800


# --- Validaciones: no llaman a Garmin -------------------------------------------


@pytest.mark.asyncio
async def test_impossible_date_is_rejected(app, mock_garmin_client):
    out = json.loads(_text(await app.call_tool("create_calendar_note", {"date": "2026-02-30", "name": "x"})))
    assert out["status"] == "failed"
    mock_garmin_client.client.post.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("tool,args", [
    ("create_calendar_note", {"date": "2026-11-24", "name": "   "}),
    ("update_calendar_note", {"note_id": 1, "date": "2026-11-24", "name": ""}),
    ("copy_workout", {"workout_id": 5, "name": " "}),
])
async def test_empty_name_is_rejected(app, mock_garmin_client, tool, args):
    out = json.loads(_text(await app.call_tool(tool, args)))
    assert out["status"] == "failed"
    assert "name must not be empty" in out["message"]
    mock_garmin_client.client.post.assert_not_called()
    mock_garmin_client.client.put.assert_not_called()


@pytest.mark.asyncio
async def test_update_note_bad_date(app, mock_garmin_client):
    out = _text(await app.call_tool("update_calendar_note", {"note_id": 1, "date": "25-11-2026", "name": "x"}))
    assert "YYYY-MM-DD" in out
    mock_garmin_client.client.put.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("value", [0, -5])
async def test_set_daily_goal_rejects_non_positive(app, mock_garmin_client, value):
    out = _text(await app.call_tool("set_daily_goal", {"goal_type": "HYDRATION", "value": value}))
    assert "value must be positive" in out
    mock_garmin_client.client.put.assert_not_called()


@pytest.mark.asyncio
async def test_set_steps_goal_rejects_negative(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.return_value = {"goalType": "STEPS"}
    out = _text(await app.call_tool("set_steps_goal", {"steps": -100}))
    assert "steps must be positive" in out
    mock_garmin_client.client.put.assert_not_called()


@pytest.mark.asyncio
async def test_update_workout_rejects_invalid_json(app, mock_garmin_client):
    out = json.loads(_text(await app.call_tool("update_workout", {"workout_id": 5, "workout_json": "{no es json"})))
    assert out["status"] == "failed" and out["workout_id"] == 5
    mock_garmin_client.client.put.assert_not_called()


@pytest.mark.asyncio
async def test_set_sleep_schedule_without_current_settings(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.return_value = {"userData": {}}
    out = _text(await app.call_tool("set_sleep_schedule", {"sleep_time": "00:00", "wake_time": "08:00"}))
    assert "did not return the current user settings" in out
    mock_garmin_client.client.put.assert_not_called()


# --- Lo que se manda a Garmin conserva lo que ya estaba ---------------------------


@pytest.mark.asyncio
async def test_set_steps_goal_keeps_current_fields(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.return_value = {"goalType": "STEPS", "userGoal": 0, "otro": "x"}
    mock_garmin_client.client.put.return_value = _resp(204)
    await app.call_tool("set_steps_goal", {"steps": 9000, "date": "2026-11-24"})
    sent = mock_garmin_client.client.put.call_args.kwargs["json"]
    assert sent["otro"] == "x" and sent["userGoal"] == 9000


@pytest.mark.asyncio
async def test_set_sleep_schedule_keeps_other_sleep_fields(app, mock_garmin_client):
    mock_garmin_client.client.connectapi.return_value = {
        "userSleep": {"sleepTime": 79200, "wakeTime": 21600, "sleepWindows": ["a"]}}
    mock_garmin_client.client.put.return_value = _resp(204)
    await app.call_tool("set_sleep_schedule", {"sleep_time": "23:30", "wake_time": "07:45"})
    sleep = mock_garmin_client.client.put.call_args.kwargs["json"]["userSleep"]
    assert sleep["sleepWindows"] == ["a"]
    assert sleep["sleepTime"] == 23 * 3600 + 30 * 60 and sleep["wakeTime"] == 7 * 3600 + 45 * 60
    assert sleep["defaultSleepTime"] is False and sleep["defaultWakeTime"] is False


@pytest.mark.asyncio
async def test_update_workout_forces_the_path_id(app, mock_garmin_client):
    mock_garmin_client.client.put.return_value = _resp(204)
    wj = json.dumps({"workoutId": 999, "workoutSegments": [{"segmentOrder": 1}]})
    await app.call_tool("update_workout", {"workout_id": 5, "workout_json": wj})
    assert mock_garmin_client.client.put.call_args.args[1] == "/workout-service/workout/5"


# --- Garmin contesta mal: HTTP de error y excepciones ----------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("tool,args,method", [
    ("update_calendar_note", {"note_id": 42, "date": "2026-11-25", "name": "x"}, "put"),
    ("delete_calendar_note", {"note_id": 42, "confirm": True}, "delete"),
    ("set_daily_goal", {"goal_type": "HYDRATION", "value": 2000}, "put"),
    ("set_steps_goal", {"steps": 9000}, "put"),
    ("update_workout", {"workout_id": 5, "workout_json": json.dumps({"workoutSegments": [{}]})}, "put"),
    ("set_sleep_schedule", {"sleep_time": "00:00", "wake_time": "08:00"}, "put"),
])
async def test_write_tools_report_http_error(app, mock_garmin_client, tool, args, method):
    mock_garmin_client.client.connectapi.return_value = {"userSleep": {}}
    getattr(mock_garmin_client.client, method).return_value = _resp(400)
    out = json.loads(_text(await app.call_tool(tool, args)))
    assert out["status"] == "failed"
    assert "HTTP 400" in out["message"]


@pytest.mark.asyncio
@pytest.mark.parametrize("tool,args", [
    ("send_scheduled_workouts_to_devices", {}),
    ("create_calendar_note", {"date": "2026-11-24", "name": "x"}),
    ("update_calendar_note", {"note_id": 42, "date": "2026-11-25", "name": "x"}),
    ("delete_calendar_note", {"note_id": 42, "confirm": True}),
    ("set_daily_goal", {"goal_type": "HYDRATION", "value": 2000}),
    ("set_steps_goal", {"steps": 9000}),
    ("copy_workout", {"workout_id": 5, "name": "Copia"}),
    ("update_workout", {"workout_id": 5, "workout_json": json.dumps({"workoutSegments": [{}]})}),
    ("set_sleep_schedule", {"sleep_time": "00:00", "wake_time": "08:00"}),
])
async def test_write_tools_survive_exceptions(app, mock_garmin_client, tool, args):
    mock_garmin_client.client.connectapi.return_value = {"userSleep": {}}
    for method in ("put", "post", "delete"):
        getattr(mock_garmin_client.client, method).side_effect = Exception("boom")
    out = json.loads(_text(await app.call_tool(tool, args)))
    assert out["status"] == "failed"
    assert "boom" in out["message"]


# --- _body: cómo se lee la respuesta de Garmin ------------------------------------


@pytest.mark.parametrize("resp,expected", [
    (None, None),
    ({"a": 1}, {"a": 1}),
    ([1, 2], [1, 2]),
])
def test_body_passthrough(resp, expected):
    assert jarvis_extras._body(resp) == expected


def test_body_empty_and_bad_json():
    assert jarvis_extras._body(_resp(204)) is None
    bad = _resp(200, {"x": 1})
    bad.json.side_effect = ValueError("no json")
    assert jarvis_extras._body(bad) is None
    assert jarvis_extras._body(_resp(200, {"x": 1})) == {"x": 1}
