-- =====================================================
-- SBDB Version Management System
-- 문서 버전 관리 시스템
-- =====================================================

-- 1. documents 테이블에 버전 관리 컬럼 추가
ALTER TABLE documents
ADD COLUMN IF NOT EXISTS parent_id UUID REFERENCES documents(id) ON DELETE SET NULL,
ADD COLUMN IF NOT EXISTS version_number INT DEFAULT 1,
ADD COLUMN IF NOT EXISTS is_latest BOOLEAN DEFAULT TRUE,
ADD COLUMN IF NOT EXISTS version_notes TEXT,
ADD COLUMN IF NOT EXISTS superseded_at TIMESTAMP;

-- 인덱스 생성
CREATE INDEX IF NOT EXISTS idx_documents_parent_id ON documents(parent_id);
CREATE INDEX IF NOT EXISTS idx_documents_is_latest ON documents(is_latest);
CREATE INDEX IF NOT EXISTS idx_documents_version_number ON documents(version_number);

-- 2. 버전 히스토리 조회 뷰
CREATE OR REPLACE VIEW document_version_history AS
SELECT
    d.id,
    d.title,
    d.version_number,
    d.is_latest,
    d.parent_id,
    d.created_at,
    d.updated_at,
    d.superseded_at,
    d.version_notes,
    COALESCE(d.parent_id, d.id) as root_id,
    (SELECT COUNT(*) FROM documents WHERE parent_id = d.id OR id = d.parent_id) as total_versions
FROM documents d
ORDER BY COALESCE(d.parent_id, d.id), d.version_number;

-- 3. 최신 버전만 조회하는 뷰
CREATE OR REPLACE VIEW documents_latest AS
SELECT *
FROM documents
WHERE is_latest = TRUE;

-- 4. 새 버전 생성 함수
CREATE OR REPLACE FUNCTION create_new_version(
    p_parent_id UUID,
    p_title TEXT,
    p_content TEXT,
    p_content_type TEXT DEFAULT 'text',
    p_summary TEXT DEFAULT NULL,
    p_embedding VECTOR(1536) DEFAULT NULL,
    p_version_notes TEXT DEFAULT NULL
)
RETURNS UUID AS $$
DECLARE
    v_new_doc_id UUID;
    v_parent_version INT;
    v_new_version INT;
BEGIN
    -- Get parent version number
    SELECT version_number INTO v_parent_version
    FROM documents
    WHERE id = p_parent_id;

    IF v_parent_version IS NULL THEN
        RAISE EXCEPTION 'Parent document not found: %', p_parent_id;
    END IF;

    -- Calculate new version number
    v_new_version := v_parent_version + 1;

    -- Mark all previous versions as not latest
    UPDATE documents
    SET is_latest = FALSE,
        superseded_at = NOW()
    WHERE id = p_parent_id
       OR parent_id = p_parent_id;

    -- Create new version
    INSERT INTO documents (
        title,
        content,
        content_type,
        summary,
        embedding,
        parent_id,
        version_number,
        is_latest,
        version_notes
    ) VALUES (
        p_title,
        p_content,
        p_content_type,
        p_summary,
        p_embedding,
        p_parent_id,
        v_new_version,
        TRUE,
        p_version_notes
    )
    RETURNING id INTO v_new_doc_id;

    RETURN v_new_doc_id;
END;
$$ LANGUAGE plpgsql;

-- 5. 버전 히스토리 조회 함수
CREATE OR REPLACE FUNCTION get_version_history(
    p_document_id UUID
)
RETURNS TABLE (
    id UUID,
    title TEXT,
    version_number INT,
    is_latest BOOLEAN,
    created_at TIMESTAMP,
    superseded_at TIMESTAMP,
    version_notes TEXT,
    content_preview TEXT
) AS $$
DECLARE
    v_root_id UUID;
BEGIN
    -- Find root document (original or parent)
    SELECT COALESCE(parent_id, p_document_id)
    INTO v_root_id
    FROM documents
    WHERE id = p_document_id;

    -- Return all versions in this chain
    RETURN QUERY
    SELECT
        d.id,
        d.title,
        d.version_number,
        d.is_latest,
        d.created_at,
        d.superseded_at,
        d.version_notes,
        LEFT(d.content, 200) as content_preview
    FROM documents d
    WHERE d.id = v_root_id OR d.parent_id = v_root_id
    ORDER BY d.version_number;
END;
$$ LANGUAGE plpgsql;

