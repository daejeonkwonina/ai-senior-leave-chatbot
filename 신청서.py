"""고른 날짜로 연차 신청서(HTML, A4)를 만들고 PDF로 뽑습니다."""
import html
import shutil
import subprocess
from datetime import date
from pathlib import Path

from 연차계산 import 날짜글

폴더 = Path(__file__).parent
출력폴더 = 폴더 / "신청서"

# PDF를 자동으로 뽑을 수 있는 브라우저 (있는 것 아무거나)
브라우저들 = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Whale.app/Contents/MacOS/Whale",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
]


def 신청서_html(신청자, 날짜들, 사유, 오늘):
    e = lambda s: html.escape(str(s))
    기간 = f"{날짜들[0].isoformat()} ~ {날짜들[-1].isoformat()}"
    목록 = ", ".join(날짜글(d) for d in 날짜들)
    return f"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><title>연차 신청서</title>
<style>
  @page {{ size: A4; margin: 20mm; }}
  body {{ font-family: "Apple SD Gothic Neo", "Malgun Gothic", sans-serif; color:#111; }}
  .page {{ width: 170mm; margin: 0 auto; }}
  h1 {{ text-align:center; letter-spacing: 12px; font-size: 26pt; margin: 10mm 0 8mm; }}
  table {{ width:100%; border-collapse: collapse; font-size: 12pt; }}
  th, td {{ border: 1px solid #333; padding: 4mm 3mm; }}
  th {{ background:#f2f2f2; width: 32mm; }}
  .결재 {{ width: 75mm; margin-left:auto; margin-bottom: 8mm; }}
  .결재 th {{ width:auto; text-align:center; padding:2mm; }}
  .결재 td {{ height: 18mm; }}
  .본문 {{ margin: 14mm 0; font-size: 13pt; text-align:center; line-height: 2; }}
  .서명 {{ text-align:right; font-size: 13pt; line-height: 2.2; }}
  .인쇄 {{ position: fixed; top: 16px; right: 16px; padding: 10px 18px; font-size: 15px;
          background:#2f6fed; color:#fff; border:0; border-radius:8px; cursor:pointer; }}
  @media print {{ .인쇄 {{ display:none; }} }}
</style></head><body>
<button class="인쇄" onclick="window.print()">🖨️ PDF로 저장</button>
<div class="page">
<h1>연차 신청서</h1>
<table class="결재"><tr><th>신청인</th><th>팀장</th><th>대표</th></tr><tr><td></td><td></td><td></td></tr></table>
<table>
  <tr><th>성명</th><td>{e(신청자.get("이름", ""))}</td><th>직급</th><td>{e(신청자.get("직급", ""))}</td></tr>
  <tr><th>부서</th><td colspan="3">{e(신청자.get("부서", ""))}</td></tr>
  <tr><th>기간</th><td colspan="3">{e(기간)} (총 {len(날짜들)}일)</td></tr>
  <tr><th>사용일</th><td colspan="3">{e(목록)}</td></tr>
  <tr><th>사유</th><td colspan="3">{e(사유)}</td></tr>
</table>
<p class="본문">위와 같이 연차를 신청하오니 허가하여 주시기 바랍니다.</p>
<div class="서명">{오늘.year}년 {오늘.month}월 {오늘.day}일<br>신청인 : {e(신청자.get("이름", ""))} (인)</div>
</div></body></html>"""


def 신청서_만들기(신청자, 날짜들, 사유, 오늘=None, 열기=True):
    오늘 = 오늘 or date.today()
    출력폴더.mkdir(exist_ok=True)
    이름 = f"연차신청서_{신청자.get('이름', '신청자')}_{날짜들[0].isoformat()}"
    html경로 = 출력폴더 / f"{이름}.html"
    pdf경로 = 출력폴더 / f"{이름}.pdf"
    html경로.write_text(신청서_html(신청자, 날짜들, 사유, 오늘), encoding="utf-8")

    브라우저 = next((b for b in 브라우저들 if Path(b).exists()), None)
    if 브라우저:
        subprocess.run([브라우저, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf경로}", html경로.as_uri()],
                       capture_output=True, timeout=60)
    if pdf경로.exists():
        return html경로, pdf경로
    # 크롬류 브라우저가 없으면: 기본 브라우저로 열고 ⌘P → 'PDF로 저장'
    if 열기 and shutil.which("open"):
        subprocess.run(["open", str(html경로)])
    return html경로, None
