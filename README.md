# 💼 IT Job Search Chatbot

Chatbot tìm việc CNTT tại Việt Nam — **LangChain + RAG + ChromaDB + Streamlit**.

- Lọc theo **chuyên ngành / kinh nghiệm / nơi làm việc** bằng *metadata filter* của ChromaDB (không để LLM tự lọc → hạn chế bịa thông tin).
- Sidebar giữ các nhóm chính **AI/ML, Fullstack, Frontend, Backend, DA** và địa điểm **TP.HCM/Hà Nội**; nút **Tìm theo bộ lọc** tự gửi câu hỏi theo lựa chọn, không cần nhập prompt.
- Câu hỏi ngoài phạm vi tìm việc CNTT nhận được lời nhắc ngắn về những chủ đề chatbot hỗ trợ; các câu hỏi tiếp nối được diễn giải cùng lịch sử chat.
- **History-aware retrieval**: hiểu câu hỏi nối tiếp như *"Job thứ 2 yêu cầu kỹ năng gì?"*.
- Câu trả lời về tin tuyển dụng kèm **Nguồn công việc tham khảo** (vị trí, công ty, lương, link); câu hỏi ngoài phạm vi tìm việc CNTT chỉ nhận lời nhắc ngắn, không hiện nguồn.

## 📁 Cấu trúc

```text
it-job-chatbot/
├── data/live_jobs.json   # tin tuyển dụng đã đồng bộ
├── backend/core.py       # RAG chain, metadata filter, chat history, factory LLM/Embedding
├── ingestion.py          # JSON -> Document + metadata -> ChromaDB
├── app.py                # Giao diện Streamlit
├── requirements.txt

```

## ⚙️ Cài đặt

> Python 3.10+.

### Windows PowerShell (khuyến nghị)

```bash
python -m venv .venv.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Nếu PowerShell chặn kích hoạt môi trường, chạy `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` một lần rồi mở lại PowerShell


### Cấu hình Gemini

Trong thư mục dự án, cấu hình `.env` với khóa Google AI Studio và các biến provider. `.env` hiện tại của bạn đã có khóa cùng `LLM_PROVIDER=gemini` và `EMBEDDING_PROVIDER=gemini`, nên không cần dán lại khóa. Không chia sẻ hoặc commit `.env`.

`LLM_PROVIDER` chọn Gemini cho phần trò chuyện; `EMBEDDING_PROVIDER` chọn Gemini để biến tin tuyển dụng và câu hỏi thành vector tìm kiếm. Model được chọn trong `.env` qua `GEMINI_CHAT_MODEL` và `GEMINI_EMBEDDING_MODEL`. Khi model chat chính quá tải, app thử `GEMINI_FALLBACK_CHAT_MODEL` (mặc định `gemini-3.5-flash-lite`); đặt biến này thành rỗng để tắt fallback.
HH
## ▶️ Chạy

```bash
# Bước 1: cài Chromium cho crawler (chạy một lần trong .venv)
python -m playwright install chromium

# Bước 2: lấy tin thật từ ITviec, TopCV, VietnamWorks và nạp vào ChromaDB
python ingestion.py

