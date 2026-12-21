"""
backend/core.py
---------------
Logic RAG cho IT Job Search Chatbot (LangChain LCEL):
  1. Chọn LLM / Embedding theo biến môi trường (OpenAI mặc định, đổi sang Groq/Gemini/Ollama chỉ cần sửa .env).
  2. Dựng bộ lọc metadata cho ChromaDB từ các combobox ở sidebar.
  3. History-aware retrieval: viết lại câu hỏi nối tiếp thành câu hỏi độc lập trước khi truy xuất.
  4. Trả lời CHỈ dựa trên context truy xuất được + trả về danh sách nguồn công việc.
"""
from __future__ import annotations

import os
import re
from datetime import date
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import Runnable, RunnableBranch, RunnableLambda, RunnablePassthrough

load_dotenv()

# --------------------------------------------------------------------------- #
# Cấu hình
# --------------------------------------------------------------------------- #
ALL = "Tất cả"

MAJORS = [ALL, "Backend", "Frontend", "Fullstack", "AI / Machine Learning",
          "Data Analyst / Data Engineer", "DevOps", "Mobile", "QA / Tester", "Business Analyst", "Khác"]
EXPERIENCES = [ALL, "Intern", "Fresher", "Junior (1-2 năm)", "Middle (2-4 năm)", "Senior (4+ năm)", "Không rõ"]
LOCATIONS = [ALL, "TP.HCM", "Hà Nội", "Đà Nẵng", "Remote", "Khác"]
# Narrow choices shown in the UI. Keep the full internal lists above for ingestion
# validation and for jobs already stored in ChromaDB.
CHAT_FILTER_MAJORS = [ALL, "AI / Machine Learning", "Fullstack", "Frontend", "Backend",
                      "Data Analyst / Data Engineer"]
CHAT_FILTER_LOCATIONS = [ALL, "TP.HCM", "Hà Nội"]

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()              # openai | groq | gemini | ollama
EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "gemini").lower()  # openai | gemini | ollama

CHROMA_DIR = str(Path(os.getenv("CHROMA_DIR", "chroma_db")))
# Mỗi embedding provider dùng 1 collection riêng -> đổi provider không bị lỗi lệch số chiều vector.
COLLECTION_NAME = f"it_jobs_{EMBEDDING_PROVIDER}"

TOP_K = int(os.getenv("TOP_K", "5"))
MAX_HISTORY_MESSAGES = int(os.getenv("MAX_HISTORY_MESSAGES", "10"))  # chỉ giữ N tin gần nhất để tiết kiệm token

NO_RESULT_MESSAGE = (
    "Mình không tìm thấy tin tuyển dụng nào khớp với bộ lọc hiện tại. "
    "Bạn thử chọn **Tất cả** ở một vài ô lọc (chuyên ngành, kinh nghiệm, nơi làm việc) rồi hỏi lại nhé."
)
OUT_OF_SCOPE_MESSAGE = (
    "Mình là trợ lý chuyên tìm việc CNTT nên chỉ hỗ trợ tìm tin tuyển dụng, xem yêu cầu/mức lương, "
    "CV, phỏng vấn và định hướng nghề nghiệp CNTT. Bạn muốn tìm vị trí nào, ở thành phố nào?"
)

JOB_SCOPE_HINTS = (
    "job", "viec lam", "cong viec", "tim viec", "tuyen dung", "tin tuyen", "career", "recruit",
    "salary", "muc luong", "luong", "cv", "resume", "ho so", "phong van", "interview", "ung tuyen", "apply",
    "vi tri", "position", "cong ty", "kinh nghiem", "experience", "ky nang", "skill", "yeu cau",
    "fresher", "intern", "junior", "senior", "backend", "frontend", "fullstack", "full stack",
    "data analyst", "data engineer", "machine learning", "ai ml", "software engineer", "developer",
    "tester", "devops", "remote", "dia diem", "ha noi", "tp hcm", "ho chi minh", "da nang",
)


