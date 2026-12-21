# Detail Project — IT Job Search Chatbot

Tài liệu này mô tả cấu trúc hiện tại của dự án, vai trò từng file, công nghệ được dùng và các nguồn tham khảo. `data/live_jobs.json` và nội dung trong `chroma_db/` được tạo khi chạy ứng dụng, nên đây là dữ liệu runtime chứ không phải mã nguồn cố định.

## 1. Dự án làm gì?

Ứng dụng Streamlit giúp tìm tin tuyển dụng CNTT tại Việt Nam. Crawler lấy tin công khai từ ITviec, TopCV và VietnamWorks; ingestion chuẩn hóa tin, tạo embedding rồi lưu vào ChromaDB. Khi người dùng hỏi, LangChain tìm các tin liên quan và Gemini tạo câu trả lời dựa trên những tin đó.

```text
ITviec / TopCV / VietnamWorks
              │ Playwright + BeautifulSoup
              ▼
       backend/live_sources/
              │ tin đã lấy
              ▼
         ingestion.py ──────► data/live_jobs.json
              │ embedding
              ▼
          ChromaDB ◄──────── backend/core.py ◄──────── app.py
                           tìm tin và gọi Gemini        giao diện
```

## 2. Cây thư mục

```text
it-job-chatbot/
├── app.py
├── ingestion.py
├── requirements.txt
├── README.md
├── Deatail Project.md
├── .env
├── .gitignore
├── .vscode/settings.json
├── backend/
│   ├── __init__.py
│   ├── core.py
│   └── live_sources/
│       ├── __init__.py
│       ├── constants.py
│       ├── utils.py
│       ├── itviec.py
│       ├── topcv.py
│       └── vietnamworks.py
├── data/live_jobs.json
├── chroma_db/
│   └── chroma.sqlite3 + vector index files
├── THIRD_PARTY_NOTICES.md
└── THIRD_PARTY_LICENSES_GOODJOBS.txt
```

`.venv/`, `__pycache__/` và file `.pyc` là môi trường/thành quả chạy Python, không phải mã nguồn ứng dụng.

## 3. Vai trò từng file

### File ở thư mục gốc

| File | Vai trò | Công nghệ / nội dung |
|---|---|---|
| `app.py` | Giao diện chat; hiển thị bộ lọc chuyên ngành, kinh nghiệm, địa điểm và nút tìm theo bộ lọc; giữ lịch sử trong phiên; hiển thị câu trả lời, link tin và ngày/giờ đăng nếu nguồn có cung cấp. | Python, Streamlit, `st.chat_input`, `st.chat_message`, `st.button`; gọi `backend.core.ask()`. |
| `ingestion.py` | Chạy crawler hoặc nhận JSON tùy chọn, chuẩn hóa các trường gồm ngày/giờ đăng, kiểm tra metadata, đổi mỗi tin thành LangChain `Document`, tạo embedding và cập nhật ChromaDB. Xóa ID cũ không còn trong lượt đồng bộ mới. | Python, LangChain `Document`, ChromaDB, Gemini Embeddings, JSON. |
| `requirements.txt` | Danh sách thư viện và khoảng phiên bản cài đặt cho dự án. | LangChain, ChromaDB, Streamlit, Gemini, Playwright, BeautifulSoup, python-dotenv. |
| `README.md` | Hướng dẫn cài đặt, cấu hình, đồng bộ tin và khởi chạy app. | Markdown. |
| `Deatail Project.md` | Tài liệu này: giải thích cấu trúc, công nghệ và nguồn tham khảo. | Markdown. |
| `.env` | Cấu hình riêng của máy: API key, provider, model, đường dẫn Chroma và tham số RAG. Không đưa nội dung bí mật vào tài liệu hoặc Git. | Biến môi trường được nạp bởi `python-dotenv`. |
| `.gitignore` | Ngăn Git lưu `.env`, `.venv`, `chroma_db`, dữ liệu crawl runtime, cache Python và file `.pyc`. | Quy tắc ignore của Git. |
| `.vscode/settings.json` | Chọn Python environment manager mặc định trong VS Code. | Cấu hình IDE, không ảnh hưởng logic ứng dụng. |

