-- Human-in-the-loop 검토 시스템을 위한 컬럼 추가
-- 실행일: 2025-11-16

-- documents 테이블에 검토 관련 컬럼 추가
ALTER TABLE documents
ADD COLUMN IF NOT EXISTS needs_review BOOLEAN DEFAULT false,
ADD COLUMN IF NOT EXISTS review_reason TEXT,
ADD COLUMN IF NOT EXISTS classification_confidence FLOAT,
ADD COLUMN IF NOT EXISTS classification_method TEXT,
ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMP WITH TIME ZONE,
ADD COLUMN IF NOT EXISTS reviewed_by TEXT;

-- 컬럼 설명 추가
COMMENT ON COLUMN documents.needs_review IS '사용자 검토 필요 여부';
COMMENT ON COLUMN documents.review_reason IS '검토가 필요한 이유 (예: LLM 신뢰도 낮음, 키워드 불일치 등)';
COMMENT ON COLUMN documents.classification_confidence IS '분류 신뢰도 (0.0 ~ 1.0)';
COMMENT ON COLUMN documents.classification_method IS '분류 방법 (keyword, llm, manual)';
COMMENT ON COLUMN documents.reviewed_at IS '검토 완료 시각';
COMMENT ON COLUMN documents.reviewed_by IS '검토자 (사용자 이름 또는 이메일)';

-- 검토 필요 문서 조회를 위한 인덱스 생성
CREATE INDEX IF NOT EXISTS idx_documents_needs_review
ON documents(needs_review)
WHERE needs_review = true;

-- 검토 완료 문서 조회를 위한 인덱스
CREATE INDEX IF NOT EXISTS idx_documents_reviewed_at
ON documents(reviewed_at DESC NULLS LAST);

-- 분류 방법별 조회 인덱스
CREATE INDEX IF NOT EXISTS idx_documents_classification_method
ON documents(classification_method);

-- 신뢰도 낮은 문서 조회 인덱스
CREATE INDEX IF NOT EXISTS idx_documents_low_confidence
ON documents(classification_confidence)
WHERE classification_confidence < 0.9;
