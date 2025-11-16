-- ===================================================================
-- SBDB 벡터 검색 RPC 함수 최종 수정 (타입 정확히 맞춤)
-- Supabase SQL Editor에서 실행하세요
-- ===================================================================

-- 기존 함수 삭제
DROP FUNCTION IF EXISTS match_documents;

-- 벡터 유사도 검색 함수 생성 (정확한 타입 매칭)
CREATE OR REPLACE FUNCTION match_documents (
  query_embedding vector(1536),
  match_threshold float DEFAULT 0.5,
  match_count int DEFAULT 10
)
RETURNS TABLE (
  id uuid,
  title text,
  content text,
  content_type varchar,
  created_at timestamptz,
  updated_at timestamptz,
  similarity float
)
LANGUAGE plpgsql
AS $$
BEGIN
  RETURN QUERY
  SELECT
    documents.id,
    documents.title,
    documents.content,
    documents.content_type,
    documents.created_at,
    documents.updated_at,
    1 - (documents.embedding <=> query_embedding) as similarity
  FROM documents
  WHERE 1 - (documents.embedding <=> query_embedding) > match_threshold
  ORDER BY documents.embedding <=> query_embedding
  LIMIT match_count;
END;
$$;

-- 함수 설명 추가
COMMENT ON FUNCTION match_documents IS
'벡터 유사도 기반 문서 검색 함수. OpenAI 임베딩을 사용하여 의미론적 검색을 수행합니다.';
