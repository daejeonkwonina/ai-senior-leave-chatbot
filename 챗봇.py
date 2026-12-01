"""AI 선임 연차 챗봇
- AI(Claude)가 하는 일: ① 말을 알아듣기(몇 월, 며칠) ② 규정.md·현황 근거로 설명하기
- 프로그램(연차계산.py)이 하는 일: 신청 가능 날짜 계산  ← 같은 입력이면 항상 같은 결과
실행:  python3 챗봇.py            (기준일 = 오늘)
       python3 챗봇.py 2026-12-01 (기준일 고정 → 결과 재현용)
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

import anthropic

import 연차계산 as 계산
from 신청서 import 신청서_만들기

폴더 = Path(__file__).parent
모델 = "claude-opus-5-5"


# ---------- API 키: .env 파일에서 읽기 ----------
def 키_불러오기():
    env = 폴더 / ".env"
    if env.exists():
        for 줄 in env.read_text(encoding="utf-8").splitlines():
            if 줄.strip().startswith("ANTHROPIC_API_KEY="):
                os.environ["ANTHROPIC_API_KEY"] = 줄.split("=", 1)[1].strip()
    키 = os.environ.get("ANTHROPIC_API_KEY", "")
    if not 키 or "여기에" in 키:
        sys.exit("❗ .env 파일의 ANTHROPIC_API_KEY= 뒤에 강사님이 주신 키를 붙여넣고 다시 실행하세요.")


def AI_호출(client, system, 질문, 형식=None, 최대=2000):
    옵션 = {"effort": "low"}
    if 형식:
        옵션["format"] = {"type": "json_schema", "schema": 형식}
    r = client.beta.messages.create(
        model=모델, max_tokens=최대, system=system,
        messages=[{"role": "user", "content": 질문}],
        output_config=옵션,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
    )
    if r.stop_reason == "refusal":
        return None
    return next((b.text for b in r.content if b.type == "text"), "")


# ① 말 알아듣기: 문장 → {의도, 월, 일수}
조건_형식 = {
    "type": "object",
    "properties": {
        "의도": {"type": "string", "enum": ["날짜찾기", "규정질문", "기타"]},
        "월": {"type": "integer", "description": "1~12, 말하지 않았으면 0"},
        "일수": {"type": "integer", "description": "쉬고 싶은 영업일 수, 말하지 않았으면 0"},
    },
    "required": ["의도", "월", "일수"],
    "additionalProperties": False,
}


def 조건_뽑기(client, 문장, 오늘):
    sys_ = (f"오늘은 {오늘.isoformat()}이다. 직원 문장에서 연차를 원하는 '월'과 '일수'만 뽑아라. "
            "'이틀'=2, '사흘'=3, '하루'=1, '다음 달'은 오늘 기준 다음 달. 날짜를 추천하거나 계산하지 마라.")
    t = AI_호출(client, sys_, 문장, 형식=조건_형식, 최대=500)
    return json.loads(t) if t else {"의도": "기타", "월": 0, "일수": 0}


# ② 근거 기반 설명
def 설명_시스템(규정, 직원들):
    현황 = "\n".join(f"- {e['이름']}({e['직급']}) 남은연차 {e['남은연차']}일, 사용일: "
                    + (", ".join(계산.날짜글(d) for d in e["사용일"]) or "없음") for e in 직원들)
    return f"""너는 회사의 친절한 'AI 선임'이다. 아래 [규정]과 [현황]만 근거로 짧게(5줄 이내) 한국어로 답한다.
- **, # 같은 마크다운 기호 없이 평범한 글로 쓴다.
- 근거에 없는 내용은 "규정.md에 없는 내용이라 담당자에게 확인해 주세요"라고 말한다.
- 신청 가능 날짜는 프로그램이 이미 계산해 보여줬다. 날짜를 새로 만들거나 빼거나 바꾸지 말고, 왜 그런지(어떤 규정 때문인지)만 설명한다.

[규정]
{규정['원문']}

