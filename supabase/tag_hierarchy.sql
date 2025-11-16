-- =====================================================
-- SBDB Tag Hierarchy System
-- 태그 계층 구조 시스템
-- =====================================================

-- 1. 태그 계층 관계 테이블 생성
CREATE TABLE IF NOT EXISTS tag_hierarchy (
    parent_tag_id UUID REFERENCES tags(id) ON DELETE CASCADE,
    child_tag_id UUID REFERENCES tags(id) ON DELETE CASCADE,
    hierarchy_level INT DEFAULT 1,
    created_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (parent_tag_id, child_tag_id),
    CHECK (parent_tag_id != child_tag_id)  -- 자기 자신을 부모로 설정 방지
);

-- 인덱스 생성
CREATE INDEX IF NOT EXISTS idx_tag_hierarchy_parent ON tag_hierarchy(parent_tag_id);
CREATE INDEX IF NOT EXISTS idx_tag_hierarchy_child ON tag_hierarchy(child_tag_id);

-- 2. 태그에 메타데이터 추가
ALTER TABLE tags
ADD COLUMN IF NOT EXISTS description TEXT,
ADD COLUMN IF NOT EXISTS color TEXT DEFAULT '#gray',
ADD COLUMN IF NOT EXISTS icon TEXT,
ADD COLUMN IF NOT EXISTS is_system_tag BOOLEAN DEFAULT FALSE;

-- 3. 계층 구조 조회 뷰 (부모-자식 관계)
CREATE OR REPLACE VIEW tag_tree AS
WITH RECURSIVE tag_paths AS (
    -- Base case: root tags (tags with no parent)
    SELECT
        t.id,
        t.name::TEXT,
        t.description,
        NULL::UUID as parent_id,
        0 as level,
        ARRAY[t.id] as path,
        t.name::TEXT as full_path
    FROM tags t
    WHERE NOT EXISTS (
        SELECT 1 FROM tag_hierarchy th WHERE th.child_tag_id = t.id
    )

    UNION ALL

    -- Recursive case: child tags
    SELECT
        t.id,
        t.name::TEXT,
        t.description,
        th.parent_tag_id as parent_id,
        tp.level + 1 as level,
        tp.path || t.id as path,
        tp.full_path || ' > ' || t.name::TEXT as full_path
    FROM tags t
    INNER JOIN tag_hierarchy th ON t.id = th.child_tag_id
    INNER JOIN tag_paths tp ON th.parent_tag_id = tp.id
    WHERE NOT (t.id = ANY(tp.path))  -- Prevent cycles
)
SELECT * FROM tag_paths
ORDER BY full_path;

-- 4. 태그 계층 관계 생성 함수
CREATE OR REPLACE FUNCTION create_tag_hierarchy(
    p_parent_tag_name TEXT,
    p_child_tag_name TEXT
)
RETURNS BOOLEAN AS $$
DECLARE
    v_parent_id UUID;
    v_child_id UUID;
BEGIN
    -- Get or create parent tag
    SELECT get_or_create_tag(p_parent_tag_name) INTO v_parent_id;

    -- Get or create child tag
    SELECT get_or_create_tag(p_child_tag_name) INTO v_child_id;

    -- Prevent self-referencing
    IF v_parent_id = v_child_id THEN
        RAISE EXCEPTION 'Cannot create hierarchy where parent and child are the same';
    END IF;

    -- Create hierarchy relationship
    INSERT INTO tag_hierarchy (parent_tag_id, child_tag_id)
    VALUES (v_parent_id, v_child_id)
    ON CONFLICT (parent_tag_id, child_tag_id) DO NOTHING;

    RETURN TRUE;
END;
$$ LANGUAGE plpgsql;

-- 5. 태그의 모든 자식 조회 함수 (재귀)
CREATE OR REPLACE FUNCTION get_tag_descendants(
    p_tag_name TEXT,
    p_max_depth INT DEFAULT 10
)
RETURNS TABLE (
    tag_id UUID,
    tag_name TEXT,
    level INT,
    path TEXT
) AS $$
DECLARE
    v_tag_id UUID;
BEGIN
    -- Get tag ID
    SELECT id INTO v_tag_id
    FROM tags
    WHERE name = p_tag_name;

    IF v_tag_id IS NULL THEN
        RAISE EXCEPTION 'Tag not found: %', p_tag_name;
    END IF;

    -- Return all descendants
    RETURN QUERY
    WITH RECURSIVE descendants AS (
        -- Base case: the tag itself
        SELECT
            v_tag_id as id,
            p_tag_name::TEXT as name,
            0 as lvl,
            p_tag_name::TEXT as pth

        UNION ALL

        -- Recursive case: children
        SELECT
            t.id,
            t.name::TEXT,
            d.lvl + 1,
            d.pth || ' > ' || t.name::TEXT
        FROM tags t
        INNER JOIN tag_hierarchy th ON t.id = th.child_tag_id
        INNER JOIN descendants d ON th.parent_tag_id = d.id
        WHERE d.lvl < p_max_depth
    )
    SELECT id, name, lvl, pth FROM descendants;
END;
$$ LANGUAGE plpgsql;

-- 6. 태그의 모든 부모 조회 함수 (역방향 재귀)
CREATE OR REPLACE FUNCTION get_tag_ancestors(
    p_tag_name TEXT
)
RETURNS TABLE (
    tag_id UUID,
    tag_name TEXT,
    level INT,
    path TEXT
) AS $$
DECLARE
    v_tag_id UUID;
