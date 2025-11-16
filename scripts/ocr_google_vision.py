"""Google Cloud Vision API (API Key 방식)를 사용하여 PDF를 텍스트로 변환 후 sbdb 저장"""
import subprocess
import sys
import os
import base64
import requests
from pathlib import Path
from dotenv import load_dotenv

# .env 파일 로드
env_path = Path(__file__).parent.parent / "config" / ".env"
load_dotenv(env_path)

def check_dependencies():
    """필요한 패키지 확인"""
    try:
        import fitz  # PyMuPDF
        from PIL import Image
        import io
        return True
    except ImportError as e:
        print(f"\n필요한 패키지가 설치되지 않았습니다: {e}")
        print("\n다음 명령어로 설치해주세요:")
        print("pip install pymupdf pillow")
        return False

def image_to_base64(image):
    """PIL Image를 base64로 인코딩"""
    import io
    buffered = io.BytesIO()
    image.save(buffered, format="PNG")
    return base64.b64encode(buffered.getvalue()).decode('utf-8')

def ocr_pdf_with_google_vision(pdf_path, api_key):
    """Google Cloud Vision API를 사용하여 PDF OCR 처리"""
    try:
        import fitz  # PyMuPDF
        from PIL import Image

        print(f"\n{'='*60}")
        print(f"Google Cloud Vision OCR 처리 중: {os.path.basename(pdf_path)}")
        print(f"{'='*60}")

        # API 엔드포인트
        url = f"https://vision.googleapis.com/v1/images:annotate?key={api_key}"
        print("✓ Google Cloud Vision API 준비 완료")

        # PDF를 이미지로 변환 (PyMuPDF 사용)
        print("\n1️⃣  PDF → 이미지 변환 중 (PyMuPDF)...")
        try:
            doc = fitz.open(pdf_path)
            images = []

            for page_num in range(len(doc)):
                page = doc[page_num]
                # 300 DPI로 고해상도 이미지 생성
                pix = page.get_pixmap(dpi=300)
                # PIL Image로 변환
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                images.append(img)

            doc.close()
            print(f"   ✓ {len(images)}페이지 변환 완료")
        except Exception as e:
            print(f"   ❌ PDF 변환 실패: {e}")
            return None

        # 각 페이지 OCR 처리
        print("\n2️⃣  Google Vision OCR 텍스트 추출 중...")
        all_text = []

        for i, image in enumerate(images, 1):
            print(f"   페이지 {i}/{len(images)} 처리 중...", end=' ')
            try:
                # 이미지를 base64로 인코딩
                base64_image = image_to_base64(image)

                # API 요청 데이터
                request_data = {
                    "requests": [
                        {
                            "image": {
                                "content": base64_image
                            },
                            "features": [
                                {
                                    "type": "DOCUMENT_TEXT_DETECTION"
                                }
                            ]
                        }
                    ]
                }

                # API 호출
                response = requests.post(url, json=request_data)
                response.raise_for_status()

                result = response.json()

                # 텍스트 추출
                if 'responses' in result and len(result['responses']) > 0:
                    response_data = result['responses'][0]
                    if 'fullTextAnnotation' in response_data:
                        extracted = response_data['fullTextAnnotation']['text']
                    elif 'textAnnotations' in response_data and len(response_data['textAnnotations']) > 0:
                        extracted = response_data['textAnnotations'][0]['description']
                    else:
                        extracted = "[텍스트 없음]"
                else:
                    extracted = "[텍스트 없음]"

                all_text.append(f"\n--- 페이지 {i} ---\n{extracted}")
                print(f"✓ ({len(extracted)}자)")

            except requests.exceptions.HTTPError as e:
                print(f"❌ API 오류: {e}")
                if response.status_code == 403:
                    print(f"   ⚠️  API Key가 유효하지 않거나 Vision API가 활성화되지 않았습니다")
                    print(f"   https://console.cloud.google.com/apis/library/vision.googleapis.com")
                all_text.append(f"\n--- 페이지 {i} ---\n[OCR 실패: API 오류]\n")
            except Exception as e:
                print(f"❌ 실패: {e}")
                all_text.append(f"\n--- 페이지 {i} ---\n[OCR 실패: {e}]\n")

        combined_text = '\n'.join(all_text)
        print(f"\n   ✓ 총 추출 텍스트: {len(combined_text)}자")

        return combined_text

    except Exception as e:
        print(f"❌ Google Vision OCR 처리 중 오류: {e}")
        import traceback
        traceback.print_exc()
        return None

