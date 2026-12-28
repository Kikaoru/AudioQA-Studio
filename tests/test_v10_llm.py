import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from audioqa.llm.client import chat
from audioqa.llm.client import test_connection as probe_connection
from audioqa.llm.store import load_api_key, public_settings, save_settings


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A003
        return

    def do_GET(self):  # noqa: N802
        if self.path.endswith("/models"):
            self._send({"data": [{"id": "local-test-model"}]})
            return
        self.send_error(404)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        if body.get("stream"):
            payload = (
                'data: {"choices":[{"delta":{"content":"hel"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"lo"}}],"usage":{"prompt_tokens":3,"completion_tokens":2,"total_tokens":5}}\n\n'
                "data: [DONE]\n\n"
            )
            encoded = payload.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)
            return
        self._send(
            {
                "model": body.get("model"),
                "choices": [{"message": {"content": "measured only"}}],
                "usage": {"prompt_tokens": 4, "completion_tokens": 2, "total_tokens": 6},
            }
        )

    def _send(self, payload):
        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


def _serve():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def test_settings_hide_api_key(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIOQA_HOME", str(tmp_path))
    save_settings({"backend": "custom", "base_url": "http://127.0.0.1:9/v1", "model": "x", "api_key": "secret-test-key"})
    public = public_settings()
    assert public["api_key_set"] is True
    assert "secret-test-key" not in json.dumps(public)
    assert load_api_key() == "secret-test-key"
    text = (tmp_path / "llm.json").read_text(encoding="utf-8")
    assert "secret-test-key" not in text


def test_connection_and_chat_against_local_server(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIOQA_HOME", str(tmp_path))
    server = _serve()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}/v1"
        settings = {
            "backend": "openai_compatible",
            "base_url": base,
            "model": "local-test-model",
            "temperature": 0.1,
            "context": 128,
            "streaming": False,
            "timeout_s": 5,
            "retry": 0,
        }
        probed = probe_connection(settings)
        assert probed["ok"] is True
        assert "local-test-model" in probed["models"]
        result = chat([{"role": "user", "content": "ping"}], settings)
        assert result["content"] == "measured only"
        assert result["usage"]["total_tokens"] == 6
        settings["streaming"] = True
        streamed = chat([{"role": "user", "content": "ping"}], settings)
        assert streamed["content"] == "hello"
        assert streamed["usage"]["total_tokens"] == 5
    finally:
        server.shutdown()


def test_unavailable_backend_is_reported(tmp_path, monkeypatch):
    monkeypatch.setenv("AUDIOQA_HOME", str(tmp_path))
    probed = probe_connection(
        {
            "backend": "lmstudio",
            "base_url": "http://127.0.0.1:1/v1",
            "timeout_s": 0.3,
        }
    )
    assert probed["ok"] is False
    assert probed["error"]
