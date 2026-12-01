"""채팅 창 챗봇의 '대화 처리' 부분 — 내 컴퓨터(웹챗봇.py)와 Vercel(api/chat.py)이 같이 씁니다.

대화 상태(지금 몇 단계인지, 이름, 후보 날짜)는 서버가 기억하지 않고
브라우저가 들고 있다가 매번 같이 보냅니다. (Vercel은 요청마다 새로 켜지기 때문)
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

import anthropic

import 연차계산 as 계산
from 신청서 import 신청서_html
from 챗봇 import AI_호출, 설명_시스템, 조건_뽑기

_client = None


def _클라이언트():
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


def 한국_오늘():
    return datetime.now(ZoneInfo("Asia/Seoul")).date()


def 처음_상태(기준일=None):
    return {"단계": "이름", "이름": "", "후보": [], "기준일": (기준일 or 한국_오늘()).isoformat()}


def 인사():
    return [{"글": "안녕하세요! 연차 도와드릴게요 🙂\n먼저 이름을 알려주세요."}]


def 대답하기(상태, 글, 번호=None):
    """(챗봇 말풍선 목록, 바뀜 상태)를 돌려줌. 말풍선: {글, 버튼?, 계산?, 신청서?}"""
    s = dict(상태 or 처음_상태())
    오늘 = date.fromisoformat(s["기준일"])
    규정, 직원들 = 계산.규정_읽기(), 계산.현황_읽기()
    나 = next((e for e in 직원들 if e["이름"] == s["이름"]), None) or \
        {"이름": s["이름"], "부서": "", "직급": "", "남은연차": 99, "사용일": []}

    if s["단계"] == "이름":
        이름 = 글.strip()
        if not 이름:
            return [{"글": "이름을 먼저 알려주세요 🙂"}], s
        찾음 = next((e for e in 직원들 if e["이름"] == 이름), None)
        덱 = (f"\n{찾음['부서']} {찾음['직급']} · 남은 연차 {찾음['남은연차']}일" if 찾음
              else "\n(현황표에 없는 이름이라 남은 연차는 확인하지 못했어요.)")
        s.update(이름=이름, 단계="대화")
        return [{"글": f"{이름}님, 반가워요!{덱}\n원하는 걸 말해 주세요. 예) 12월에 이틀 쉬고 싶어요"}], s

    if s["단계"] == "번호" and 번호 is not None and 0 <= 번호 < len(s["후보"]):
        s.update(고른날짜=s["후보"][번호], 단계="사유")
        날짜들 = [date.fromisoformat(d) for d in s["고른날짜"]]
        return [{"글": f"{계산.묶음글(날짜들)}로 할게요.\n사유를 적어 주세요. (그냥 보내면 '개인 사유')"}], s

    if s["단계"] == "사유":
        날짜들 = [date.fromisoformat(d) for d in s["고른날짜"]]
        s["단계"] = "대화"
        return [{"글": "신청서를 만들었어요! ✅\n아래 버튼으로 열고, 오른쪽 위 [🖨️ PDF로 저장]을 누르세요.",
                 "신청서": 신청서_html(나, 날짜들, 글.strip() or "개인 사유", 오늘)}], s

    # 일반 대화
    client = _클라이언트()
    설명용 = 설명_시스템(규정, 직원들)
    조건 = 조건_뽑기(client, 글, 오늘)
    if 조건["의도"] != "날짜찾기":
        return [{"글": AI_호출(client, 설명용, 글) or "그 질문에는 답하기 어려워요."}], s
    월, 일수 = 조건["월"], 조건["일수"]
    if not 1 <= 월 <= 12 or 일수 < 1:
        return [{"글": "몇 월에 며칠 쉬고 싶은지 같이 말해 주세요. 예) 12월에 이틀"}], s

    연 = 계산.연도_정하기(월, 오늘)
    후보, 사유, 안내 = 계산.후보_찾기(연, 월, 일수, s["이름"], 규정, 직원들, 오늘)

    # 날짜 목록은 프로그램이 직접 만든 글 (AI가 건드리지 않음)
    목록 = f"[{연}년 {월}월 · 연속 {일수}영업일] 계산 결과예요.\n"
    목록 += "".join(f"⚠️ {a}\n" for a in 안내)
    목록 += "\n".join(f"{n}. {계산.묶음글(b)}" for n, b in enumerate(후보, 1)) or "신청 가능한 날짜가 없어요."
    if 사유:
        목록 += "\n\n안 되는 날\n" + "\n".join(f"✗ {계산.날짜글(d)} {r}" for d, r in sorted(사유.items()))
    말 = [{"글": 목록, "계산": True}]

    결과요약 = (f"직원 요청: {글}\n계산 결과 후보: " + ("; ".join(계산.묶음글(b) for b in 후보) or "없음")
              + "\n안 되는 날: " + "; ".join(f"{계산.날짜글(d)} {r}" for d, r in sorted(사유.items()))
              + ("\n" + " ".join(안내) if 안내 else ""))
    설명 = AI_호출(client, 설명용, 결과요약 + "\n위 결과를 규정 근거로 짧게 설명해줘.")
    if 설명:
        말.append({"글": 설명})
    if 후보:
        s.update(후보=[[d.isoformat() for d in b] for b in 후보], 단계="번호")
        말.append({"글": "신청할 날짜를 눌러 주세요.", "버튼": [계산.묶음글(b) for b in 후보]})
    return 말, s


def 요청_처리(요청):
    """브라우저가 보낸 JSON → 돌려줄 JSON. 오류도 말풍선으로 바꿔 줌."""
    try:
        if 요청.get("새대화"):
            return {"말": 인사(), "상태": 처음_상태()}
        말, 상태 = 대답하기(요청.get("상태"), 요청.get("글", ""), 요청.get("번호"))
        return {"말": 말, "상태": 상태}
    except anthropic.AuthenticationError:
        return {"말": [{"글": "❗ API 키가 맞지 않거나 만료됐어요. (실습용 키는 3시간 뒤 끝나요)"}], "상태": 요청.get("상태")}
    except anthropic.APIConnectionError:
        return {"말": [{"글": "❗ 인터넷 연결을 확인해 주세요."}], "상태": 요청.get("상태")}
    except Exception as e:
        return {"말": [{"글": f"❗ 문제가 생겼어요: {e}"}], "상태": 요청.get("상태")}