def estimate_tokens(text):
    """텍스트의 토큰 수 추정 (1 토큰 ≈ 0.77자)"""
    return int(len(text) / 0.77)

def chunk_and_save_to_sbdb(content, base_title, tags):
    """대용량 텍스트를 청킹하여 sbdb에 저장"""
    import tempfile

    print(f"\n⚠️  대용량 문서 감지 → 자동 청킹 처리 시작")

    chunk_script = r"C:\Users\hjj\.claude\skills\sbdb\scripts\chunk_document.py"
    save_script = r"C:\Users\hjj\.claude\skills\sbdb\scripts\save_document.py"

    try:
        # 임시 파일에 텍스트 저장
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', suffix='.txt', delete=False) as tmp_file:
            tmp_path = tmp_file.name
            tmp_file.write(content)

        # 청킹 실행
        print(f"\n📦 청킹 중...")
        chunk_result = subprocess.run(
            [
                "python", chunk_script,
                tmp_path,
                "--max-tokens", "7500",
                "--output-dir", tempfile.gettempdir()
            ],
            capture_output=True,
            text=True,
            encoding='utf-8'
        )

        if chunk_result.returncode != 0:
            print(f"   ❌ 청킹 실패: {chunk_result.stderr}")
            os.unlink(tmp_path)
            return False

        # 생성된 청크 파일 찾기
        import glob
        base_name = os.path.splitext(os.path.basename(tmp_path))[0]
        chunk_files = sorted(glob.glob(os.path.join(tempfile.gettempdir(), f"{base_name}_part*.txt")))

        if not chunk_files:
            print(f"   ❌ 청크 파일을 찾을 수 없습니다")
            os.unlink(tmp_path)
            return False

        print(f"   ✓ {len(chunk_files)}개 Part 생성됨")

        # 각 청크를 sbdb에 저장
        print(f"\n💾 각 Part를 sbdb에 저장 중...")
        success_count = 0

        for i, chunk_file in enumerate(chunk_files, 1):
            part_title = f"{base_title} - Part {i}/{len(chunk_files)}"

            print(f"   Part {i}/{len(chunk_files)} 저장 중...", end=' ')

            result = subprocess.run(
                [
                    "python", save_script,
                    "--file", chunk_file,
                    "--title", part_title,
                    "--tags", tags,
                    "--type", "text"
                ],
                capture_output=True,
                text=True,
                encoding='utf-8'
            )

            if result.returncode == 0:
                print(f"✓")
                success_count += 1
            else:
                print(f"❌")

            # 청크 파일 삭제
            os.unlink(chunk_file)

        # 임시 파일 삭제
        os.unlink(tmp_path)

        print(f"\n   ✅ 청킹 및 저장 완료: {success_count}/{len(chunk_files)} Parts 성공")
        return success_count == len(chunk_files)

    except Exception as e:
        print(f"   ❌ 청킹 중 오류: {e}")
        import traceback
        traceback.print_exc()
        return False

