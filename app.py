"""
app.py - Giao diện Streamlit cho IT Job Search Chatbot.
Chạy: streamlit run app.py
"""
import streamlit as st
from datetime import datetime, timedelta, timezone
from backend.core import (ALL, CHAT_FILTER_LOCATIONS, CHAT_FILTER_MAJORS, EXPERIENCES, ask)

st.set_page_config(page_title="IT Job Search Chatbot", page_icon="💼", layout="wide")
st.title("💼 IT Job Search Chatbot")
st.caption("Tìm việc CNTT tại Việt Nam bằng RAG + LangChain. Chọn bộ lọc ở thanh bên rồi hỏi mình nhé!")

# ------------------------------- Sidebar ------------------------------------ #
with st.sidebar:
    st.header("🎯 Bộ lọc công việc")
    major = st.selectbox(
        "Chuyên ngành CNTT",
        CHAT_FILTER_MAJORS,
        index=0,
        format_func=lambda value: {
            "Data Analyst / Data Engineer": "Data Analyst (DA)",
            "Frontend": "Frontend (FE)",
            "Backend": "Backend (BE)",
            "Fullstack": "Fullstack (FE/BE)",
        }.get(value, value),
    )
    experience = st.selectbox("Kinh nghiệm", EXPERIENCES, index=0)
    location = st.selectbox("Nơi làm việc", CHAT_FILTER_LOCATIONS, index=0)

    major_label = {
        "Data Analyst / Data Engineer": "Data Analyst (DA)",
        "Frontend": "Frontend (FE)",
        "Backend": "Backend (BE)",
        "Fullstack": "Fullstack (FE/BE)",
    }.get(major, major)
    active = [v for v in (major_label, experience, location) if v != ALL]
    st.info(" • ".join(active) if active else "Đang tìm trên **tất cả** tin tuyển dụng")
    search_by_filters = st.button("🔎 Tìm theo bộ lọc", use_container_width=True)

    st.divider()
    if st.button("🗑️ Xóa lịch sử chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

# ------------------------------ Chat history -------------------------------- #
if "messages" not in st.session_state:
    st.session_state.messages = []  # mỗi phần tử: {"role", "content", "sources"?}


def render_sources(sources: list[dict]) -> None:
    if not sources:
        return
    with st.expander(f"📌 Nguồn công việc tham khảo ({len(sources)})"):
        for i, s in enumerate(sources, 1):
            posted_at = str(s.get("posted_at") or "").strip()
            posted_date = str(s.get("posted_date") or "").strip()
            posted_text = str(s.get("posted_text") or s.get("posted") or "").strip()
            precision = s.get("posted_precision", "unknown")
            if posted_at and ("T" in posted_at or " " in posted_at):
                try:
                    parsed = datetime.fromisoformat(posted_at.replace("Z", "+00:00"))
                    if parsed.tzinfo:
                        parsed = parsed.astimezone(timezone(timedelta(hours=7)))
                        posted_info = f"Đăng lúc {parsed:%d/%m/%Y %H:%M} (giờ Việt Nam)"
                    else:
                        posted_info = f"Ngày/giờ nguồn ghi: {parsed:%d/%m/%Y %H:%M}"
                except ValueError:
                    posted_info = f"Ngày/giờ nguồn ghi: {posted_at}"
            elif posted_date:
                try:
                    formatted_date = datetime.fromisoformat(posted_date).strftime("%d/%m/%Y")
                except ValueError:
                    formatted_date = posted_date
                if precision == "relative":
                    posted_info = f"Nguồn ghi: {posted_text or 'ngày tương đối'} · ngày ước tính {formatted_date}; giờ không được công bố"
                else:
                    posted_info = f"Ngày đăng/cập nhật: {formatted_date}; giờ không được công bố"
            elif posted_text:
                posted_info = f"Thời điểm theo nguồn: {posted_text}; giờ cụ thể không được công bố"
            else:
                posted_info = "Nguồn không cung cấp ngày/giờ đăng"
            st.markdown(
                f"**{i}. {s['title']}**  \n"
                f"🏢 {s['company']} · 💰 {s['salary']} · 📍 {s['location']} · 🎓 {s['experience']}  \n"
                f"🕒 {posted_info}  \n"
                f"🔗 [Link ứng tuyển]({s['url']})"
                + (f" ({s['source']})" if s.get("source") else "")
            )


if not st.session_state.messages:
    with st.chat_message("assistant"):
        st.markdown("Xin chào! Mình là trợ lý tìm việc CNTT. Ví dụ: *“Có job Data Analyst nào cho fresher không?”*")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        render_sources(msg.get("sources", []))

# ------------------------------- Chat input --------------------------------- #
chat_prompt = st.chat_input("Hỏi về việc làm CNTT...")
if search_by_filters or chat_prompt:
    if search_by_filters:
        selected_filters = [
            f"Chuyên ngành: {major_label}" if major != ALL else "Chuyên ngành: tất cả",
            f"Kinh nghiệm: {experience}" if experience != ALL else "Kinh nghiệm: tất cả",
            f"Địa điểm: {location}" if location != ALL else "Địa điểm: tất cả",
        ]
        display_prompt = "Tìm việc theo bộ lọc: " + " · ".join(selected_filters)
        prompt = (
            "Liệt kê TẤT CẢ tin tuyển dụng phù hợp với các tiêu chí sau, không giới hạn 5 tin. "
            + "; ".join(selected_filters)
            + ". Giữ nguyên thứ tự context (tin mới đăng/cập nhật nhất ở đầu), ghi tên vị trí, công ty, mức lương và ngày/giờ đăng nếu context có."
        )
    else:
        prompt = chat_prompt
        display_prompt = chat_prompt
    history = list(st.session_state.messages)  # lịch sử TRƯỚC câu hỏi hiện tại
    st.session_state.messages.append({"role": "user", "content": display_prompt})
    with st.chat_message("user"):
        st.markdown(display_prompt)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Đang tìm kiếm công việc phù hợp..."):
                result = ask(prompt, history, major=major, experience=experience, location=location)
            st.markdown(result["answer"])
            render_sources(result["sources"])
            st.session_state.messages.append(
                {"role": "assistant", "content": result["answer"], "sources": result["sources"]}
            )
        except RuntimeError as exc:  # chưa chạy ingestion
            st.error(str(exc))
            st.session_state.messages.pop()
        except Exception as exc:  # noqa: BLE001  (thiếu API key, hết quota, mất mạng...)
            error_text = str(exc)
            error_upper = error_text.upper()
            if any(marker in error_upper for marker in ("504", "DEADLINE", "503", "UNAVAILABLE")):
                st.error(
                    "Gemini đang quá tải hoặc hết thời hạn; app đã thử model dự phòng nhưng API vẫn chưa trả lời. "
                    "Hãy đợi một chút rồi gửi lại câu hỏi."
                )
            else:
                st.error(f"Có lỗi khi gọi mô hình: {error_text}")
            st.session_state.messages.pop()
