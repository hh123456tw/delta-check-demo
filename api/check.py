"""POST /api/check：檢查一筆鉀離子結果。不收病人資料，也不記錄內容。"""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rules import BadInput, check  # noqa: E402

MAX_BODY = 2000


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 < size <= MAX_BODY:
                raise BadInput(f"內容要有 1 到 {MAX_BODY} 個位元組")
            self.reply(200, check(json.loads(self.rfile.read(size).decode("utf-8"))))
        except BadInput as e:
            self.reply(400, {"error": str(e)})
        except (ValueError, RecursionError):  # 不是 JSON、不是 UTF-8、長度不是數字、包太多層
            self.reply(400, {"error": "內容不是正確的 JSON"})

    def do_GET(self):
        self.reply(405, {"error": "請用 POST"})

    def reply(self, status, body):
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
