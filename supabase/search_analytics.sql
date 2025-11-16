-- =====================================================
-- SBDB Search Analytics System
-- 검색 로그 및 분석 시스템
-- =====================================================

-- 1. 검색 로그 테이블 생성
CREATE TABLE IF NOT EXISTS search_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    query TEXT NOT NULL,
    normalized_query TEXT,  -- 정규화된 검색어 (공백 제거 등)
    db_name TEXT,  -- 어느 DB에서 검색했는지
    results_count INT NOT NULL DEFAULT 0,
    top_result_id UUID REFERENCES documents(id) ON DELETE SET NULL,
    top_similarity FLOAT,  -- 최상위 결과의 유사도
    avg_similarity FLOAT,  -- 평균 유사도
    threshold_used FLOAT DEFAULT 0.3,  -- 사용된 threshold
    search_duration_ms INT,  -- 검색 소요 시간 (밀리초)
    use_embedding BOOLEAN DEFAULT TRUE,  -- 벡터 검색 사용 여부
    tag_filter TEXT,  -- 태그 필터 사용 여부
    user_agent TEXT,  -- CLI vs Web 구분
    timestamp TIMESTAMP DEFAULT NOW(),
    created_at TIMESTAMP DEFAULT NOW()
);

-- 인덱스 생성 (성능 최적화)
CREATE INDEX IF NOT EXISTS idx_search_logs_query ON search_logs(query);
CREATE INDEX IF NOT EXISTS idx_search_logs_timestamp ON search_logs(timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_search_logs_results_count ON search_logs(results_count);
CREATE INDEX IF NOT EXISTS idx_search_logs_db_name ON search_logs(db_name);

-- 2. 검색 결과 없는 쿼리 분석 뷰
CREATE OR REPLACE VIEW search_no_results AS
SELECT
    query,
    COUNT(*) as search_count,
    MAX(timestamp) as last_searched,
    db_name
FROM search_logs
WHERE results_count = 0
GROUP BY query, db_name
ORDER BY search_count DESC, last_searched DESC;

-- 3. 인기 검색어 뷰
CREATE OR REPLACE VIEW search_popular_queries AS
SELECT
    query,
    COUNT(*) as search_count,
    AVG(results_count) as avg_results,
    AVG(top_similarity) as avg_top_similarity,
    MAX(timestamp) as last_searched,
    db_name
FROM search_logs
WHERE results_count > 0
GROUP BY query, db_name
ORDER BY search_count DESC
LIMIT 100;

-- 4. 낮은 품질 검색 결과 분석 뷰
CREATE OR REPLACE VIEW search_low_quality AS
SELECT
    query,
    COUNT(*) as search_count,
    AVG(top_similarity) as avg_similarity,
    MAX(timestamp) as last_searched,
    db_name
FROM search_logs
WHERE results_count > 0 AND top_similarity < 0.3
GROUP BY query, db_name
ORDER BY search_count DESC;

-- 5. 일간 검색 통계 뷰
CREATE OR REPLACE VIEW search_daily_stats AS
SELECT
    DATE(timestamp) as date,
    db_name,
    COUNT(*) as total_searches,
    COUNT(CASE WHEN results_count = 0 THEN 1 END) as no_result_searches,
    COUNT(CASE WHEN results_count > 0 THEN 1 END) as successful_searches,
    AVG(results_count) as avg_results,
    AVG(top_similarity) as avg_similarity,
    AVG(search_duration_ms) as avg_duration_ms
FROM search_logs
GROUP BY DATE(timestamp), db_name
ORDER BY date DESC;

-- 6. 검색 로그 저장 함수 (RPC)
CREATE OR REPLACE FUNCTION log_search(
    p_query TEXT,
    p_normalized_query TEXT DEFAULT NULL,
    p_db_name TEXT DEFAULT NULL,
    p_results_count INT DEFAULT 0,
    p_top_result_id UUID DEFAULT NULL,
    p_top_similarity FLOAT DEFAULT NULL,
    p_avg_similarity FLOAT DEFAULT NULL,
    p_threshold_used FLOAT DEFAULT 0.3,
    p_search_duration_ms INT DEFAULT NULL,
    p_use_embedding BOOLEAN DEFAULT TRUE,
    p_tag_filter TEXT DEFAULT NULL,
    p_user_agent TEXT DEFAULT 'CLI'
)
RETURNS UUID AS $$
DECLARE
    v_log_id UUID;
BEGIN
    INSERT INTO search_logs (
        query,
        normalized_query,
        db_name,
        results_count,
        top_result_id,
        top_similarity,
        avg_similarity,
        threshold_used,
        search_duration_ms,
        use_embedding,
        tag_filter,
        user_agent
    ) VALUES (
        p_query,
        COALESCE(p_normalized_query, p_query),
        p_db_name,
        p_results_count,
        p_top_result_id,
        p_top_similarity,
        p_avg_similarity,
        p_threshold_used,
        p_search_duration_ms,
        p_use_embedding,
        p_tag_filter,
        p_user_agent
    )
    RETURNING id INTO v_log_id;

    RETURN v_log_id;
END;
$$ LANGUAGE plpgsql;

-- 7. 검색 분석 대시보드 함수
CREATE OR REPLACE FUNCTION get_search_analytics(
    p_days INT DEFAULT 30,
    p_db_name TEXT DEFAULT NULL
)
RETURNS JSON AS $$
DECLARE
    v_result JSON;
BEGIN
    SELECT json_build_object(
        'summary', (
            SELECT json_build_object(
                'total_searches', COUNT(*),
                'unique_queries', COUNT(DISTINCT query),
                'avg_results', AVG(results_count),
                'no_result_rate',
                    ROUND(COUNT(CASE WHEN results_count = 0 THEN 1 END)::NUMERIC / COUNT(*) * 100, 2),
                'avg_similarity', ROUND(AVG(top_similarity)::NUMERIC, 3)
            )
            FROM search_logs
            WHERE timestamp >= NOW() - (p_days || ' days')::INTERVAL
                AND (p_db_name IS NULL OR db_name = p_db_name)
        ),
        'top_queries', (
            SELECT json_agg(
                json_build_object(
                    'query', query,
                    'count', count,
                    'avg_similarity', avg_similarity
                )
            )
            FROM (
                SELECT
                    query,
                    COUNT(*) as count,
                    ROUND(AVG(top_similarity)::NUMERIC, 3) as avg_similarity
                FROM search_logs
                WHERE timestamp >= NOW() - (p_days || ' days')::INTERVAL
                    AND results_count > 0
                    AND (p_db_name IS NULL OR db_name = p_db_name)
                GROUP BY query
                ORDER BY count DESC
                LIMIT 10
            ) t
        ),
        'no_result_queries', (
            SELECT json_agg(
                json_build_object(
                    'query', query,
                    'count', count,
                    'last_searched', last_searched
                )
            )
            FROM (
                SELECT
                    query,
                    COUNT(*) as count,
                    MAX(timestamp) as last_searched
                FROM search_logs
                WHERE timestamp >= NOW() - (p_days || ' days')::INTERVAL
                    AND results_count = 0
                    AND (p_db_name IS NULL OR db_name = p_db_name)
                GROUP BY query
                ORDER BY count DESC
                LIMIT 10
            ) t
        ),
        'low_quality_searches', (
            SELECT json_agg(
                json_build_object(
                    'query', query,
                    'count', count,
                    'avg_similarity', avg_similarity
                )
            )
            FROM (
                SELECT
                    query,
                    COUNT(*) as count,
                    ROUND(AVG(top_similarity)::NUMERIC, 3) as avg_similarity
                FROM search_logs
                WHERE timestamp >= NOW() - (p_days || ' days')::INTERVAL
                    AND results_count > 0
                    AND top_similarity < 0.3
                    AND (p_db_name IS NULL OR db_name = p_db_name)
                GROUP BY query
                ORDER BY count DESC
                LIMIT 10
            ) t
        )
    ) INTO v_result;

    RETURN v_result;
END;
$$ LANGUAGE plpgsql;

-- 8. 검색 성능 모니터링 함수
CREATE OR REPLACE FUNCTION get_search_performance(
    p_hours INT DEFAULT 24,
    p_db_name TEXT DEFAULT NULL
)
RETURNS JSON AS $$
DECLARE
    v_result JSON;
BEGIN
    SELECT json_build_object(
        'period_hours', p_hours,
        'total_searches', COUNT(*),
        'avg_duration_ms', ROUND(AVG(search_duration_ms)::NUMERIC, 2),
        'max_duration_ms', MAX(search_duration_ms),
        'min_duration_ms', MIN(search_duration_ms),
        'avg_results', ROUND(AVG(results_count)::NUMERIC, 2),
        'embedding_usage_rate',
            ROUND(COUNT(CASE WHEN use_embedding THEN 1 END)::NUMERIC / COUNT(*) * 100, 2)
    ) INTO v_result
    FROM search_logs
    WHERE timestamp >= NOW() - (p_hours || ' hours')::INTERVAL
        AND (p_db_name IS NULL OR db_name = p_db_name);

    RETURN v_result;
END;
$$ LANGUAGE plpgsql;

-- 9. 데이터 정리 함수 (90일 이상 된 로그 삭제)
CREATE OR REPLACE FUNCTION cleanup_old_search_logs(
    p_days_to_keep INT DEFAULT 90
)
RETURNS INT AS $$
DECLARE
    v_deleted_count INT;
BEGIN
    DELETE FROM search_logs
    WHERE timestamp < NOW() - (p_days_to_keep || ' days')::INTERVAL;

    GET DIAGNOSTICS v_deleted_count = ROW_COUNT;

    RETURN v_deleted_count;
END;
$$ LANGUAGE plpgsql;

-- =====================================================
-- 사용 예시 (주석)
-- =====================================================

-- 검색 로그 저장:
-- SELECT log_search('React 성능', 'React성능', 'personal', 5, '문서ID', 0.87, 0.65);

-- 검색 분석 (최근 30일):
-- SELECT get_search_analytics(30);

-- 특정 DB 검색 분석:
-- SELECT get_search_analytics(30, 'company');

-- 검색 성능 모니터링 (최근 24시간):
-- SELECT get_search_performance(24);

-- 인기 검색어 조회:
-- SELECT * FROM search_popular_queries LIMIT 10;

-- 결과 없는 검색어 조회:
-- SELECT * FROM search_no_results LIMIT 10;

-- 낮은 품질 검색 조회:
-- SELECT * FROM search_low_quality LIMIT 10;

-- 일간 통계 조회:
-- SELECT * FROM search_daily_stats LIMIT 7;

-- 오래된 로그 정리 (90일 이전):
-- SELECT cleanup_old_search_logs(90);
