"""AI 토론 앱 (Streamlit + OpenRouter)
설치: pip install streamlit requests
실행: streamlit run ai_debate.py
"""
import hmac
import time

import requests
import streamlit as st

API = "https://openrouter.ai/api/v1"
DEBATERS = [  # (이름, 모델 ID 접두어)
    ("GPT", "openai/"),
    ("Gemini", "google/"),
    ("Claude", "anthropic/"),
    ("Grok", "x-ai/"),
]
CHEAP = ("mini", "flash", "haiku", "fast")  # 기본 선택으로 쓸 가벼운 모델


@st.cache_data(ttl=3600)
def model_ids():
    res = requests.get(f"{API}/models", timeout=30)
    res.raise_for_status()
    # 최신 모델이 앞에 오도록 정렬
    data = sorted(res.json()["data"], key=lambda m: m.get("created", 0), reverse=True)
    return [m["id"] for m in data]


def ask(key, model, system, user):
    res = requests.post(
        f"{API}/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        },
        timeout=180,
    )
    if not res.ok:
        raise RuntimeError(f"{res.status_code}: {res.text[:300]}")
    text = res.json()["choices"][0]["message"].get("content")
    if not text:
        raise RuntimeError("빈 응답입니다. 다른 모델을 골라 보세요.")
    return text.strip()


def secret(name):
    try:
        return str(st.secrets.get(name, ""))
    except FileNotFoundError:
        return ""


def key_input():
    saved, password = secret("OPENROUTER_API_KEY"), secret("APP_PASSWORD")
    if not (saved and password):
        return st.text_input("OpenRouter API 키", type="password")
    typed = st.text_input("앱 비밀번호", type="password")
    if hmac.compare_digest(typed.encode(), password.encode()):
        return saved
    if typed:
        time.sleep(2)  # 비밀번호 마구 대입 늦추기
        st.error("비밀번호가 틀렸습니다.")
    return ""


st.title("AI 토론장")

try:
    ids = model_ids()
except requests.RequestException as e:
    st.error(f"모델 목록을 불러오지 못했습니다: {e}")
    st.stop()

with st.sidebar:
    key = key_input()
    rounds = st.slider("라운드 수", 1, 5, 1)
    chosen = []
    for name, prefix in DEBATERS:
        options = [i for i in ids if i.startswith(prefix)]
        if options and st.checkbox(name, value=True):
            default = next((n for n, i in enumerate(options) if "omni" not in i and any(w in i.split("/")[1].split("-") for w in CHEAP)), 0)
            chosen.append((name, st.selectbox(f"{name} 모델", options, index=default)))

topic = st.text_area("토론 주제", placeholder="예: 지금 금리 인상이 적절한가? (현재 금리, 물가 수치를 함께 적으면 좋아요)")

if st.button("토론 시작", type="primary"):
    if not key or not topic.strip() or len(chosen) < 2:
        st.warning("사이드바에 비밀번호(또는 API 키)를, 화면에 주제를 입력하고, 참가자를 2명 이상 선택하세요.")
        st.stop()

    history = [f"토론 주제: {topic}"]

    def speak(name, model, system, instruction):
        with st.chat_message(name):
            with st.spinner(f"{name} 생각 중"):
                reply = ask(key, model, system, "\n\n".join(history) + "\n\n" + instruction)
            st.markdown(f"**{name}**\n\n{reply}")
        history.append(f"[{name}] {reply}")

    try:
        for r in range(1, rounds + 1):
            st.subheader(f"{r}라운드")
            for name, model in chosen:
                system = (
                    f"너는 자유 토론에 참여한 {name}이다. 정해진 찬반 역할 없이 네가 타당하다고 보는 의견을 "
                    "한국어로 필요한 만큼 충분히 자세히 말한다. 앞선 의견이 있으면 누구의 말인지 밝히며 공감하거나, "
                    "보완하거나, 다르게 생각하는 점을 솔직하게 이야기한다. 억지로 반대하거나 맞장구치지 않는다. "
                    "모르는 사실이나 최신 수치는 지어내지 않는다."
                )
                speak(name, model, system, f"이제 {name}의 발언 차례다.")
        st.subheader("결론")
        name, model = chosen[0]
        speak(name, model, "너는 중립적인 사회자다. 한국어로 답한다.",
              "공통된 의견, 갈린 의견, 더 확인할 점을 짧게 정리해라.")
        st.download_button("토론 기록 저장", "\n\n".join(history), "debate.txt")
    except (RuntimeError, requests.RequestException) as e:
        st.error(f"토론이 중단됐습니다. 키, 잔액, 모델을 확인하세요. ({e})")