BEGIN
    -- Get tag ID
    SELECT id INTO v_tag_id
    FROM tags
    WHERE name = p_tag_name;

    IF v_tag_id IS NULL THEN
        RAISE EXCEPTION 'Tag not found: %', p_tag_name;
    END IF;

    -- Return all ancestors
    RETURN QUERY
    WITH RECURSIVE ancestors AS (
        -- Base case: the tag itself
        SELECT
            v_tag_id as id,
            p_tag_name::TEXT as name,
            0 as lvl,
            p_tag_name::TEXT as pth

        UNION ALL

        -- Recursive case: parents
        SELECT
            t.id,
            t.name::TEXT,
            a.lvl + 1,
            t.name::TEXT || ' > ' || a.pth
        FROM tags t
        INNER JOIN tag_hierarchy th ON t.id = th.parent_tag_id
        INNER JOIN ancestors a ON th.child_tag_id = a.id
    )
    SELECT id, name, lvl, pth FROM ancestors
    ORDER BY lvl DESC;
END;
$$ LANGUAGE plpgsql;

-- 7. 계층 검색 함수 (부모 태그로 검색하면 자식 태그 문서도 포함)
CREATE OR REPLACE FUNCTION search_documents_by_tag_hierarchy(
    p_tag_name TEXT,
    p_include_descendants BOOLEAN DEFAULT TRUE,
    p_limit INT DEFAULT 9999
)
RETURNS TABLE (
    document_id UUID,
    document_title TEXT,
    matched_tag TEXT,
    tag_level INT
) AS $$
DECLARE
    v_tag_ids UUID[];
BEGIN
    -- Get all relevant tag IDs
    IF p_include_descendants THEN
        -- Include tag and all its descendants
        SELECT ARRAY_AGG(tag_id)
        INTO v_tag_ids
        FROM get_tag_descendants(p_tag_name);
    ELSE
        -- Only the tag itself
        SELECT ARRAY[id]
        INTO v_tag_ids
        FROM tags
        WHERE name = p_tag_name;
    END IF;

    -- Search documents with these tags
    RETURN QUERY
    SELECT
        d.id as document_id,
        d.title as document_title,
        t.name as matched_tag,
        COALESCE(
            (SELECT level FROM get_tag_descendants(p_tag_name) WHERE tag_id = t.id),
            0
        ) as tag_level
    FROM documents d
    INNER JOIN document_tags dt ON d.id = dt.document_id
    INNER JOIN tags t ON dt.tag_id = t.id
    WHERE t.id = ANY(v_tag_ids)
    ORDER BY tag_level, d.created_at DESC
    LIMIT p_limit;
END;
$$ LANGUAGE plpgsql;

-- 8. 기본 태그 계층 구조 초기화 함수
CREATE OR REPLACE FUNCTION initialize_default_tag_hierarchy()
RETURNS VOID AS $$
BEGIN
    -- 회사 문서 계층
    PERFORM create_tag_hierarchy('회사문서', '사규집');
    PERFORM create_tag_hierarchy('회사문서', '회의록');
    PERFORM create_tag_hierarchy('회사문서', '보고서');
    PERFORM create_tag_hierarchy('회사문서', '공지사항');

    -- 기술 문서 계층
    PERFORM create_tag_hierarchy('기술문서', '코드');
    PERFORM create_tag_hierarchy('기술문서', '매뉴얼');
    PERFORM create_tag_hierarchy('기술문서', 'API');

    -- 프로그래밍 언어 계층
    PERFORM create_tag_hierarchy('코드', 'JavaScript');
    PERFORM create_tag_hierarchy('코드', 'Python');
    PERFORM create_tag_hierarchy('코드', 'React');

    -- 업무 관련 계층
    PERFORM create_tag_hierarchy('인사', '채용');
    PERFORM create_tag_hierarchy('인사', '퇴사');
    PERFORM create_tag_hierarchy('인사', '평가');
    PERFORM create_tag_hierarchy('인사', '급여');

    RAISE NOTICE 'Default tag hierarchy initialized successfully';
END;
$$ LANGUAGE plpgsql;

-- 9. 태그 통계 뷰 (계층 포함)
CREATE OR REPLACE VIEW tag_statistics AS
SELECT
    t.id,
    t.name,
    t.description,
    COUNT(DISTINCT dt.document_id) as document_count,
    (SELECT COUNT(*) FROM tag_hierarchy WHERE parent_tag_id = t.id) as child_count,
    (SELECT COUNT(*) FROM tag_hierarchy WHERE child_tag_id = t.id) as parent_count,
    CASE
        WHEN EXISTS (SELECT 1 FROM tag_hierarchy WHERE child_tag_id = t.id) THEN FALSE
        ELSE TRUE
    END as is_root_tag
FROM tags t
LEFT JOIN document_tags dt ON t.id = dt.tag_id
GROUP BY t.id, t.name, t.description
ORDER BY document_count DESC;

-- =====================================================
-- 사용 예시 (주석)
-- =====================================================

-- 기본 태그 계층 초기화:
-- SELECT initialize_default_tag_hierarchy();

-- 새 계층 관계 생성:
-- SELECT create_tag_hierarchy('회사문서', '업무일지');

-- 태그의 모든 하위 태그 조회:
-- SELECT * FROM get_tag_descendants('회사문서');

-- 태그의 모든 상위 태그 조회:
-- SELECT * FROM get_tag_ancestors('JavaScript');

-- 계층 검색 (부모 태그로 검색 시 자식 태그 문서도 포함):
-- SELECT * FROM search_documents_by_tag_hierarchy('회사문서', TRUE, 100);

-- 태그 트리 전체 보기:
-- SELECT * FROM tag_tree;

-- 태그 통계:
-- SELECT * FROM tag_statistics;