### Backend RAG

| File | Vai trò | Công nghệ / nội dung |
|---|---|---|
| `backend/__init__.py` | Đánh dấu `backend` là package Python để import module con. | Python package. |
| `backend/core.py` | Chứa logic chính: chọn LLM/embedding theo `.env`, thử lại lời gọi Gemini và dùng model chat dự phòng nếu model chính thất bại, giới hạn câu hỏi vào hỗ trợ nghề nghiệp CNTT, tạo Chroma vector store, áp dụng metadata filter, xây prompt, tìm job và trả lời có nguồn. | LangChain LCEL, Gemini qua `langchain-google-genai`, ChromaDB, `python-dotenv`. |

### Bộ crawler `backend/live_sources/`

| File | Vai trò | Công nghệ / nội dung |
|---|---|---|
| `backend/live_sources/__init__.py` | Chọn và chạy crawler song song; loại trùng theo URL, lọc kết quả không nhắc từ khóa, gán ID ổn định. | Python `concurrent.futures`, `hashlib`, chuẩn hóa Unicode. |
| `backend/live_sources/constants.py` | User-Agent, ngôn ngữ trình duyệt, cờ chạy Chromium và số ngày tin được coi là gần đây. | Cấu hình Playwright. |
| `backend/live_sources/utils.py` | Làm sạch HTML, chuẩn hóa khoảng trắng, xử lý ngày và cắt độ dài mô tả. | BeautifulSoup, `html`, `datetime`, regex. |
| `backend/live_sources/itviec.py` | Tạo trang tìm kiếm ITviec, đọc danh sách job và trường tin công khai. | Playwright/Chromium và BeautifulSoup. |
| `backend/live_sources/topcv.py` | Tạo trang tìm kiếm TopCV và phân tích job cards/tin công khai. | Playwright/Chromium và BeautifulSoup. |
| `backend/live_sources/vietnamworks.py` | Tạo trang tìm kiếm VietnamWorks theo từ khóa/địa điểm và phân tích kết quả công khai. | Playwright/Chromium và BeautifulSoup. |

Các crawler dựa trên adapter từ dự án Good Jobs mã nguồn mở. Ghi công và giấy phép MIT được giữ trong `THIRD_PARTY_NOTICES.md` và `THIRD_PARTY_LICENSES_GOODJOBS.txt`. Crawler truy cập trang tin công khai; cấu trúc website thay đổi có thể khiến crawler cần cập nhật.

### Dữ liệu và file runtime

| Đường dẫn | Vai trò |
|---|---|
| `data/live_jobs.json` | Bản JSON tin vừa crawl, gồm thông tin đăng/cập nhật mà trang nguồn công khai được. Nếu trang chỉ ghi tương đối, ngày được đánh dấu ước tính; giờ không được tự tạo. Được `.gitignore` bỏ qua. |
| `chroma_db/chroma.sqlite3` | Metadata, collection và thông tin quản lý của ChromaDB. |
| `chroma_db/<UUID>/` | Segment chỉ mục vector HNSW; file `.bin` là dữ liệu nội bộ phục vụ tìm kiếm gần đúng, không phải mỗi file tương ứng với một tin. ChromaDB tự quản lý chúng. |
| `.venv/` | Thư viện Python cài riêng cho dự án. |
| `__pycache__/`, `*.pyc` | Bytecode cache Python tự tạo khi import/chạy module. |

### Ghi công bên thứ ba

| File | Vai trò |
|---|---|
| `THIRD_PARTY_NOTICES.md` | Nêu crawler adapter dựa trên Good Jobs, giấy phép và giới hạn truy cập. |
| `THIRD_PARTY_LICENSES_GOODJOBS.txt` | Bản thông báo giấy phép MIT được giữ lại từ nguồn crawler. |

## 4. Công nghệ chính