def is_job_search_related(question: str, has_history: bool = False) -> bool:
    # Let the LLM interpret follow-ups using prior turns; use a local scope check
    # for a standalone first message so unrelated questions do not get job answers.
    if has_history:
        return True
    normalized = unicodedata.normalize("NFD", question.casefold())
    normalized = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    normalized = normalized.replace("đ", "d")
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized).strip()
    return any(hint in normalized for hint in JOB_SCOPE_HINTS)


# --------------------------------------------------------------------------- #
# Factory LLM / Embedding  (ĐỔI MODEL / NHÀ CUNG CẤP Ở ĐÂY hoặc trong file .env)
# --------------------------------------------------------------------------- #
def get_llm():
    if LLM_PROVIDER == "openai":
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(model=os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini"), temperature=0)

    if LLM_PROVIDER == "groq":  # Groq dùng chuẩn OpenAI-compatible (giống chat-bot.py của bạn)
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=os.getenv("GROQ_CHAT_MODEL", "openai/gpt-oss-20b"),
            api_key=os.getenv("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
            temperature=0,
        )

    if LLM_PROVIDER == "gemini":  # pip install langchain-google-genai
        from langchain_google_genai import ChatGoogleGenerativeAI
        primary_model = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.8-flash")
        timeout = int(os.getenv("GEMINI_REQUEST_TIMEOUT", "60"))
        primary = ChatGoogleGenerativeAI(
            model=primary_model,
            timeout=timeout,
            max_retries=1,
        )
        fallback_model = os.getenv("GEMINI_FALLBACK_CHAT_MODEL", "gemini-3.5-flash-lite").strip()
        if fallback_model and fallback_model != primary_model:
            fallback = ChatGoogleGenerativeAI(
                model=fallback_model,
                timeout=timeout,
                max_retries=1,
            )
            return primary.with_fallbacks([fallback])
        return primary

    if LLM_PROVIDER == "ollama":  # pip install langchain-ollama
        from langchain_ollama import ChatOllama
        return ChatOllama(model=os.getenv("OLLAMA_CHAT_MODEL", "llama3.1"), temperature=0)

    raise ValueError(f"LLM_PROVIDER không hợp lệ: {LLM_PROVIDER!r}")


def get_embeddings():
    if EMBEDDING_PROVIDER == "openai":
        from langchain_openai import OpenAIEmbeddings
        return OpenAIEmbeddings(model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"))

    if EMBEDDING_PROVIDER == "gemini":  # pip install langchain-google-genai
        from langchain_google_genai import GoogleGenerativeAIEmbeddings
        return GoogleGenerativeAIEmbeddings(
            model=os.getenv("GEMINI_EMBEDDING_MODEL", "models/gemini-embedding-001"),
            request_options={"timeout": int(os.getenv("GEMINI_REQUEST_TIMEOUT", "60"))},
        )

    if EMBEDDING_PROVIDER == "ollama":  # pip install langchain-ollama
        from langchain_ollama import OllamaEmbeddings
        return OllamaEmbeddings(model=os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text"))

    raise ValueError(f"EMBEDDING_PROVIDER không hợp lệ: {EMBEDDING_PROVIDER!r} (Groq không có embedding)")


# --------------------------------------------------------------------------- #
# Vector store + Metadata filter
# --------------------------------------------------------------------------- #
@lru_cache(maxsize=1)
def get_vectorstore() -> Chroma:
    vs = Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        persist_directory=CHROMA_DIR,
    )
    if vs._collection.count() == 0:
        raise RuntimeError("ChromaDB chưa có dữ liệu. Hãy chạy `python ingestion.py` trước.")
    return vs


def build_filter(major: str = ALL, experience: str = ALL, location: str = ALL) -> dict | None:
    """Chuyển lựa chọn combobox thành filter của Chroma.
    Chroma yêu cầu: 1 điều kiện -> {"k": v}; nhiều điều kiện -> {"$and": [...]}."""
    conditions = [
        {key: value}
        for key, value in (("major", major), ("experience", experience), ("location", location))
        if value and value != ALL
    ]
    if not conditions:
        return None
    return conditions[0] if len(conditions) == 1 else {"$and": conditions}


def describe_filters(major: str, experience: str, location: str) -> str:
    parts = [f"{label}: {value}" for label, value in
             (("Chuyên ngành", major), ("Kinh nghiệm", experience), ("Nơi làm việc", location)) if value != ALL]
    return "; ".join(parts) if parts else "không giới hạn"


# --------------------------------------------------------------------------- #
# Prompt
# --------------------------------------------------------------------------- #
CONTEXTUALIZE_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "Dựa vào lịch sử hội thoại và câu hỏi mới nhất của người dùng, hãy viết lại thành MỘT câu hỏi độc lập, "
     "đầy đủ ngữ cảnh (hiểu được mà không cần đọc lịch sử). Nếu câu hỏi nhắc tới 'job thứ 2', 'công ty đó', "
     "'vị trí này'... hãy thay bằng đúng TÊN VỊ TRÍ và TÊN CÔNG TY trong lịch sử. "
     "KHÔNG trả lời câu hỏi, chỉ trả về câu hỏi đã viết lại. Nếu câu hỏi đã độc lập thì giữ nguyên."),
    MessagesPlaceholder("chat_history"),
    ("human", "{input}"),
])

