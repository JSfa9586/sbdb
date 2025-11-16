"""
하이브리드 문서 청킹 스크립트
- 조항 경계 기반 분할 (제XX조, Article XX 패턴)
- 300자 오버랩으로 문맥 보존
- 토큰 제한 우선 (OpenAI 8192 제한 고려)
- 메타데이터 자동 추가

Usage:
    python chunk_document.py input.pdf --max-tokens 7500
    python chunk_document.py input.txt --max-tokens 7500 --article-pattern "제\d+조"
"""

import sys
import os
import re
import argparse
from typing import List, Dict, Tuple, Optional

# PDF 지원 (우선순위: pymupdf > pdfplumber)
PDF_SUPPORT = False
PDF_LIBRARY = None

try:
    import fitz  # PyMuPDF
    PDF_SUPPORT = True
    PDF_LIBRARY = "pymupdf"
except ImportError:
    try:
        import pdfplumber
        PDF_SUPPORT = True
        PDF_LIBRARY = "pdfplumber"
    except ImportError:
        pass


def extract_text_from_file(file_path: str) -> str:
    """파일에서 텍스트 추출 (PDF, TXT 지원)"""
    _, ext = os.path.splitext(file_path)
    ext = ext.lower()

    if ext == '.pdf':
        if not PDF_SUPPORT:
            raise ImportError("PDF 지원을 위해 pymupdf 또는 pdfplumber를 설치하세요: pip install pymupdf")

        if PDF_LIBRARY == "pymupdf":
            # PyMuPDF 사용 (띄어쓰기 인식 우수, 성능 최고)
            import fitz
            doc = fitz.open(file_path)
            full_text = ""
            for page in doc:
                full_text += page.get_text() + "\n"
            doc.close()
            return full_text
        elif PDF_LIBRARY == "pdfplumber":
            # pdfplumber 사용 (fallback - 띄어쓰기 인식 우수)
            import pdfplumber
            full_text = ""
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        full_text += page_text + "\n"
            return full_text

    elif ext in ['.txt', '.md']:
        with open(file_path, 'r', encoding='utf-8') as f:
            return f.read()

    else:
        raise ValueError(f"지원하지 않는 파일 형식: {ext}. PDF, TXT, MD만 지원합니다.")


def find_article_boundaries(text: str, pattern: str = r'제\d+조') -> List[Dict]:
    """조항 경계 찾기"""
    articles = []

    for match in re.finditer(pattern, text):
        article_num = match.group()
        articles.append({
            "number": article_num,
            "position": match.start()
        })

    return articles


def split_text_with_hybrid_chunking(
    text: str,
    max_tokens: int = 7500,
    overlap_size: int = 300,
    article_pattern: str = r'제\d+조',
    section_name: str = "Document"
) -> List[Dict]:
    """
    하이브리드 청킹 전략:
    1. 조항 경계에서만 분할
    2. 각 Part 끝에 다음 Part 시작 오버랩
    3. 메타데이터에 조항 범위 저장
    """
    max_chars = int(max_tokens / 1.3)  # 한글 토큰 비율 고려

    # 조항 경계 찾기
    articles = find_article_boundaries(text, article_pattern)

    chunks = []
    current_pos = 0
    part_num = 1

    while current_pos < len(text):
        # 기본 끝 위치
        end = min(current_pos + max_chars, len(text))

        # 조항 경계에서 자르기 (우선순위 1)
        best_cut = end
        cut_article = None

        if articles and end < len(text):
            for article in articles:
                if article["position"] > current_pos and article["position"] <= end:
                    best_cut = article["position"]
                    cut_article = article
                elif article["position"] > end:
                    if article["position"] <= current_pos + max_chars + 500:
                        best_cut = article["position"]
                        cut_article = article
                    break

        # 조항을 못 찾으면 문장 경계에서 자르기 (우선순위 2)
        if best_cut == end and end < len(text):
            for i in range(end, max(end - 300, current_pos), -1):
                if text[i] in ['\n', '.', '다', '음', ')', '}', '!', '?']:
                    best_cut = i + 1
                    break

        # 청크 텍스트 추출
        chunk_text = text[current_pos:best_cut]

        # 오버랩 추가 (마지막 청크가 아닌 경우)
        overlap_text = ""
        if best_cut < len(text):
            overlap_end = min(best_cut + overlap_size, len(text))
            overlap_text = text[best_cut:overlap_end]
            full_text = chunk_text + "\n\n[========== 다음 내용 계속... ==========]\n\n" + overlap_text
        else:
            full_text = chunk_text

        chunk_tokens = int(len(full_text) * 1.3)

        # 시작/끝 조항 찾기
        start_article = None
        end_article = None

        for article in articles:
            if article["position"] >= current_pos and article["position"] < best_cut:
                if start_article is None:
                    start_article = article["number"]
                end_article = article["number"]

        chunks.append({
            "text": full_text,
            "tokens": chunk_tokens,
            "chars": len(full_text),
            "metadata": {
                "section_name": section_name,
                "part_number": part_num,
                "start_article": start_article,
                "end_article": end_article,
                "has_overlap": best_cut < len(text)
            }
        })

        current_pos = best_cut
        part_num += 1

    # 총 Part 수를 각 청크의 메타데이터에 추가
    total_parts = len(chunks)
    for chunk in chunks:
        chunk["metadata"]["total_parts"] = total_parts
        chunk["metadata"]["part_info"] = f"{chunk['metadata']['part_number']}/{total_parts}"

    return chunks