-- 6. 특정 버전으로 롤백 함수
CREATE OR REPLACE FUNCTION rollback_to_version(
    p_version_id UUID,
    p_version_notes TEXT DEFAULT 'Rolled back to previous version'
)
RETURNS UUID AS $$
DECLARE
    v_parent_id UUID;
    v_new_version_id UUID;
    v_old_doc RECORD;
BEGIN
    -- Get the document to rollback to
    SELECT * INTO v_old_doc
    FROM documents
    WHERE id = p_version_id;

    IF v_old_doc.id IS NULL THEN
        RAISE EXCEPTION 'Version not found: %', p_version_id;
    END IF;

    -- Determine parent ID (if rolling back to root, use root as parent)
    v_parent_id := COALESCE(v_old_doc.parent_id, v_old_doc.id);

    -- Create new version with old content
    SELECT create_new_version(
        v_parent_id,
        v_old_doc.title,
        v_old_doc.content,
        v_old_doc.content_type,
        v_old_doc.summary,
        v_old_doc.embedding,
        p_version_notes
    ) INTO v_new_version_id;

    RETURN v_new_version_id;
END;
$$ LANGUAGE plpgsql;

-- 7. 버전 비교 함수 (diff)
CREATE OR REPLACE FUNCTION compare_versions(
    p_version1_id UUID,
    p_version2_id UUID
)
RETURNS JSON AS $$
DECLARE
    v_doc1 RECORD;
    v_doc2 RECORD;
    v_result JSON;
BEGIN
    -- Get both versions
    SELECT * INTO v_doc1 FROM documents WHERE id = p_version1_id;
    SELECT * INTO v_doc2 FROM documents WHERE id = p_version2_id;

    IF v_doc1.id IS NULL OR v_doc2.id IS NULL THEN
        RAISE EXCEPTION 'One or both versions not found';
    END IF;

    -- Build comparison result
    v_result := json_build_object(
        'version1', json_build_object(
            'id', v_doc1.id,
            'title', v_doc1.title,
            'version_number', v_doc1.version_number,
            'created_at', v_doc1.created_at,
            'content_length', LENGTH(v_doc1.content)
        ),
        'version2', json_build_object(
            'id', v_doc2.id,
            'title', v_doc2.title,
            'version_number', v_doc2.version_number,
            'created_at', v_doc2.created_at,
            'content_length', LENGTH(v_doc2.content)
        ),
        'changes', json_build_object(
            'title_changed', v_doc1.title != v_doc2.title,
            'content_changed', v_doc1.content != v_doc2.content,
            'content_length_diff', LENGTH(v_doc2.content) - LENGTH(v_doc1.content),
            'time_between_versions', EXTRACT(EPOCH FROM (v_doc2.created_at - v_doc1.created_at))
        )
    );

    RETURN v_result;
END;
$$ LANGUAGE plpgsql;

-- 8. 버전 정리 함수 (오래된 버전 삭제, 최신 N개만 유지)
CREATE OR REPLACE FUNCTION cleanup_old_versions(
    p_keep_versions INT DEFAULT 5
)
RETURNS INT AS $$
DECLARE
    v_deleted_count INT := 0;
    v_current_count INT;
    v_root_doc RECORD;
BEGIN
    -- For each root document
    FOR v_root_doc IN
        SELECT DISTINCT COALESCE(parent_id, id) as root_id
        FROM documents
    LOOP
        -- Delete old versions, keep only latest N
        DELETE FROM documents
        WHERE id IN (
            SELECT id
            FROM documents
            WHERE COALESCE(parent_id, id) = v_root_doc.root_id
            ORDER BY version_number DESC
            OFFSET p_keep_versions
        );

        GET DIAGNOSTICS v_current_count = ROW_COUNT;
        v_deleted_count := v_deleted_count + v_current_count;
    END LOOP;

    RETURN v_deleted_count;
END;
$$ LANGUAGE plpgsql;

-- =====================================================
-- 사용 예시 (주석)
-- =====================================================

-- 새 버전 생성:
-- SELECT create_new_version(
--     '기존문서ID',
--     '새 제목',
--     '새 내용',
--     'markdown',
--     '요약',
--     임베딩벡터,
--     '2024년 개정판'
-- );

-- 버전 히스토리 조회:
-- SELECT * FROM get_version_history('문서ID');

-- 버전 비교:
-- SELECT compare_versions('버전1ID', '버전2ID');

-- 특정 버전으로 롤백:
-- SELECT rollback_to_version('이전버전ID', 'Reverted due to error');

-- 최신 버전만 조회:
-- SELECT * FROM documents_latest;

-- 오래된 버전 정리 (최신 5개만 유지):
-- SELECT cleanup_old_versions(5);
