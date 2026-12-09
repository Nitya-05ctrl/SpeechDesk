import numpy as np

SAMPLE = {"title": "Standup", "text": "आज की meeting में update discuss करेंगे", "language": "hinglish",
          "duration_seconds": 4.2, "source": "live"}


def pcm(seconds, loud):
    """16 kHz PCM16 bytes: a 220 Hz tone (speech stand-in) or silence."""
    n = int(16000 * seconds)
    wave = 0.3 * np.sin(2 * np.pi * 220 * np.arange(n) / 16000) if loud else np.zeros(n)
    return (wave * 32767).astype("<i2").tobytes()


# ---- CRUD
def test_create_read_update_delete(client):
    created = client.post("/api/transcriptions", json=SAMPLE)
    assert created.status_code == 201
    body = created.json()
    assert body["text"] == SAMPLE["text"] and body["created_at"].endswith("+00:00")
    tid = body["id"]

    assert client.get(f"/api/transcriptions/{tid}").json()["title"] == "Standup"

    updated = client.put(f"/api/transcriptions/{tid}", json={**SAMPLE, "text": "edited text", "source": "manual"})
    assert updated.status_code == 200
    assert updated.json()["text"] == "edited text" and updated.json()["source"] == "live"   # source is immutable

    assert client.delete(f"/api/transcriptions/{tid}").status_code == 204
    assert client.get(f"/api/transcriptions/{tid}").status_code == 404
    assert client.delete(f"/api/transcriptions/{tid}").status_code == 404


def test_validation(client):
    assert client.post("/api/transcriptions", json={**SAMPLE, "text": "   "}).status_code == 422
    assert client.post("/api/transcriptions", json={**SAMPLE, "language": "fr"}).status_code == 422
    assert client.post("/api/transcriptions", json={**SAMPLE, "duration_seconds": -1}).status_code == 422
    assert client.put("/api/transcriptions/99999", json=SAMPLE).status_code == 404


def test_list_search_and_paging(client):
    for i in range(5):
        client.post("/api/transcriptions", json={**SAMPLE, "title": f"Note {i}", "text": f"hello world {i}"})
    client.post("/api/transcriptions", json={**SAMPLE, "title": "Other", "text": "नमस्ते दोस्तों"})
    page = client.get("/api/transcriptions?q=hello world&limit=2&offset=0").json()
    assert page["total"] >= 5 and len(page["items"]) == 2
    assert client.get("/api/transcriptions?q=नमस्ते").json()["total"] >= 1
    assert client.get("/api/transcriptions?q=zzzznomatch").json() == {"items": [], "total": 0}
    assert client.get("/api/transcriptions?limit=0").status_code == 422


def test_health_and_index(client):
    assert client.get("/api/health").json()["engine"] == "mock"
    assert "Speech to Text" in client.get("/").text


# ---- live transcription over WebSocket
def test_websocket_partial_final_done(client):
    with client.websocket_connect("/ws/transcribe?mode=hinglish") as ws:
        for _ in range(12):                      # 3 s of "speech" in 250 ms chunks
            ws.send_bytes(pcm(0.25, True))
        assert ws.receive_json()["type"] == "partial"
        for _ in range(5):                       # 1.25 s of silence ends the utterance
            ws.send_bytes(pcm(0.25, False))
        final = ws.receive_json()
        while final["type"] == "partial":
            final = ws.receive_json()
        assert final["type"] == "final" and "Mock transcript" in final["text"]
        ws.send_text('{"type":"stop"}')
        assert ws.receive_json()["type"] == "done"


def test_websocket_stop_flushes_pending_speech(client):
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.send_bytes(pcm(0.5, True))
        ws.send_text('{"type":"stop"}')
        assert ws.receive_json()["type"] == "final"
        assert ws.receive_json()["type"] == "done"


def test_websocket_silence_only_and_bad_input(client):
    with client.websocket_connect("/ws/transcribe") as ws:
        ws.send_bytes(pcm(2, False))
        ws.send_bytes(b"\x01")                   # odd/malformed chunk must not crash
        ws.send_text("not json")
        ws.send_text('{"type":"stop"}')
        assert ws.receive_json()["type"] == "done"   # no transcript for silence


def test_websocket_rejects_unknown_mode(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/transcribe?mode=klingon") as ws:
            ws.receive_json()