[현황]
{현황}"""


def 입력(안내):
    try:
        return input(안내).strip()
    except (EOFError, KeyboardInterrupt):
        print("\n안녕히 가세요!"); sys.exit(0)


def main():
    키_불러오기()
    오늘 = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    client = anthropic.Anthropic()
    규정, 직원들 = 계산.규정_읽기(), 계산.현황_읽기()
    설명용 = 설명_시스템(규정, 직원들)

    print(f"🤖 AI 선임: 안녕하세요! 연차 도와드릴게요. (기준일 {오늘.isoformat()})")
    이름 = 입력("   먼저 이름을 알려주세요 > ")
    나 = next((e for e in 직원들 if e["이름"] == 이름), None)
    if not 나:
        print("   현황표에 없는 이름이라 부서·직급을 여쭤볼게요.")
        나 = {"이름": 이름, "부서": 입력("   부서 > "), "직급": 입력("   직급 > "), "남은연차": 99, "사용일": []}
    print(f"   {이름}님, 원하는 걸 말해 주세요. 예) 12월에 이틀 쉬고 싶어요  (끝내려면 '끝')\n")

    while True:
        문장 = 입력("👤 나 > ")
        if 문장 in ("끝", "종료", "q", "exit"):
            print("🤖 AI 선임: 수고하셨어요!"); break
        if not 문장:
            continue

        조건 = 조건_뽑기(client, 문장, 오늘)
        if 조건["의도"] != "날짜찾기":
            print("🤖 AI 선임:", AI_호출(client, 설명용, 문장) or "그 질문에는 답하기 어려워요.", "\n")
            continue
        월, 일수 = 조건["월"], 조건["일수"]
        if not 1 <= 월 <= 12 or 일수 < 1:
            print("🤖 AI 선임: 몇 월에 며칠 쉬고 싶은지 같이 말해 주세요. 예) 12월에 이틀\n"); continue

        연 = 계산.연도_정하기(월, 오늘)
        후보, 사유, 안내 = 계산.후보_찾기(연, 월, 일수, 이름, 규정, 직원들, 오늘)

        # --- 날짜 목록은 프로그램이 직접 출력 (AI가 건드리지 않음) ---
        print(f"🤖 AI 선임: [{연}년 {월}월 · 연속 {일수}영업일] 계산 결과예요.")
        for a in 안내:
            print("   ", a)
        for n, b in enumerate(후보, 1):
            print(f"    {n}. {계산.묶음글(b)}")
        if 사유:
            print("   (안 되는 날)")
            for d, r in sorted(사유.items()):
                print(f"     ✗ {계산.날짜글(d)} {r}")

        결과요약 = (f"직원 요청: {문장}\n계산 결과 후보: "
                  + ("; ".join(계산.묶음글(b) for b in 후보) or "없음")
                  + "\n안 되는 날: " + "; ".join(f"{계산.날짜글(d)} {r}" for d, r in sorted(사유.items()))
                  + ("\n" + " ".join(안내) if 안내 else ""))
        설명 = AI_호출(client, 설명용, 결과요약 + "\n위 결과를 규정 근거로 짧게 설명해줘.")
        if 설명:
            print("\n🤖 AI 선임:", 설명)
        if not 후보:
            print(); continue

        고름 = 입력(f"\n   신청할 번호를 고르세요 (1~{len(후보)}, 안 하려면 엔터) > ")
        if not 고름.isdigit() or not 1 <= int(고름) <= len(후보):
            print(); continue
        날짜들 = 후보[int(고름) - 1]
        사유글 = 입력("   사유 (엔터 = 개인 사유) > ") or "개인 사유"
        html경로, pdf경로 = 신청서_만들기(나, 날짜들, 사유글, 오늘)
        print(f"\n✅ 신청서(HTML): {html경로}")
        if pdf경로:
            print(f"✅ PDF: {pdf경로}\n")
        else:
            print("   크롬/엣지/웨일이 없어 브라우저로 열었어요. ⌘+P → 'PDF로 저장'을 누르세요.\n")


if __name__ == "__main__":
    main()
