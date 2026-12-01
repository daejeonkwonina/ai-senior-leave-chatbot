"""AI 선임 챗봇 — 브라우저 채팅 창 버전 (내 컴퓨터에서 켜기)
실행:  python3 웹챗봇.py   또는  「챗봇 켜기.command」 더블클릭
→ 브라우저에 채팅 창이 열립니다. 끝낼 때는 터미널에서 control + C.

인터넷 공개 주소(Vercel)에서는 이 파일 대신 api/chat.py 가 같은 일을 합니다.
"""
import json
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from 챗봇 import 키_불러오기
from 대화 import 요청_처리

폴더 = Path(__file__).parent
포트 = int(os.environ.get("PORT", 8765))
보여줄파일 = {"/": "index.html", "/slides": "slides.html", "/slides.html": "slides.html"}


class 처리기(BaseHTTPRequestHandler):
    def _보내기(self, 코드, 내용, 종류):
        self.send_response(코드)
        self.send_header("Content-Type", 종류)
        self.end_headers()
        self.wfile.write(내용)

    def do_GET(self):
        경로 = unquote(self.path.split("?")[0])
        if 경로 in 보여줄파일 and (폴더 / 보여줄파일[경로]).exists():
            self._보내기(200, (폴더 / 보여줄파일[경로]).read_bytes(), "text/html; charset=utf-8")
        else:
            self._보내기(404, "없는 페이지".encode(), "text/plain; charset=utf-8")

    def do_POST(self):
        길이 = int(self.headers.get("Content-Length", 0))
        답 = 요청_처리(json.loads(self.rfile.read(길이) or b"{}"))
        self._보내기(200, json.dumps(답, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def log_message(self, *args):
        pass  # 터미널을 조용하게


if __name__ == "__main__":
    키_불러오기()
    주소 = f"http://localhost:{포트}"
    print(f"🤖 AI 선임 챗봇이 켜졌어요 → {주소}")
    print("   끝내려면 이 창에서 control + C 를 누르세요.")
    if "--안열기" not in sys.argv:
        webbrowser.open(주소)
    ThreadingHTTPServer(("127.0.0.1", 포트), 처리기).serve_forever()
