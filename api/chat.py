"""Vercel(인터넷 공개 주소)에서 채팅을 처리하는 파일.
API 키는 코드에 없고, Vercel 설정의 환경 변수 ANTHROPIC_API_KEY 에서 읽어요."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # 위 폴더의 부품들을 불러오기 위해

from 대화 import 요청_처리  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        길이 = int(self.headers.get("Content-Length", 0))
        답 = 요청_처리(json.loads(self.rfile.read(길이) or b"{}"))
        내용 = json.dumps(답, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(내용)
