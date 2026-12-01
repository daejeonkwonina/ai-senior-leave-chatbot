"""날짜 계산 담당 — AI를 쓰지 않습니다.
규정.md의 숫자 표 + 현황.html 표만 읽어서 규칙대로 계산하므로,
같은 입력·같은 기준일이면 언제 돌려도 같은 날짜가 나옵니다.
"""
import calendar
import re
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path

폴더 = Path(__file__).parent


# ---------- 규정.md 읽기 ----------
def 규정_읽기(경로=폴더 / "규정.md"):
    글 = Path(경로).read_text(encoding="utf-8")
    값 = {}
    for 줄 in 글.splitlines():
        m = re.match(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$", 줄)
        if m and m.group(1) not in ("항목", "---"):
            값[m.group(1)] = m.group(2)
    try:
        return {
            "원문": 글,
            "동시_최대인원": int(값["동시_최대인원"]),
            "신청기한_영업일": int(값["신청기한_영업일"]),
            "공휴일": {date.fromisoformat(d.strip()) for d in 값.get("공휴일", "").split(",") if d.strip()},
        }
    except KeyError as e:
        raise SystemExit(f"규정.md 숫자 표에 {e} 항목이 없어요. 항목 이름을 확인하세요.")


# ---------- 현황.html 읽기 ----------
class _표읽기(HTMLParser):
    def __init__(self):
        super().__init__()
        self.안 = False; self.칸안 = False; self.행 = []; self.행들 = []; self.칸 = ""

    def handle_starttag(self, tag, attrs):
        if tag == "table" and dict(attrs).get("id") == "현황표":
            self.안 = True
        elif self.안 and tag == "tr":
            self.행 = []
        elif self.안 and tag == "td":
            self.칸안 = True; self.칸 = ""

    def handle_endtag(self, tag):
        if tag == "table":
            self.안 = False
        elif self.안 and tag == "td":
            self.칸안 = False; self.행.append(self.칸.strip())
        elif self.안 and tag == "tr" and self.행:
            self.행들.append(self.행)

    def handle_data(self, data):
        if self.칸안:
            self.칸 += data


def 현황_읽기(경로=폴더 / "현황.html"):
    p = _표읽기()
    p.feed(Path(경로).read_text(encoding="utf-8"))
    직원들 = []
    for 이름, 부서, 직급, 남은, 날짜들 in p.행들:
        직원들.append({
            "이름": 이름, "부서": 부서, "직급": 직급, "남은연차": int(남은),
            "사용일": sorted(date.fromisoformat(d.strip()) for d in 날짜들.split(",") if d.strip()),
        })
    return 직원들


# ---------- 계산 ----------
def 영업일인가(d, 규정):
    return d.weekday() < 5 and d not in 규정["공휴일"]


def 가장빠른_시작일(오늘, 규정):
    """오늘 신청하면 쉴 수 있는 가장 빠른 날 = 오늘로부터 N영업일 뒤."""
    d, 남음 = 오늘, 규정["신청기한_영업일"]
    while 남음 > 0:
        d += timedelta(days=1)
        if 영업일인가(d, 규정):
            남음 -= 1
    return d


def 그날_쉬는사람(d, 직원들, 신청자):
    return [e["이름"] for e in 직원들 if e["이름"] != 신청자 and d in e["사용일"]]


def 후보_찾기(연, 월, 일수, 신청자, 규정, 직원들, 오늘):
    """그 달 안에서 '연속 영업일 N일' 묶음 중 규정을 모두 통과하는 것만 돌려줌.
    결과: (후보 목록, 날짜별 불가 사유, 안내 메시지)"""
    나 = next((e for e in 직원들 if e["이름"] == 신청자), None)
    안내 = []
    if 나 and 나["남은연차"] < 일수:
        안내.append(f"{신청자}님 남은 연차는 {나['남은연차']}일이라 {일수}일은 신청할 수 없어요.")
        return [], {}, 안내

    최소일 = 가장빠른_시작일(오늘, 규정)
    마지막날 = calendar.monthrange(연, 월)[1]
    영업일들 = [date(연, 월, n) for n in range(1, 마지막날 + 1) if 영업일인가(date(연, 월, n), 규정)]

    사유 = {}  # 날짜 -> 불가 이유
    for d in 영업일들:
        쉬는 = 그날_쉬는사람(d, 직원들, 신청자)
        if d < 최소일:
            사유[d] = f"신청 기한 지남 ({규정['신청기한_영업일']}영업일 전까지 신청)"
        elif 나 and d in 나["사용일"]:
            사유[d] = "이미 본인 연차가 잡혀 있음"
        elif len(쉬는) >= 규정["동시_최대인원"]:
            사유[d] = f"이미 {len(쉬는)}명 휴가 ({', '.join(쉬는)})"

    후보 = []
    for i in range(len(영업일들) - 일수 + 1):
        묶음 = 영업일들[i:i + 일수]
        if all(d not in 사유 for d in 묶음):
            후보.append(묶음)
    return 후보, 사유, 안내


요일 = "월화수목금토일"


def 날짜글(d):
    return f"{d.month}/{d.day}({요일[d.weekday()]})"


def 묶음글(묶음):
    return " ~ ".join([날짜글(묶음[0]), 날짜글(묶음[-1])]) if len(묶음) > 1 else 날짜글(묶음[0])


def 연도_정하기(월, 오늘):
    """이미 지난 달이면 내년으로 봄 (예: 12월에 '1월' → 다음 해 1월)."""
    return 오늘.year if 월 >= 오늘.month else 오늘.year + 1


if __name__ == "__main__":
    # 단독 실행 예: python3 연차계산.py 12 2 정하늘 2026-12-01
    import sys
    월, 일수, 이름 = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
    오늘 = date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else date.today()
    규정, 직원들 = 규정_읽기(), 현황_읽기()
    후보, 사유, 안내 = 후보_찾기(연도_정하기(월, 오늘), 월, 일수, 이름, 규정, 직원들, 오늘)
    print(*안내, sep="\n")
    for n, b in enumerate(후보, 1):
        print(f"{n}. {묶음글(b)}")
    for d, r in sorted(사유.items()):
        print(f"   ✗ {날짜글(d)} {r}")
