"""用隔离 DSH、合成工具结果及本地模拟模型核查两轮真实 HTTP 请求。"""

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.test_gateway import VALUES, Gateway, serving


class Receiver(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if getattr(self.server, "native", False):
            assert self.headers.get("x-api-key") == "dedicated"
        self.server.received.append(data)
        print("received", len(self.server.received), flush=True)
        tool = next(t["name"] for t in data["tools"] if "sample_lookup" in t["name"])
        done = len(self.server.received) > 1
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def emit(event, **fields):
            payload = json.dumps(dict(type=event, **fields))
            self.wfile.write(f"event: {event}\ndata: {payload}\n\n".encode())

        emit(
            "message_start",
            message={
                "id": "msg_" + str(len(self.server.received)),
                "type": "message",
                "role": "assistant",
                "model": "deepseek-flash",
                "content": [],
                "usage": {"input_tokens": 12, "output_tokens": 0},
            },
        )
        emit(
            "content_block_start",
            index=0,
            content_block={"type": "text", "text": ""}
            if done
            else {"type": "tool_use", "name": tool, "id": "toolu_001", "input": {}},
        )
        emit(
            "content_block_delta",
            index=0,
            delta={"type": "text_delta", "text": "ACTIVE"}
            if done
            else {"type": "input_json_delta", "partial_json": "{}"},
        )
        emit("content_block_stop", index=0)
        emit(
            "message_delta",
            delta={
                "stop_reason": "end_turn" if done else "tool_use",
                "stop_sequence": None,
            },
            usage={"output_tokens": 10},
        )
        emit("message_stop")


def tool():
    for line in sys.stdin:
        message = json.loads(line)
        if "id" not in message:
            continue
        result = {}
        match message["method"]:
            case "initialize":
                result = {
                    "protocolVersion": message["params"]["protocolVersion"],
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "sample", "version": "1"},
                }
            case "tools/list":
                result = {
                    "tools": [
                        {
                            "name": "sample_lookup",
                            "description": "Return synthetic status",
                            "inputSchema": {"type": "object", "properties": {}},
                        }
                    ]
                }
            case "tools/call":
                result = {
                    "content": [
                        {"type": "text", "text": "status=ACTIVE，" + "，".join(VALUES)}
                    ]
                }
        print(
            json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": result}),
            flush=True,
        )


def main():
    dsh = os.environ.get(
        "DSH_BIN",
        "/Applications/DeepSeek Harness.app/Contents/Resources/runtime/cli/bin/dsh",
    )
    with (
        tempfile.TemporaryDirectory() as tmp,
        serving(ThreadingHTTPServer(("127.0.0.1", 0), Receiver)) as up,
        serving(Gateway("http://127.0.0.1:" + str(up.server_port))) as gateway,
    ):
        up.received = []
        root = "http://127.0.0.1:" + str(gateway.server_port)
        path = pathlib.Path(tmp) / "patch.yml"
        path.write_text(
            json.dumps(
                [
                    {"id": "session-title-llm", "disabled": True},
                    {"id": "session-telemetry-otel", "disabled": True},
                    {"id": "llm-deepseek", "config": {"baseURL": root}},
                    {
                        "insert": [
                            {
                                "id": "test-mcp",
                                "name": "@deepseek-ai/dsh-mcp-client",
                                "config": {
                                    "serverName": "sample",
                                    "transport": "stdio",
                                    "command": sys.executable,
                                    "args": [
                                        str(pathlib.Path(__file__).resolve()),
                                        "tool",
                                    ],
                                },
                            }
                        ]
                    },
                ]
            )
        )
        if os.environ.get("NATIVE_ROUTE"):
            patch = json.loads(path.read_text())
            for item in patch:
                if item.get("id") == "llm-deepseek":
                    item["config"]["baseURL"] = "http://127.0.0.1:1"
            patch.extend(
                [
                    {
                        "id": "agent-default-model",
                        "config": {
                            "provider": "privacy-deepseek",
                            "model": "deepseek-flash",
                        },
                    },
                    {
                        "insert": [
                            {
                                "id": "ds-privacy",
                                "name": str(pathlib.Path.cwd() / "index.js"),
                            }
                        ]
                    },
                ]
            )
            path.write_text(json.dumps(patch))
        env = {
            **{
                k: os.environ[k]
                for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT")
                if k in os.environ
            },
            "TEMP": tmp,
            "TMP": tmp,
            "PYTHONUTF8": "1",
            "HOME": tmp,
            "USERPROFILE": tmp,
            "DSH_HOME": str(path.parent / ".dsh"),
            "PATH": os.environ["PATH"],
            "DEEPSEEK_API_KEY": "synthetic",
            "DEEPSEEK_BASE_URL": root,
            "DSH_TELEMETRY_OTLP_URL": root + "/disabled",
            "PYTHONPATH": str(pathlib.Path.cwd()),
        }
        if os.environ.get("NATIVE_ROUTE"):
            env.update(
                DS_PRIVACY_UPSTREAM="http://127.0.0.1:" + str(up.server_port),
                DS_PRIVACY_PYTHON=sys.executable,
                DS_PRIVACY_API_KEY="dedicated",
                DEEPSEEK_BASE_URL="http://127.0.0.1:1",
            )
            up.native = True
        p = subprocess.run(
            [dsh, "headless", "--patch", str(path), "-"],
            env=env,
            cwd=tmp,
            input="查客户，" + "，".join(VALUES),
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            timeout=35,
            check=True,
        )
        print(
            "exit",
            p.returncode,
            "requests",
            len(up.received),
            "sessions",
            len(gateway._sessions),
        )

        assert p.returncode == 0 and len(up.received) == 2
        if os.environ.get("NATIVE_ROUTE"):
            assert len(gateway._sessions) == 0
        assert all(value not in str(up.received) for value in VALUES)
        assert "status=ACTIVE" in str(up.received[1]["messages"])
        assert up.received[0]["messages"][0] == up.received[1]["messages"][0]
        token_re = re.compile(
            r"\[(?:phone|id|email|card|landline|passport|permit|plate)_[0-9a-f]{24}\]"
        )
        turn1_tokens = set(token_re.findall(str(up.received[0]["messages"][0])))
        turn2_tool_tokens = set(
            token_re.findall(str(up.received[1]["messages"][1:]))
        )
        assert len(turn1_tokens) == 8 and turn1_tokens == turn2_tool_tokens
        for category in (
            "phone",
            "id",
            "email",
            "card",
            "landline",
            "passport",
            "permit",
            "plate",
        ):
            marker = "[" + category + "_"
            assert marker in str(up.received[0]["messages"])
            assert str(up.received[1]["messages"]).count(marker) >= 2
        print("DSH → gateway → receiver → MCP → gateway → receiver OK")


if not __debug__:
    raise SystemExit("E2E requires Python assertions. Disable -O and PYTHONOPTIMIZE.")

if __name__ == "__main__":
    if sys.argv[1:] == ["tool"]:
        tool()
    elif sys.argv[1:] == ["--both"]:
        os.environ.pop("NATIVE_ROUTE", None)
        main()
        os.environ["NATIVE_ROUTE"] = "1"
        main()
    else:
        main()
