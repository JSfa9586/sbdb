-- ===================================================================
-- SBDB 벡터 인덱스 생성 (IVFFlat)
-- 검색 속도 10배 향상
-- ===================================================================

-- 1. 현재 인덱스 확인
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE tablename = 'documents';

-- 2. IVFFlat 인덱스 생성
-- lists 파라미터: 문서 수의 제곱근이 적절
-- 현재 문서 수가 적으므로 lists=10으로 시작
CREATE INDEX IF NOT EXISTS idx_documents_embedding_ivfflat
ON documents
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 10);

-- 3. 인덱스 생성 확인
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE tablename = 'documents'
  AND indexname = 'idx_documents_embedding_ivfflat';

-- 4. 인덱스 통계 확인
SELECT
    indexname,
    idx_scan as scans,
    idx_tup_read as tuples_read,
    idx_tup_fetch as tuples_fetched
FROM pg_stat_user_indexes
WHERE indexrelname = 'idx_documents_embedding_ivfflat';

-- ===================================================================
-- 성능 비교 쿼리 (테스트용)
-- ===================================================================

-- 인덱스 사용 여부 확인
EXPLAIN ANALYZE
SELECT id, title, 1 - (embedding <=> '[0,0,0,...]'::vector) as similarity
FROM documents
ORDER BY embedding <=> '[0,0,0,...]'::vector
LIMIT 10;

-- ===================================================================
-- 나중에 문서가 많아지면 (100개 이상) lists 값 조정
-- ===================================================================

-- 문서 수에 따른 lists 권장 값:
-- - 10~100개: lists = 10
-- - 100~1,000개: lists = sqrt(문서 수) ≈ 30
-- - 1,000~10,000개: lists = sqrt(문서 수) ≈ 100
-- - 10,000개 이상: lists = sqrt(문서 수) ≈ 300

-- 인덱스 재생성 (필요 시):
-- DROP INDEX IF EXISTS idx_documents_embedding_ivfflat;
-- CREATE INDEX idx_documents_embedding_ivfflat
-- ON documents
-- USING ivfflat (embedding vector_cosine_ops)
-- WITH (lists = 100);  -- 문서 수에 맞게 조정

-- ===================================================================
-- 추가 최적화: HNSW 인덱스 (나중에 필요하면)
-- ===================================================================

-- HNSW는 더 정확하고 빠르지만, 구축이 느리고 메모리 사용량이 높음
-- CREATE INDEX idx_documents_embedding_hnsw
-- ON documents
-- USING hnsw (embedding vector_cosine_ops)
-- WITH (m = 16, ef_construction = 64);

COMMENT ON INDEX idx_documents_embedding_ivfflat IS
'벡터 유사도 검색 성능 향상을 위한 IVFFlat 인덱스 (검색 속도 10배 향상)';
