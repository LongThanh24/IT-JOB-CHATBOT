"""
ingestion.py
------------
Lấy tin tuyển dụng thật từ các nguồn công khai (hoặc --file JSON tùy chọn),
tạo embedding và cập nhật ChromaDB cục bộ.
"""
import argparse
import json
import re
import sys
from pathlib import Path
from langchain_chroma import Chroma
from langchain_core.documents import Document

from backend.core import (CHROMA_DIR, COLLECTION_NAME, EXPERIENCES, LOCATIONS, MAJORS,
                          CHAT_FILTER_MAJORS, EMBEDDING_PROVIDER, get_embeddings)
from backend.live_sources import fetch_jobs

REQUIRED_FIELDS = ["id", "title", "company", "major", "experience", "location", "salary", "url"]
DEFAULT_IT_QUERIES = [
    "AI engineer",
    "machine learning",
    "fullstack developer",
    "frontend developer",
    "backend developer",
    "software engineer",
    "data analyst",
]


def job_to_document(job: dict) -> Document:
    """Mỗi tin tuyển dụng = 1 Document (đủ ngắn nên không cần chia chunk, giữ nguyên metadata)."""
    page_content = "\n".join([
        f"Vị trí: {job['title']}",
        f"Công ty: {job['company']}",
        f"Chuyên ngành: {job['major']}",
        f"Cấp bậc: {job['experience']}",
        f"Địa điểm: {job['location']}",
        f"Mức lương: {job['salary']}",
        f"Ngày/giờ đăng hoặc cập nhật: {job.get('posted_at') or job.get('posted_date') or job.get('posted') or 'nguồn không cung cấp'}",
        f"Kỹ năng: {', '.join(job.get('skills', []))}",
        f"Mô tả công việc: {job.get('description', '')}",
        "Yêu cầu:\n" + "\n".join(f"- {r}" for r in job.get("requirements", [])),
        "Quyền lợi:\n" + "\n".join(f"- {b}" for b in job.get("benefits", [])),
    ])
    metadata = {  # Chroma chỉ nhận str / int / float / bool
        "id": job["id"],
        "title": job["title"],
        "company": job["company"],
        "major": job["major"],
        "experience": job["experience"],
        "location": job["location"],
        "salary": job["salary"],
        "url": job["url"],
        "source": job.get("source", ""),
        "posted": job.get("posted", ""),
        "posted_text": job.get("posted_text", ""),
        "posted_date": job.get("posted_date", ""),
        "posted_at": job.get("posted_at", ""),
        "posted_precision": job.get("posted_precision", "unknown"),
    }
    return Document(page_content=page_content, metadata=metadata)


def validate(job: dict) -> None:
    missing = [f for f in REQUIRED_FIELDS if not job.get(f)]
    if missing:
        raise ValueError(f"{job.get('id', '?')}: thiếu trường {missing}")
    # Giá trị metadata phải KHỚP CHÍNH XÁC với combobox, nếu không filter sẽ không bao giờ trúng.
    for field, allowed in (("major", MAJORS), ("experience", EXPERIENCES), ("location", LOCATIONS)):
        if job[field] not in allowed[1:]:
            raise ValueError(f"{job['id']}: {field}={job[field]!r} không thuộc {allowed[1:]}")