| Thành phần | Công nghệ | Dùng ở đâu |
|---|---|---|
| Ngôn ngữ | Python 3.10+ | Backend, ingestion và giao diện. |
| Giao diện | Streamlit | Chat, sidebar filters, lịch sử và nguồn. |
| Điều phối LLM/RAG | LangChain LCEL | Prompt, retriever, chain và parser trong `backend/core.py`. |
| Mô hình trò chuyện | Google Gemini qua `langchain-google-genai` | Trả lời dựa trên context được truy xuất. |
| Embedding | Google Gemini Embeddings | Biến nội dung tin và câu hỏi thành vector. Đổi model/provider cần nạp lại dữ liệu để vector tương thích. |
| Vector store | ChromaDB | Lưu embedding/metadata và tìm job gần nghĩa. |
| Thu thập trang | Playwright Chromium | Mở trang tìm kiếm có nội dung render bằng JavaScript. |
| Phân tích HTML | BeautifulSoup 4 | Đọc job card/HTML và lấy text. |
| Cấu hình | `.env` + python-dotenv | Đọc API key và tham số runtime. |
| Dữ liệu trao đổi | JSON | Lưu tin crawl hoặc nhận file JSON tùy chọn. |

## 5. Luồng dữ liệu

1. `python ingestion.py` lần lượt gọi `fetch_jobs()` trong `backend/live_sources/__init__.py` với 7 từ khóa mặc định: AI engineer, machine learning, fullstack developer, frontend developer, backend developer, software engineer và data analyst. Mỗi từ khóa lấy tối đa 10 tin mỗi nguồn, trong 30 ngày gần nhất. Có thể dùng `--query` để chỉ chạy một từ khóa.
2. Adapter mở trang tìm kiếm, lấy tiêu đề/công ty/địa điểm/lương/link và mô tả nếu nguồn công khai trường đó.
3. Crawler loại URL trùng; `ingestion.py` tiếp tục gộp theo URL và chỉ giữ các nhóm AI/ML, Fullstack, Frontend, Backend và Data Analyst/Data Engineer. Số lượng phụ thuộc tin đang công khai và khả năng truy cập từng nguồn, nên giới hạn tối đa không đảm bảo số tin thực tế. Sau đó ingestion ánh xạ chuyên ngành, kinh nghiệm, địa điểm về giá trị sidebar.
4. Mỗi tin thành một LangChain `Document`; Gemini Embeddings tạo vector; ChromaDB lưu document cùng metadata.
5. `app.py` gọi `ask()` trong `backend/core.py`. Chroma lọc metadata theo sidebar rồi truy xuất tin gần nghĩa.
6. Gemini soạn câu trả lời theo context. App hiển thị link nguồn để người dùng mở tin gốc.

## 6. Tài liệu và nguồn tham khảo

### Mã crawler và nguồn tuyển dụng

- [Good Jobs — repository crawler mã nguồn mở](https://github.com/vnk8071/goodjobs): nguồn tham khảo/adapters cho ITviec, TopCV và VietnamWorks; giấy phép MIT.
- [ITviec](https://itviec.com/): nguồn tin tuyển dụng IT.
- [TopCV](https://www.topcv.vn/): nguồn tin tuyển dụng tại Việt Nam.
- [VietnamWorks](https://www.vietnamworks.com/): nguồn tin tuyển dụng tại Việt Nam.

### Tài liệu công nghệ

- [LangChain Python — vector stores](https://docs.langchain.com/oss/python/integrations/vectorstores): tích hợp vector stores, thêm và tìm documents.
- [Streamlit — Chat elements](https://docs.streamlit.io/develop/api-reference/chat): `st.chat_input` và `st.chat_message`.
- [Chroma Cookbook — Storage Layout](https://cookbook.chromadb.dev/core/storage-layout/): SQLite, thư mục UUID và file HNSW như `data_level0.bin`, `link_lists.bin`.
- [Google Cloud — Gemini Embedding 2](https://docs.cloud.google.com/gemini/platform/models/gemini/embedding-2): tài liệu embedding Google.
- [Playwright Python](https://playwright.dev/python/docs/intro): tự động hóa Chromium và cài browser binary.
- [Beautiful Soup documentation](https://www.crummy.com/software/BeautifulSoup/bs4/doc/): phân tích HTML/XML bằng Python.
- [python-dotenv](https://github.com/theskumar/python-dotenv): nạp biến môi trường từ `.env`.

