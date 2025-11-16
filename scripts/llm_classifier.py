"""
LLM 기반 문서 분류기

GPT-4o-mini를 사용하여 키워드 기반 분류가 실패한 문서를 재분류
"""

import os
import sys
from typing import Dict, Optional

# Load .env file
from dotenv import load_dotenv

# Load from config/.env
config_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config')
env_path = os.path.join(config_dir, '.env')
if os.path.exists(env_path):
    load_dotenv(env_path)

# OpenAI API
try:
    from openai import OpenAI
except ImportError:
    print("⚠️  OpenAI 패키지가 설치되지 않았습니다.", file=sys.stderr)
    print("   설치 방법: pip install openai", file=sys.stderr)
    sys.exit(1)


# 카테고리 목록
VALID_CATEGORIES = [
    '계약서',
    '회의록',
    '보고서',
    '규정',
    '매뉴얼',
    '계획',
    '명세',
    '제안'
]


# GPT-4o-mini 시스템 프롬프트
CLASSIFICATION_PROMPT = """당신은 문서 분류 전문가입니다. 주어진 문서의 제목과 내용을 분석하여 가장 적합한 카테고리를 선택하세요.

**카테고리 정의:**

1. **계약서**: 법적 계약 관계를 명시하는 문서 (용역계약, 물품계약, 협약서, MOU 등)
   - **핵심 판별 기준**: 계약 조항, 계약금액, 갑/을 당사자, 계약기간, 계약 체결일
   - **용역계약서 특징**: "제1조 계약의 목적", "제2조 계약금액", 발주처/수주처 명시
   - **명확한 계약서 표현**: "본 계약을...", "갑과 을은...", "계약금액은...", "용역비"

2. **회의록**: 회의나 미팅의 논의 내용을 기록한 문서
   - 특징: 참석자, 안건, 논의사항, 결정사항 기록
   - 구조: 회의 일시, 참석자 명단, 회의 내용, 결정 사항

3. **보고서**: 업무 진행 상황이나 결과를 보고하는 문서
   - 특징: 실적, 성과, 현황, 분석 결과, 조사 데이터
   - **환경영향평가서 = 보고서**: 환경 조사 결과, 영향 분석, 저감 방안 (계약 내용 X)
   - **용역 결과물 = 보고서**: 용역 수행 후 제출하는 분석/조사 결과물

4. **규정**: 조직 내부의 규칙이나 제도를 정의하는 문서
   - 특징: 조항 구조 (제1조, 제2조), 제정/개정일, 시행일, 부칙
   - 목적: 조직 운영 규칙 정의 (계약 관계 아님)

5. **매뉴얼**: 사용 방법이나 절차를 설명하는 문서
   - 특징: 단계별 설명, 사용법, 작동 방법, 절차 안내

6. **계획**: 향후 사업이나 업무의 계획을 담은 문서
   - 특징: 사업계획, 추진계획, 목표, 일정, 로드맵, 기본계획
   - **"~계획" 제목**: 대부분 계획 카테고리 (계약서 아님)
   - 예: "환경영향평가 계획" → 평가를 어떻게 수행할지 계획 (계약 X)

7. **명세**: 기술적 사양이나 요구사항을 정의하는 문서
   - 특징: 기술사양, 요구사항, 스펙, 상세 명세
   - 목적: 제품/시스템의 기술적 세부사항 정의

8. **제안**: 사업이나 프로젝트를 제안하는 문서
   - 특징: 제안 내용, 제안 배경, 제안 목적, 제안서

**중요 분류 규칙:**

1. **제목보다 내용 우선**:
   - "환경영향평가 용역 계약서" → 내용에 계약 조항 있으면 계약서
   - "환경영향평가서" → 평가 결과 중심이면 보고서
   - "~기본계획" → 향후 계획 내용이면 계획 (계약 X)

2. **용역 관련 문서 구분**:
   - 계약서: 용역 발주/수주 조건, 계약금액, 계약 조항
   - 보고서: 용역 수행 결과물 (조사/분석 내용)

3. **명확한 신호 단어**:
   - 계약서: "본 계약", "갑", "을", "계약금", "용역비", "발주처"
   - 보고서: "조사 결과", "영향 분석", "현황 조사", "평가 결과"
   - 계획: "추진계획", "기본계획", "향후 방향", "로드맵"

4. **애매한 경우 기준**:
   - 돈/계약 조건 언급 → 계약서
   - 조사/분석 결과 → 보고서
   - 향후 일정/목표 → 계획

**응답 형식:**
반드시 JSON 형식으로 응답하세요:
{
  "category": "카테고리명",
  "confidence": 0.95,
  "reasoning": "분류 근거 (한 줄)"
}

**confidence 값:**
- 0.9 이상: 매우 확실함 (명확한 계약 조항, 회의록 구조 등)
- 0.7 ~ 0.9: 확실함 (특징적 키워드 다수 발견)
- 0.5 ~ 0.7: 보통 (일부 특징만 존재)
- 0.5 미만: 불확실함 (UNCLASSIFIED 반환)
"""


