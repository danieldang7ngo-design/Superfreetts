"""Vendored edge_tts: WebSocket receive timeout + truncated-stream guard.

Two defects lived in external/edge_tts/communicate.py:

1. the session carried ``sock_read`` but ``ws_connect`` received no timeout, so
   aiohttp fell back to ``ClientWSTimeout(ws_receive=None)`` and a silent
   server blocked the read until the add-on's 180 s ``wait_for`` fired;
2. a server-side close before ``turn.end`` returned the partial mp3 as if it
   were complete (the disk cache is keyed by text, so the truncation stuck).

These tests pin the patch: kwargs carry ws_receive=60, the old-aiohttp fallback
still passes ``receive_timeout``, and audio without ``turn.end`` raises
NoAudioReceived instead of returning bytes.
"""

import asyncio

import aiohttp
import pytest

import edge_tts
from edge_tts import communicate as communicate_module
from edge_tts.exceptions import NoAudioReceived


class _AsyncContext:
    def __init__(self, value):
        self._value = value

    async def __aenter__(self):
        return self._value

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class _FakeWebSocket:
    """Minimal stand-in for aiohttp's ClientWebSocketResponse."""

    def __init__(self, messages, close_code=None):
        self._messages = list(messages)
        self.sent = []
        self.close_code = close_code

    async def send_str(self, data):
        self.sent.append(data)

    def __aiter__(self):
        return self._iterate()

    async def _iterate(self):
        for message in self._messages:
            yield message


def _audio_frame(payload=b'ID3-fake-mp3-payload'):
    headers = b'X-RequestId:abc123\r\nPath:audio\r\nContent-Type:audio/mpeg'
    header_length = 2 + len(headers)
    data = header_length.to_bytes(2, 'big') + headers + b'\r\n\r\n' + payload
    return aiohttp.WSMessage(aiohttp.WSMsgType.BINARY, data, None)


def _turn_end_frame():
    body = 'X-RequestId:abc123\r\nPath:turn.end\r\n\r\n'
    return aiohttp.WSMessage(aiohttp.WSMsgType.TEXT, body, None)


def _collect_all(communicate):
    async def _run():
        parts = []
        async for chunk in communicate.stream():
            if chunk['type'] == 'audio':
                parts.append(chunk['data'])
        return parts

    return asyncio.run(_run())


def _patch_ws_connect(monkeypatch, messages, close_code=None):
    captured = {}

    def fake_ws_connect(self, url, **kwargs):
        captured['url'] = url
        captured.update(kwargs)
        return _AsyncContext(_FakeWebSocket(messages, close_code=close_code))

    monkeypatch.setattr(aiohttp.ClientSession, 'ws_connect', fake_ws_connect)
    return captured


def test_ws_connect_receives_the_websocket_read_timeout(monkeypatch):
    captured = _patch_ws_connect(monkeypatch, [_audio_frame(), _turn_end_frame()])

    communicate = edge_tts.Communicate('xin chào thế giới', 'vi-VN-HoaiMyNeural')
    parts = _collect_all(communicate)

    assert parts, 'the happy path must still yield audio'
    assert 'timeout' in captured, captured.keys()
    assert isinstance(captured['timeout'], aiohttp.ClientWSTimeout)
    assert captured['timeout'].ws_receive == 60
    assert captured['timeout'].ws_close == 10.0
    assert 'receive_timeout' not in captured


def test_custom_receive_timeout_is_propagated(monkeypatch):
    captured = _patch_ws_connect(monkeypatch, [_audio_frame(), _turn_end_frame()])

    communicate = edge_tts.Communicate('hello', 'en-US-AriaNeural', receive_timeout=25)
    _collect_all(communicate)

    assert captured['timeout'].ws_receive == 25


def test_audio_without_turn_end_raises_instead_of_returning_partial_bytes(monkeypatch):
    # One valid audio frame, then the socket closes: no turn.end.
    _patch_ws_connect(monkeypatch, [_audio_frame()])

    communicate = edge_tts.Communicate('xin chào', 'vi-VN-HoaiMyNeural')
    with pytest.raises(NoAudioReceived) as excinfo:
        _collect_all(communicate)

    assert 'turn never ended' in str(excinfo.value)


def test_truncation_exception_carries_close_code_and_audio_bytes(monkeypatch):
    # aiohttp hides the server's 1006 close in websocket.close_code; the vendor
    # patch must surface it instead of dropping it.
    payload = b'ID3-partial-mp3'
    _patch_ws_connect(monkeypatch, [_audio_frame(payload)], close_code=1006)

    communicate = edge_tts.Communicate('xin chào', 'vi-VN-HoaiMyNeural')
    with pytest.raises(NoAudioReceived) as excinfo:
        _collect_all(communicate)

    error = excinfo.value
    assert getattr(error, 'code', None) == 1006
    audio_bytes = getattr(error, 'audio_bytes', None)
    assert audio_bytes and audio_bytes >= len(payload)
    assert '({} bytes before close)'.format(audio_bytes) in str(error)
    assert 'turn never ended' in str(error)


def test_truncation_without_a_close_code_leaves_the_attribute_absent(monkeypatch):
    payload = b'ID3-partial-mp3'
    _patch_ws_connect(monkeypatch, [_audio_frame(payload)], close_code=None)

    communicate = edge_tts.Communicate('xin chào', 'vi-VN-HoaiMyNeural')
    with pytest.raises(NoAudioReceived) as excinfo:
        _collect_all(communicate)

    assert getattr(excinfo.value, 'code', None) is None
    audio_bytes = getattr(excinfo.value, 'audio_bytes', None)
    assert audio_bytes and audio_bytes >= len(payload)
    assert '({} bytes before close)'.format(audio_bytes) in str(excinfo.value)


def test_old_aiohttp_without_client_ws_timeout_uses_receive_timeout(monkeypatch):
    monkeypatch.delattr(aiohttp, 'ClientWSTimeout', raising=False)
    assert not hasattr(aiohttp, 'ClientWSTimeout')

    captured = _patch_ws_connect(monkeypatch, [_audio_frame(), _turn_end_frame()])

    communicate = edge_tts.Communicate('hello', 'en-US-AriaNeural')
    _collect_all(communicate)

    assert captured.get('receive_timeout') == 60
    assert 'timeout' not in captured


def test_helper_falls_back_when_client_ws_timeout_rejects_kwargs(monkeypatch):
    class _Boom(object):
        def __init__(self, **kwargs):
            raise TypeError('unexpected keyword argument')

    monkeypatch.setattr(aiohttp, 'ClientWSTimeout', _Boom)
    assert communicate_module._ws_receive_timeout(60) == {'receive_timeout': 60}


def test_no_audio_at_all_still_raises_no_audio_received(monkeypatch):
    _patch_ws_connect(monkeypatch, [_turn_end_frame()])

    communicate = edge_tts.Communicate('xin chào', 'vi-VN-HoaiMyNeural')
    with pytest.raises(NoAudioReceived) as excinfo:
        _collect_all(communicate)
    assert 'No audio was received' in str(excinfo.value)
