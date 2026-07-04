import asyncio
import re
import tempfile
from pathlib import Path

import edge_tts
import streamlit as st

st.set_page_config(page_title="영어 음성 MP3", page_icon="🎙️")

VOICES = {
    "Jenny · 여성 · 미국": "en-US-JennyNeural",
    "Guy · 남성 · 미국": "en-US-GuyNeural",
    "Sonia · 여성 · 영국": "en-GB-SoniaNeural",
    "Ryan · 남성 · 영국": "en-GB-RyanNeural",
    "Natasha · 여성 · 호주": "en-AU-NatashaNeural",
}
MAX_CHARS = 22_000


def split_text(text: str, limit: int = 2_500) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if len(current) + len(sentence) + 1 <= limit:
            current = f"{current} {sentence}".strip()
            continue
        if current:
            chunks.append(current)
        current = ""
        while len(sentence) > limit:
            cut = sentence.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            chunks.append(sentence[:cut].strip())
            sentence = sentence[cut:].strip()
        current = sentence
    if current:
        chunks.append(current)
    return chunks


async def create_mp3(text: str, voice: str, rate: int, output: Path) -> None:
    parts: list[Path] = []
    try:
        for number, chunk in enumerate(split_text(text)):
            part = output.parent / f"part_{number:03d}.mp3"
            await edge_tts.Communicate(
                chunk, voice, rate=f"{rate:+d}%"
            ).save(str(part))
            parts.append(part)

        output.write_bytes(b"".join(part.read_bytes() for part in parts))
    finally:
        for part in parts:
            part.unlink(missing_ok=True)


st.title("🎙️ 영어 음성 MP3 만들기")
st.write("영어 문장을 붙여 넣고 자연스러운 음성 파일로 저장하세요.")

text = st.text_area(
    "영어 문장",
    height=300,
    placeholder="Paste your English sentences here...",
)

left, right = st.columns(2)
with left:
    voice_name = st.selectbox("목소리", list(VOICES))
with right:
    speed = st.slider("말하기 속도", -30, 30, 0, 5, format="%d%%")

repeat_count = st.slider("문장별 반복 횟수", 1, 10, 1)
input_sentences = [
    sentence.strip()
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    if sentence.strip()
]
speech_text = " ".join(
    sentence
    for sentence in input_sentences
    for _ in range(repeat_count)
)
character_count = len(speech_text)
minutes = character_count / 900
st.caption(
    f"{character_count:,} / {MAX_CHARS:,}자 · 예상 재생시간 약 {minutes:.1f}분"
)

if character_count > MAX_CHARS:
    st.error("약 20분 분량을 넘었습니다. 문장을 조금 줄여주세요.")

if st.button("음성 만들기", type="primary", use_container_width=True):
    if not text.strip():
        st.warning("영어 문장을 먼저 입력해주세요.")
    elif character_count <= MAX_CHARS:
        try:
            with st.spinner("음성을 만드는 중입니다. 긴 글은 몇 분 걸릴 수 있어요..."):
                with tempfile.TemporaryDirectory(prefix="english_voice_") as folder:
                    output = Path(folder) / "english_voice.mp3"
                    asyncio.run(
                        create_mp3(speech_text, VOICES[voice_name], speed, output)
                    )
                    mp3 = output.read_bytes()

            st.success("완성되었습니다!")
            st.audio(mp3, format="audio/mp3")
            st.download_button(
                "MP3 다운로드",
                data=mp3,
                file_name="english_voice.mp3",
                mime="audio/mpeg",
                use_container_width=True,
            )
        except Exception as error:
            st.error("음성 생성에 실패했습니다. 인터넷 연결을 확인해주세요.")
            with st.expander("오류 내용"):
                st.code(str(error))