def save_to_sbdb(content, title, tags):
    """텍스트를 sbdb에 저장 (대용량은 자동 청킹)"""
    save_script = r"C:\Users\hjj\.claude\skills\sbdb\scripts\save_document.py"

    print(f"\n3️⃣  sbdb 저장 중...")

    # 토큰 수 추정
    estimated_tokens = estimate_tokens(content)
    print(f"   예상 토큰: ~{estimated_tokens:,}")

    # 7,500 토큰 이상이면 청킹 처리
    if estimated_tokens > 7500:
        print(f"   ⚠️  토큰 제한 초과 (7,500 토큰 넘음) → 자동 청킹 모드")
        return chunk_and_save_to_sbdb(content, title, tags)

    # 일반 저장
    try:
        result = subprocess.run(
            [
                "python", save_script,
                "--content", content,
                "--title", title,
                "--tags", tags,
                "--type", "text"
            ],
            capture_output=True,
            text=True,
            encoding='utf-8'
        )

        # stderr에서 중요 메시지만 출력
        for line in result.stderr.split('\n'):
            if any(keyword in line for keyword in ['✓', 'Error', 'Warning', 'saved', 'ID:']):
                print(f"   {line}")

        if result.returncode == 0:
            print(f"   ✅ sbdb 저장 완료")
            return True
        else:
            print(f"   ❌ sbdb 저장 실패")
            return False

    except Exception as e:
        print(f"   ❌ 저장 중 오류: {e}")
        return False

# 메인 실행
if __name__ == "__main__":
    print("="*60)
    print("Google Cloud Vision OCR (API Key) → sbdb 저장")
    print("="*60)

    # 의존성 체크
    if not check_dependencies():
        sys.exit(1)

    # API Key 사용 (환경변수 또는 직접 입력)
    api_key = os.getenv("GOOGLE_VISION_API_KEY")

    if not api_key:
        print("\n⚠️  GOOGLE_VISION_API_KEY 환경변수가 설정되지 않았습니다.")
        api_key = input("Google Cloud Vision API Key를 입력하세요: ").strip()
        if not api_key:
            print("❌ API Key가 필요합니다.")
            sys.exit(1)

    print(f"\n✓ API Key: {api_key[:20]}...")

    # 처리할 파일 (CLI 인자로 받기)
    import argparse
    parser = argparse.ArgumentParser(description="Google Vision OCR로 PDF를 텍스트로 변환")
    parser.add_argument("files", nargs="+", help="처리할 PDF 파일 경로")
    parser.add_argument("--title", help="문서 제목 (옵션)")
    parser.add_argument("--tags", help="문서 태그 (쉼표 구분)")

    args = parser.parse_args()

    files_to_process = []
    for file_path in args.files:
        if not os.path.exists(file_path):
            print(f"❌ 파일을 찾을 수 없습니다: {file_path}")
            continue

        title = args.title if args.title else os.path.splitext(os.path.basename(file_path))[0]
        tags = args.tags if args.tags else "OCR,Google Vision"

        files_to_process.append({
            'path': file_path,
            'title': title,
            'tags': tags
        })

    success_count = 0
    failed_files = []

    for file_info in files_to_process:
        pdf_path = file_info['path']

        if not os.path.exists(pdf_path):
            print(f"\n❌ 파일을 찾을 수 없습니다: {pdf_path}")
            failed_files.append(os.path.basename(pdf_path))
            continue

        # Google Vision OCR 처리
        text = ocr_pdf_with_google_vision(pdf_path, api_key)

        if text and len(text.strip()) > 100:  # 최소 100자 이상
            # sbdb 저장
            if save_to_sbdb(text, file_info['title'], file_info['tags']):
                success_count += 1
            else:
                failed_files.append(os.path.basename(pdf_path))
        else:
            print(f"\n   ⚠️  추출된 텍스트가 너무 적습니다 ({len(text) if text else 0}자)")
            failed_files.append(os.path.basename(pdf_path))

    # 최종 결과
    print(f"\n{'='*60}")
    print(f"Google Cloud Vision OCR 처리 완료!")
    print(f"{'='*60}")
    print(f"성공: {success_count}/{len(files_to_process)}")
    if failed_files:
        print(f"실패: {', '.join(failed_files)}")
    else:
        print("✅ 모든 파일이 성공적으로 처리되었습니다!")

    # 예상 비용 안내
    total_pages = 6 + 14  # 두 파일의 페이지 수
    if total_pages <= 1000:
        print(f"\n💰 비용: 무료 (월 1,000건 한도 내)")
    else:
        estimated_cost = (total_pages - 1000) * 0.0015
        print(f"\n💰 예상 비용: 약 ${estimated_cost:.2f}")