# Bước 3: mở giao diện Streamlit
streamlit run app.py
```

Mặc định crawler tìm lần lượt 7 từ khóa thuộc các nhóm CNTT chính (AI/ML, fullstack, frontend, backend, software engineer, data analyst), tại TP.HCM, tối đa 10 tin cho mỗi nguồn ở mỗi từ khóa. Kết quả được gộp theo URL, lọc còn AI/ML, Fullstack, Frontend, Backend và Data Analyst/Data Engineer, rồi ghi vào `data/live_jobs.json` và ChromaDB. Mỗi nguồn chỉ trả được tin công khai mà trang hiện có; số lượng thực tế có thể thấp hơn giới hạn. Crawler hiện chỉ nhận tin trong 30 ngày gần nhất.

Có thể đổi truy vấn và thành phố; khi truyền `--query` chỉ truy vấn từ khóa đó:

```powershell
python ingestion.py --query "AI Engineer" --location "Hà Nội" --limit 15
```

Muốn chỉ lấy từ một số trang:

```powershell
python ingestion.py --query "Data Analyst" --location "TP.HCM" --sources ITviec TopCV
```

Crawler lưu kết quả thực vào `data/live_jobs.json` (file này bị bỏ qua bởi Git) rồi cập nhật collection `it_jobs_gemini`. Mỗi lượt đồng bộ sẽ cập nhật các tin còn tồn tại và xóa ID đã hết khỏi bộ dữ liệu mới. App hiển thị ngày/giờ đăng nếu nguồn cung cấp; nếu nguồn chỉ ghi tương đối, app ghi rõ ngày ước tính và giờ không được công bố. Tin giữ link về trang tuyển dụng gốc; mô tả, lương hoặc thông tin nào nguồn không công khai sẽ được ghi là chưa công bố, không tự bịa.

Các trang có thể đổi giao diện hoặc từ chối truy cập; khi đó crawler sẽ báo nguồn nào không lấy được tin và giữ collection hiện có nếu không thu được tin nào.

`chroma_db/` là kho dữ liệu cục bộ do ChromaDB tự quản lý. `chroma.sqlite3` lưu collection và metadata; các thư mục UUID chứa chỉ mục tìm kiếm vector HNSW với file nhị phân như `data_level0.bin` và `link_lists.bin`. Đây là dữ liệu vector đã mã hóa để tìm kiếm gần đúng, không phải file hỏng hay một bản copy của từng job. Đừng sửa/xóa các file đó thủ công khi app đang chạy. Ingestion cập nhật collection hiện có bằng dữ liệu vừa tải.

## 💬 Câu hỏi thử

1. `Có job Data Analyst nào phù hợp cho sinh viên không?` (chọn Kinh nghiệm = Intern)
2. `Job thứ 2 yêu cầu kỹ năng gì?` → kiểm tra history-aware retriever
3. `Công ty đó có quyền lợi gì?`
4. Chọn `DevOps` + `Đà Nẵng` → bot báo không có job, **không gọi LLM** nên không bịa.

## 🔁 Đổi nhà cung cấp mô hình

Chỉ cần sửa `.env` (code nằm ở `get_llm()` và `get_embeddings()` trong `backend/core.py`):

| Muốn dùng | Cài thêm | Sửa `.env` |
|---|---|---|
| **Google Gemini** | đã có trong `requirements.txt` | `LLM_PROVIDER=gemini`, `EMBEDDING_PROVIDER=gemini`, `GOOGLE_API_KEY=...` |
| **Ollama** (local) | `pip install langchain-ollama` + `ollama pull llama3.1` + `ollama pull nomic-embed-text` | `LLM_PROVIDER=ollama`, `EMBEDDING_PROVIDER=ollama` |
| **Groq** (như `chat-bot.py`) | không cần | `LLM_PROVIDER=groq`, `GROQ_API_KEY=...` (Groq không có embedding → giữ `EMBEDDING_PROVIDER` là openai/gemini/ollama) |

⚠️ **Sau khi đổi `EMBEDDING_PROVIDER` phải chạy lại `python ingestion.py`.** Mỗi provider dùng một collection riêng (`it_jobs_<provider>`) nên không bị lỗi lệch số chiều vector.

## 🗂️ Thêm / thay dữ liệu

`ingestion.py` mặc định lấy tin công khai thật từ ba nguồn và chuẩn hóa metadata cho bộ lọc
## 🧠 Cách hoạt động

```text
Câu hỏi + chat_history
   └─> [nếu có lịch sử] LLM viết lại thành câu hỏi độc lập
         └─> Chroma retriever (k=5, filter = major/experience/location)
               ├─ không có job nào  -> trả lời cố định, không gọi LLM
               └─ có job -> LLM trả lời CHỈ dựa trên context -> hiển thị + nguồn
```

Tinh chỉnh nhanh trong `.env`: `TOP_K` (số job truy xuất), `MAX_HISTORY_MESSAGES` (số tin gần nhất gửi cho LLM, giúp tiết kiệm token).