def normalize_live_job(job: dict, default_location: str) -> dict:
    title = str(job.get("title", "")).strip()
    description = str(job.get("description", "")).strip()
    posted = str(job.get("posted") or "").strip()
    posted_text = str(job.get("posted_text") or posted).strip()
    posted_date = str(job.get("posted_date") or "").strip()
    posted_at = str(job.get("posted_at") or "").strip()
    text = f"{title} {description}".lower()
    if re.search(r"\b(ai|ml|machine learning|deep learning|computer vision|nlp)\b", text):
        major = "AI / Machine Learning"
    elif re.search(r"data analyst|data engineer|data scientist|data consultant|data analysis|analytics engineer", text):
        major = "Data Analyst / Data Engineer"
    elif re.search(r"devops|site reliability|\bsre\b|cloud engineer", text):
        major = "DevOps"
    elif re.search(r"qa|quality assurance|tester|test engineer", text):
        major = "QA / Tester"
    elif re.search(r"business analyst|\bba\b", text):
        major = "Business Analyst"
    elif re.search(r"mobile|android|ios|flutter|react native", text):
        major = "Mobile"
    elif "fullstack" in text or "full-stack" in text:
        major = "Fullstack"
    elif re.search(r"frontend|front-end|react developer|vue developer|angular developer", text):
        major = "Frontend"
    elif re.search(r"backend|back-end|software engineer|software developer|\bjava developer\b", text):
        major = "Backend"
    else:
        major = "Khác"

    if re.search(r"intern|internship|thực tập", text):
        experience = "Intern"
    elif re.search(r"fresher|graduate|entry.level|new grad", text):
        experience = "Fresher"
    elif re.search(r"senior|lead|principal|staff engineer", text):
        experience = "Senior (4+ năm)"
    elif re.search(r"junior|\bmid\b|middle", text):
        experience = "Junior (1-2 năm)" if re.search(r"junior|\b1\s*[-–]\s*2\b", text) else "Middle (2-4 năm)"
    else:
        experience = "Không rõ"

    raw_location = str(job.get("location") or default_location).lower()
    if "remote" in raw_location:
        location = "Remote"
    elif re.search(r"ho chi minh|hồ chí minh|hcm|tp\.hcm", raw_location):
        location = "TP.HCM"
    elif re.search(r"ha noi|hà nội|hanoi", raw_location):
        location = "Hà Nội"
    elif re.search(r"da nang|đà nẵng|danang", raw_location):
        location = "Đà Nẵng"
    elif default_location in LOCATIONS:
        location = default_location
    else:
        location = "Khác"

    return {
        "id": job["id"],
        "title": title,
        "company": job.get("company") or "Chưa công bố",
        "major": major,
        "experience": experience,
        "location": location,
        "salary": job.get("salary") or "Chưa công bố",
        "url": job["url"],
        "source": job.get("source") or "Nguồn công khai",
        "skills": job.get("skills") or [],
        "description": description,
        "requirements": [],
        "benefits": [],
        "posted": posted,
        "posted_text": posted_text,
        "posted_date": posted_date or (posted_at[:10] if posted_at else ""),
        "posted_at": posted_at,
        "posted_precision": job.get("posted_precision") or
                            ("datetime" if "T" in posted_at else
                             ("date" if posted_at else ("relative" if posted else "unknown"))),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="Nạp JSON theo schema dự án thay vì crawl tin mới")
    parser.add_argument("--query", help="Chỉ tìm một từ khóa cụ thể; mặc định tìm theo các nhóm IT chính")
    parser.add_argument("--location", default="TP.HCM", help="TP.HCM, Hà Nội hoặc Đà Nẵng")
    parser.add_argument("--limit", type=int, default=10, help="Số tin tối đa mỗi nguồn")
    parser.add_argument("--sources", nargs="+", choices=["ITviec", "TopCV", "VietnamWorks"],
                        default=["ITviec", "TopCV", "VietnamWorks"])
    args = parser.parse_args()

    if args.file:
        source_file = args.file
        jobs = json.loads(Path(source_file).read_text(encoding="utf-8"))
    else:
        queries = [args.query] if args.query else DEFAULT_IT_QUERIES
        raw_by_url: dict[str, dict] = {}
        for query in queries:
            print(f"Đang lấy tin thật: {query} | {args.location} | {', '.join(args.sources)}")
            for job in fetch_jobs(query, args.location, per_source=args.limit, sources=args.sources):
                raw_by_url[job["url"]] = job
        raw_jobs = list(raw_by_url.values())
        if not raw_jobs:
            raise RuntimeError("Không lấy được tin công khai từ các nguồn đã chọn. Chưa thay đổi ChromaDB.")
        jobs = [normalize_live_job(job, args.location) for job in raw_jobs]
        allowed_majors = set(CHAT_FILTER_MAJORS[1:])
        jobs = [job for job in jobs if job["major"] in allowed_majors]
        if not jobs:
            raise RuntimeError(
                "Crawler có kết quả nhưng không có tin thuộc AI/ML, Fullstack, Frontend, Backend hoặc Data Analyst. "
                "ChromaDB hiện tại được giữ nguyên."
            )
        source_file = "data/live_jobs.json"
        Path(source_file).write_text(json.dumps(jobs, ensure_ascii=False, indent=2), encoding="utf-8")

    for job in jobs:
        validate(job)
    docs = [job_to_document(j) for j in jobs]
    print(f"Đã chuẩn hóa {len(docs)} tin tuyển dụng từ {source_file}")

    store = Chroma(collection_name=COLLECTION_NAME, embedding_function=get_embeddings(),
                   persist_directory=CHROMA_DIR)
    # Upsert current listings into the existing collection, then remove expired listings.
    # Chroma manages the HNSW segment lifecycle; do not delete/recreate the collection here.
    existing_ids = set(store.get(include=["metadatas"])["ids"])
    current_ids = {d.metadata["id"] for d in docs}
    store.add_documents(docs, ids=[d.metadata["id"] for d in docs])
    stale_ids = existing_ids - current_ids
    if stale_ids:
        store.delete(ids=list(stale_ids))
    print(f"Đã lưu vào ChromaDB: {CHROMA_DIR} / collection '{COLLECTION_NAME}' (embedding: {EMBEDDING_PROVIDER})")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        sys.exit(f"Lỗi ingestion: {exc}")