def save_chunks_to_files(
    chunks: List[Dict],
    output_dir: str,
    base_filename: str,
    section_name: str = "Document"
):
    """청크를 개별 파일로 저장"""
    os.makedirs(output_dir, exist_ok=True)

    for i, chunk in enumerate(chunks, 1):
        meta = chunk['metadata']

        # 파일명 생성
        if meta.get('part_info'):
            part_info = meta['part_info'].replace('/', 'of')
            filename = f"{base_filename}_part{part_info}.txt"
        else:
            filename = f"{base_filename}_chunk{i}.txt"

        filepath = os.path.join(output_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            # 메타데이터 헤더
            f.write(f"# [메타데이터]\n")
            f.write(f"# 섹션: {meta.get('section_name', 'N/A')}\n")
            f.write(f"# Part: {meta.get('part_info', 'N/A')}\n")
            if meta.get('start_article') and meta.get('end_article'):
                f.write(f"# 조항 범위: {meta['start_article']} ~ {meta['end_article']}\n")
            if meta.get('has_overlap'):
                f.write(f"# 오버랩: 다음 Part와 300자 겹침\n")
            f.write(f"# 문자 수: {chunk['chars']:,} 자\n")
            f.write(f"# 토큰 수: {chunk['tokens']:,} 토큰\n")
            f.write(f"# {'=' * 70}\n\n")

            # 본문
            f.write(chunk['text'])

        print(f"✅ 저장: {filename} ({chunk['chars']}자, {chunk['tokens']}토큰)")


def main():
    parser = argparse.ArgumentParser(
        description="하이브리드 문서 청킹 - 조항 경계 분할 + 오버랩"
    )
    parser.add_argument(
        "input_file",
        help="입력 파일 (PDF, TXT, MD)"
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=7500,
        help="최대 토큰 수 (기본: 7500)"
    )
    parser.add_argument(
        "--overlap",
        type=int,
        default=300,
        help="오버랩 크기 (기본: 300자)"
    )
    parser.add_argument(
        "--article-pattern",
        default=r'제\d+조',
        help="조항 패턴 정규식 (기본: 제\\d+조)"
    )
    parser.add_argument(
        "--section-name",
        default="Document",
        help="섹션 이름 (기본: Document)"
    )
    parser.add_argument(
        "--output-dir",
        default=".",
        help="출력 디렉토리 (기본: 현재 디렉토리)"
    )

    args = parser.parse_args()

    # 입력 파일 확인
    if not os.path.exists(args.input_file):
        print(f"❌ 파일을 찾을 수 없습니다: {args.input_file}")
        sys.exit(1)

    # 텍스트 추출
    print("=" * 80)
    print("하이브리드 문서 청킹")
    print("=" * 80)
    print(f"\n📄 입력 파일: {args.input_file}")
    print(f"⚙️  최대 토큰: {args.max_tokens}")
    print(f"🔗 오버랩: {args.overlap}자")
    print(f"📋 조항 패턴: {args.article_pattern}")

    print("\n1️⃣  텍스트 추출 중...")
    text = extract_text_from_file(args.input_file)
    print(f"   전체 문자 수: {len(text):,} 자")
    print(f"   예상 토큰 수: {int(len(text) * 1.3):,} 토큰")

    # 청킹
    print("\n2️⃣  청킹 중...")
    chunks = split_text_with_hybrid_chunking(
        text=text,
        max_tokens=args.max_tokens,
        overlap_size=args.overlap,
        article_pattern=args.article_pattern,
        section_name=args.section_name
    )
    print(f"   생성된 청크: {len(chunks)}개")

    # 결과 출력
    print("\n" + "=" * 80)
    print("청크 분할 결과")
    print("=" * 80)

    for i, chunk in enumerate(chunks, 1):
        meta = chunk['metadata']
        print(f"\n📦 Chunk {i}:")
        print(f"   Part: {meta.get('part_info', 'N/A')}")
        print(f"   문자 수: {chunk['chars']:,} 자")
        print(f"   토큰 수: {chunk['tokens']:,} 토큰")

        if meta.get('start_article') and meta.get('end_article'):
            print(f"   📋 조항: {meta['start_article']} ~ {meta['end_article']}")
        if meta.get('has_overlap'):
            print(f"   🔗 오버랩: 있음")

    # 파일 저장
    print("\n3️⃣  파일 저장 중...")
    base_filename = os.path.splitext(os.path.basename(args.input_file))[0]
    save_chunks_to_files(
        chunks=chunks,
        output_dir=args.output_dir,
        base_filename=base_filename,
        section_name=args.section_name
    )

    print("\n" + "=" * 80)
    print("✅ 완료!")
    print("=" * 80)


if __name__ == "__main__":
    main()
