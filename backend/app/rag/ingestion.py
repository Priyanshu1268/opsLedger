from pathlib import Path
import re

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DOCUMENTS_DIR = PROJECT_ROOT / "documents"


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_into_chunks(text: str, filename: str) -> list[dict]:
    text = clean_text(text)
    sections = re.split(r"(?m)^(#{1,3}\s+.+)$", text)

    chunks = []
    current_heading = "General"

    for part in sections:
        part = part.strip()
        if not part:
            continue
        if re.match(r"^#{1,3}\s+", part):
            current_heading = re.sub(r"^#{1,3}\s+", "", part).strip()
        else:
            chunks.append({
                "document": filename,
                "section": current_heading,
                "content": part,
                "is_addendum": "addendum" in filename.lower(),
            })

    if not chunks and text:
        chunks.append({
            "document": filename,
            "section": "General",
            "content": text,
            "is_addendum": "addendum" in filename.lower(),
        })
    return chunks


def load_all_chunks() -> list[dict]:
    all_chunks = []
    if not DOCUMENTS_DIR.exists():
        return all_chunks

    for path in sorted(DOCUMENTS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        all_chunks.extend(split_into_chunks(text, path.name))
    return all_chunks


if __name__ == "__main__":
    chunks = load_all_chunks()
    print(f"Policy ingestion successful!\nTotal chunks: {len(chunks)}\n")
    for ch in chunks:
        print(f"Document: {ch['document']} | Section: {ch['section']}")
        print(f"Content: {ch['content'][:120]}...\n")