class LLMClassifier:
    """LLM 기반 문서 분류기"""

    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o-mini"):
        """
        Args:
            api_key: OpenAI API 키 (없으면 환경변수에서 로드)
            model: 사용할 모델 (기본: gpt-4o-mini)
        """
        self.model = model

        # API 키 로드
        if api_key:
            self.client = OpenAI(api_key=api_key)
        else:
            # 환경변수에서 로드
            api_key = os.getenv("OPENAI_API_KEY")
            if not api_key:
                raise ValueError(
                    "OpenAI API 키가 필요합니다.\n"
                    "환경변수 OPENAI_API_KEY를 설정하거나\n"
                    "LLMClassifier(api_key='your-key')로 직접 전달하세요."
                )
            self.client = OpenAI(api_key=api_key)

    def classify(self, title: str, content: str, max_content_length: int = 2000) -> Dict:
        """
        LLM을 사용하여 문서 분류

        Args:
            title: 문서 제목
            content: 문서 내용
            max_content_length: 분류에 사용할 최대 내용 길이

        Returns:
            {
                'category': '카테고리명' or None,
                'confidence': 0.0 ~ 1.0,
                'reasoning': '분류 근거',
                'model': 'gpt-4o-mini',
                'cost_estimate': 0.00015  # 예상 비용 (USD)
            }
        """
        # 내용 길이 제한 (비용 절감)
        content_truncated = content[:max_content_length]

        # 프롬프트 구성
        user_prompt = f"""**문서 제목:**
{title}

**문서 내용 (처음 {max_content_length}자):**
{content_truncated}

위 문서를 분석하여 가장 적합한 카테고리를 선택하세요."""

        try:
            # GPT-4o-mini 호출
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": CLASSIFICATION_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.1,  # 낮은 온도 (일관성)
                max_tokens=200
            )

            # 응답 파싱
            result_text = response.choices[0].message.content

            import json
            result = json.loads(result_text)

            # 유효성 검증
            category = result.get('category')
            confidence = float(result.get('confidence', 0.0))
            reasoning = result.get('reasoning', '')

            # 카테고리 검증
            if category not in VALID_CATEGORIES:
                category = None
                confidence = 0.0
                reasoning = f"Invalid category: {category}"

            # Confidence 임계값 체크
            if confidence < 0.5:
                category = None

            # 비용 추정 (GPT-4o-mini: $0.15/1M input tokens, $0.60/1M output tokens)
            input_tokens = response.usage.prompt_tokens
            output_tokens = response.usage.completion_tokens
            cost_estimate = (input_tokens * 0.15 / 1_000_000) + (output_tokens * 0.60 / 1_000_000)

            return {
                'category': category,
                'confidence': confidence,
                'reasoning': reasoning,
                'model': self.model,
                'cost_estimate': cost_estimate,
                'tokens_used': {
                    'input': input_tokens,
                    'output': output_tokens
                }
            }

        except Exception as e:
            print(f"⚠️  LLM 분류 실패: {e}", file=sys.stderr)
            return {
                'category': None,
                'confidence': 0.0,
                'reasoning': f'Error: {str(e)}',
                'model': self.model,
                'cost_estimate': 0.0,
                'tokens_used': {'input': 0, 'output': 0}
            }


def classify_with_llm(title: str, content: str, api_key: Optional[str] = None) -> Dict:
    """
    편의 함수: LLM으로 문서 분류

    Args:
        title: 문서 제목
        content: 문서 내용
        api_key: OpenAI API 키 (선택사항)

    Returns:
        분류 결과 딕셔너리
    """
    classifier = LLMClassifier(api_key=api_key)
    return classifier.classify(title, content)


if __name__ == "__main__":
    # 테스트
    import argparse

    parser = argparse.ArgumentParser(description="LLM 문서 분류 테스트")
    parser.add_argument("--title", required=True, help="문서 제목")
    parser.add_argument("--content", required=True, help="문서 내용")
    parser.add_argument("--api-key", help="OpenAI API 키")

    args = parser.parse_args()

    result = classify_with_llm(args.title, args.content, args.api_key)

    print("\n📊 LLM 분류 결과:", file=sys.stderr)
    print(f"  카테고리: {result['category']}", file=sys.stderr)
    print(f"  신뢰도: {result['confidence']:.2%}", file=sys.stderr)
    print(f"  근거: {result['reasoning']}", file=sys.stderr)
    print(f"  비용: ${result['cost_estimate']:.6f}", file=sys.stderr)
    print(f"  토큰: {result['tokens_used']['input']} input + {result['tokens_used']['output']} output", file=sys.stderr)