QA_PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "Bạn là trợ lý tư vấn việc làm CNTT tại Việt Nam. Trả lời bằng tiếng Việt, ngắn gọn, thân thiện.\n"
     "PHẠM VI: chỉ hỗ trợ tìm việc CNTT, thông tin tin tuyển dụng, kỹ năng/yêu cầu, mức lương, CV, "
     "phỏng vấn và định hướng nghề nghiệp CNTT. Nếu người dùng hỏi việc ngoài phạm vi này, hãy lịch sự "
     "nói bạn chỉ hỗ trợ các chủ đề trên và mời họ hỏi về tìm việc CNTT.\n"
     "QUY TẮC:\n"
     "- CHỈ dùng thông tin trong <context>. Tuyệt đối không bịa công ty, mức lương, yêu cầu hay đường link.\n"
     "- Nếu context không đủ để trả lời, hãy nói rõ là dữ liệu hiện chưa có thông tin đó.\n"
     "- Khi liệt kê nhiều công việc, đánh số 1., 2., 3. và ghi dạng 'Tên vị trí - Công ty - Mức lương' "
     "để người dùng có thể hỏi tiếp như 'job thứ 2'. Với câu hỏi tìm danh sách việc làm, phải liệt kê TẤT CẢ "
     "tin trong context phù hợp bộ lọc, không tự giới hạn 5 tin; giữ nguyên thứ tự context.\n"
     "- Nêu ngày/giờ đăng hoặc cập nhật nếu context có; nếu giờ không được nguồn công bố thì nói rõ, không tự đoán.\n"
     "- Bộ lọc người dùng đang chọn: {filters}\n\n"
     "<context>\n{context}\n</context>"),
    MessagesPlaceholder("chat_history"),
    ("human", "{input}"),
])


def format_docs(docs: list[Document]) -> str:
    return "\n\n---\n\n".join(f"[Job {i}]\n{d.page_content}" for i, d in enumerate(docs, 1))


# --------------------------------------------------------------------------- #
# RAG chain (LCEL)
# --------------------------------------------------------------------------- #
def _posted_sort_key(doc: Document) -> tuple[int, str]:
    """Tin có ngày đăng/cập nhật mới hơn đứng trước; ngày không rõ xếp cuối."""
    metadata = doc.metadata
    raw = str(metadata.get("posted_at") or metadata.get("posted_date") or "").strip()
    match = re.search(r"\d{4}-\d{2}-\d{2}", raw)
    if not match:
        return (0, "")
    try:
        parsed = date.fromisoformat(match.group(0)).isoformat()
    except ValueError:
        return (0, "")
    return (1, parsed)


