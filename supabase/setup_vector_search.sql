-- ===================================================================
-- SBDB 벡터 검색 RPC 함수
-- Supabase SQL Editor에서 실행하세요
-- ===================================================================

-- 벡터 유사도 검색 함수 생성
CREATE OR REPLACE FUNCTION match_documents (
  query_embedding vector(1536),
  match_threshold float DEFAULT 0.5,
  match_count int DEFAULT 10
)
RETURNS TABLE (
  id uuid,
  title text,
  content text,
  content_type text,
  tags text[],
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
    documents.tags,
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

-- 함수 실행 권한 부여 (필요시)
-- GRANT EXECUTE ON FUNCTION match_documents TO anon, authenticated;

-- 테스트 쿼리 (옵션)
-- SELECT * FROM match_documents(
--   (SELECT embedding FROM documents LIMIT 1),
--   0.5,
--   5
-- );
