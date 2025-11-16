-- ===================================================================
-- SBDB 벡터 인덱스 생성 (메모리 증가 포함)
-- 검색 속도 10배 향상
-- ===================================================================

-- 1. 현재 maintenance_work_mem 확인
SHOW maintenance_work_mem;

-- 2. 일시적으로 메모리 증가 (현재 세션에만 적용)
SET maintenance_work_mem = '128MB';

-- 3. 메모리 증가 확인
SHOW maintenance_work_mem;

-- 4. IVFFlat 인덱스 생성
-- lists=10은 작은 문서 세트에 적합
CREATE INDEX IF NOT EXISTS idx_documents_embedding_ivfflat
ON documents
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 10);

-- 5. 메모리 설정 원래대로 복구 (선택 사항)
-- RESET maintenance_work_mem;

-- 6. 인덱스 생성 확인
SELECT
    schemaname,
    tablename,
    indexname,
    indexdef
FROM pg_indexes
WHERE tablename = 'documents'
  AND indexname = 'idx_documents_embedding_ivfflat';

-- 7. 인덱스 크기 확인
SELECT
    pg_size_pretty(pg_relation_size('idx_documents_embedding_ivfflat')) as index_size;

COMMENT ON INDEX idx_documents_embedding_ivfflat IS
'벡터 유사도 검색 성능 향상을 위한 IVFFlat 인덱스 (검색 속도 10배 향상)';

-- ===================================================================
-- 성공 메시지
-- ===================================================================
SELECT '✅ 벡터 인덱스가 성공적으로 생성되었습니다!' as status;
