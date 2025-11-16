-- ===================================================================
-- SBDB 하이브리드 검색 함수 (벡터 + 키워드)
-- Supabase SQL Editor에서 실행하세요
-- ===================================================================

-- 기존 함수 삭제
DROP FUNCTION IF EXISTS match_documents;

-- 하이브리드 검색 함수 생성
CREATE OR REPLACE FUNCTION match_documents (
  query_embedding vector(1536),
  query_text text DEFAULT '',
  match_threshold float DEFAULT 0.3,
  match_count int DEFAULT 10
)
RETURNS TABLE (
  id uuid,
  title text,
  content text,
  content_type varchar,
  created_at timestamptz,
  updated_at timestamptz,
  similarity float,
  keyword_match boolean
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
    1 - (documents.embedding <=> query_embedding) as similarity,
    -- 키워드 매칭 여부 (제목 또는 내용에 검색어 포함)
    CASE
      WHEN query_text != '' AND (
        documents.title ILIKE '%' || query_text || '%' OR
        documents.content ILIKE '%' || query_text || '%'
      ) THEN true
      ELSE false
    END as keyword_match
  FROM documents
  WHERE
    -- 벡터 유사도 매칭 OR 키워드 매칭
    (1 - (documents.embedding <=> query_embedding) > match_threshold)
    OR
    (query_text != '' AND (
      documents.title ILIKE '%' || query_text || '%' OR
      documents.content ILIKE '%' || query_text || '%'
    ))
  ORDER BY
    -- 키워드 매칭 우선, 그 다음 유사도 순
    keyword_match DESC,
    documents.embedding <=> query_embedding
  LIMIT match_count;
END;
$$;

-- 함수 설명 추가
COMMENT ON FUNCTION match_documents IS
'하이브리드 검색 함수: 벡터 유사도 + 키워드 매칭을 결합하여 더 정확한 검색 결과 제공';