def build_rag_chain(major: str = ALL, experience: str = ALL, location: str = ALL, k: int | None = None) -> Runnable:
    """Input : {"input": str, "chat_history": list[BaseMessage]}
    Output: {..., "standalone_question": str, "docs": list[Document], "answer": str}"""
    llm = get_llm()

    # Lấy hết ứng viên đang có trong collection để không cắt kết quả ở TOP_K=5.
    # Bộ lọc metadata bên dưới giới hạn theo các lựa chọn của người dùng.
    store = get_vectorstore()
    search_kwargs: dict[str, Any] = {"k": max(k or 0, store._collection.count())}
    metadata_filter = build_filter(major, experience, location)
    if metadata_filter:
        search_kwargs["filter"] = metadata_filter  # <- lọc metadata ngay trong Chroma, không để LLM tự lọc
    retriever = store.as_retriever(search_kwargs=search_kwargs)

    # 1) History-aware: chưa có lịch sử thì dùng nguyên câu hỏi, có thì nhờ LLM viết lại
    standalone_question = RunnableBranch(
        (lambda x: not x.get("chat_history"), RunnableLambda(lambda x: x["input"])),
        CONTEXTUALIZE_PROMPT | llm | StrOutputParser(),
    )

    # 2) Sinh câu trả lời từ context
    answer_chain = (
        RunnablePassthrough.assign(
            context=lambda x: format_docs(x["docs"]),
            filters=lambda _: describe_filters(major, experience, location),
        )
        | QA_PROMPT | llm | StrOutputParser()
    )

    # 3) Không có job nào khớp filter -> trả lời cố định, KHÔNG gọi LLM (tránh bịa)
    answer = RunnableBranch(
        (lambda x: not is_job_search_related(x["input"], bool(x.get("chat_history"))),
         RunnableLambda(lambda _: OUT_OF_SCOPE_MESSAGE)),
        (lambda x: not x["docs"] and not x.get("chat_history"),
         RunnableLambda(lambda _: NO_RESULT_MESSAGE)),
        answer_chain,
    )

    return (
        RunnablePassthrough.assign(standalone_question=standalone_question)
        .assign(docs=lambda x: sorted(
            retriever.invoke(x["standalone_question"]), key=_posted_sort_key, reverse=True
        ))
        .assign(answer=answer)
    )


# --------------------------------------------------------------------------- #
# API cho giao diện
# --------------------------------------------------------------------------- #
def to_lc_messages(history: list[dict]) -> list[BaseMessage]:
    """[{'role': 'user'|'assistant', 'content': str}] -> message của LangChain (cắt còn N tin gần nhất)."""
    messages: list[BaseMessage] = []
    for m in history[-MAX_HISTORY_MESSAGES:]:
        cls = HumanMessage if m["role"] == "user" else AIMessage
        messages.append(cls(content=m["content"]))
    return messages


def docs_to_sources(docs: list[Document]) -> list[dict]:
    seen, sources = set(), []
    for d in docs:
        meta = d.metadata
        key = meta.get("id") or meta.get("url")
        if key in seen:
            continue
        seen.add(key)
        sources.append({k: meta.get(k, "") for k in
                        ("title", "company", "salary", "url", "location", "experience", "major", "source",
                         "posted", "posted_text", "posted_date", "posted_at", "posted_precision")})
    return sources


def ask(question: str, chat_history: list[dict] | None = None,
        major: str = ALL, experience: str = ALL, location: str = ALL) -> dict:
    """Hàm duy nhất mà app.py cần gọi."""
    chain = build_rag_chain(major, experience, location)
    result = chain.invoke({"input": question, "chat_history": to_lc_messages(chat_history or [])})
    return {
        "answer": result["answer"],
        "sources": [] if result["answer"] == OUT_OF_SCOPE_MESSAGE else docs_to_sources(result["docs"]),
        "standalone_question": result["standalone_question"],
    }


