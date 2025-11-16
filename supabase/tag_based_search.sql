-- ===================================================================
-- SBDB 태그 기반 하이브리드 검색 함수 (최종 완성판)
-- 태그 매칭 > 키워드 매칭 > 벡터 유사도 순으로 검색
-- ===================================================================

-- 기존 함수 삭제
DROP FUNCTION IF EXISTS match_documents;

-- 태그 기반 하이브리드 검색 함수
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
  tag_match boolean,
  keyword_match boolean,
  matched_tags text[]
)
LANGUAGE plpgsql
AS $$
BEGIN
  RETURN QUERY
  WITH document_tag_info AS (
    -- 각 문서의 태그 정보 집계
    SELECT
      d.id,
      d.title,
      d.content,
      d.content_type,
      d.created_at,
      d.updated_at,
      d.embedding,
      array_agg(t.name) FILTER (WHERE t.name IS NOT NULL) as all_tags,
      -- 검색어가 태그와 매칭되는지 확인
      bool_or(t.name ILIKE '%' || query_text || '%') as has_tag_match
    FROM documents d
    LEFT JOIN document_tags dt ON d.id = dt.document_id
    LEFT JOIN tags t ON dt.tag_id = t.id
    GROUP BY d.id, d.title, d.content, d.content_type, d.created_at, d.updated_at, d.embedding
  )
  SELECT
    dti.id,
    dti.title,
    dti.content,
    dti.content_type,
    dti.created_at,
    dti.updated_at,
    1 - (dti.embedding <=> query_embedding) as similarity,
    -- 태그 매칭 여부
    COALESCE(dti.has_tag_match, false) as tag_match,
    -- 키워드 매칭 여부 (제목 또는 내용)
    CASE
      WHEN query_text != '' AND (
        dti.title ILIKE '%' || query_text || '%' OR
        dti.content ILIKE '%' || query_text || '%'
      ) THEN true
      ELSE false
    END as keyword_match,
    -- 매칭된 태그 목록
    COALESCE(dti.all_tags, ARRAY[]::text[]) as matched_tags
  FROM document_tag_info dti
  WHERE
    -- 태그 매칭 OR 키워드 매칭 OR 벡터 유사도
    COALESCE(dti.has_tag_match, false) = true
    OR
    (query_text != '' AND (
      dti.title ILIKE '%' || query_text || '%' OR
      dti.content ILIKE '%' || query_text || '%'
    ))
    OR
    (1 - (dti.embedding <=> query_embedding) > match_threshold)
  ORDER BY
    -- 우선순위: 태그 매칭 > 키워드 매칭 > 유사도
    COALESCE(dti.has_tag_match, false) DESC,
    CASE
      WHEN query_text != '' AND (
        dti.title ILIKE '%' || query_text || '%' OR
        dti.content ILIKE '%' || query_text || '%'
      ) THEN true
      ELSE false
    END DESC,
    dti.embedding <=> query_embedding
  LIMIT match_count;
END;
$$;

-- 함수 설명
COMMENT ON FUNCTION match_documents IS
'태그 기반 하이브리드 검색: 태그 매칭을 최우선으로, 키워드 매칭, 벡터 유사도를 결합하여 가장 정확한 검색 결과 제공';

-- 테스트 쿼리 (옵션)
-- SELECT * FROM match_documents(
--   (SELECT embedding FROM documents LIMIT 1),
--   '연봉',
--   0.3,
--   5
-- );
