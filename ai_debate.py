"""AI 토론 앱 (Streamlit + OpenRouter)
설치: pip install streamlit requests
실행: streamlit run ai_debate.py
"""
import requests
import streamlit as st

API = "https://openrouter.ai/api/v1"
DEBATERS = [  # (이름, 모델 ID 접두어, 기본 역할)
    ("GPT", "openai/", "찬성 측"),
    ("Gemini", "google/", "반대 측"),
    ("Claude", "anthropic/", "논리와 근거를 검증하는 사람"),
    ("Grok", "x-ai/", "통념을 뒤집어 보는 사람"),
]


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
            "max_tokens": 2000,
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


st.title("AI 토론장")

try:
    ids = model_ids()
except requests.RequestException as e:
    st.error(f"모델 목록을 불러오지 못했습니다: {e}")
    st.stop()

with st.sidebar:
    key = st.text_input("OpenRouter API 키", type="password")
    rounds = st.slider("라운드 수", 1, 5, 2)
    chosen = []
    for name, prefix, role in DEBATERS:
        options = [i for i in ids if i.startswith(prefix)]
        if options and st.checkbox(name, value=True):
            model = st.selectbox(f"{name} 모델", options)
            role = st.text_input(f"{name} 역할", role)
            chosen.append((name, model, role))

topic = st.text_area("토론 주제", placeholder="예: 대학 시험에서 AI 사용을 허용해야 하는가")

if st.button("토론 시작", type="primary"):
    if not key or not topic.strip() or len(chosen) < 2:
        st.warning("API 키와 주제를 입력하고, 참가자를 2명 이상 선택하세요.")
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
            for name, model, role in chosen:
                system = (
                    f"너는 토론 참가자 {name}이고 역할은 '{role}'이다. 한국어로 5문장 이내로 말한다. "
                    "앞선 발언이 있으면 누구의 말인지 밝히고 약점을 하나 이상 지적한다. "
                    "모르는 사실은 지어내지 않는다."
                )
                speak(name, model, system, f"이제 {name}의 발언 차례다.")
        st.subheader("결론")
        name, model, _ = chosen[0]
        speak(name, model, "너는 중립적인 사회자다. 한국어로 답한다.",
              "합의한 점, 남은 쟁점, 잠정 결론을 짧게 정리해라.")
        st.download_button("토론 기록 저장", "\n\n".join(history), "debate.txt")
    except (RuntimeError, requests.RequestException) as e:
        st.error(f"토론이 중단됐습니다. 키, 잔액, 모델을 확인하세요. ({e})")
