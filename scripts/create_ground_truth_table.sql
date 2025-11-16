-- Ground Truth 테이블 생성
-- Phase 2.5: 수동 라벨링 결과 저장

-- 1. Ground Truth 테이블 생성
CREATE TABLE IF NOT EXISTS classification_ground_truth (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    document_id uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    correct_category varchar(50) NOT NULL,  -- 계약서, 회의록, 보고서, 규정, 매뉴얼, 계획, 명세, 제안
    confidence int CHECK (confidence BETWEEN 1 AND 5),  -- 1(낮음) ~ 5(높음)
    notes text,
    verified_by varchar(100),
    verified_at timestamp DEFAULT now(),

    -- 중복 방지
    UNIQUE(document_id)
);

-- 2. 인덱스 생성
CREATE INDEX IF NOT EXISTS idx_ground_truth_document
    ON classification_ground_truth(document_id);

CREATE INDEX IF NOT EXISTS idx_ground_truth_category
    ON classification_ground_truth(correct_category);

-- 3. 주석 추가
COMMENT ON TABLE classification_ground_truth IS
    'Phase 2.5에서 생성된 Ground Truth 데이터. 31개 계약서 문서의 수동 검증 결과';

COMMENT ON COLUMN classification_ground_truth.correct_category IS
    '올바른 카테고리: 계약서, 회의록, 보고서, 규정, 매뉴얼, 계획, 명세, 제안 중 하나';

COMMENT ON COLUMN classification_ground_truth.confidence IS
    '확신도: 1(매우 낮음), 2(낮음), 3(보통), 4(높음), 5(매우 높음)';

-- 4. RLS 정책 (documents 테이블과 동일하게 적용)
ALTER TABLE classification_ground_truth ENABLE ROW LEVEL SECURITY;

-- 개인 사용자 정책
CREATE POLICY "Enable read access for authenticated users"
    ON classification_ground_truth FOR SELECT
    USING (auth.uid() IS NOT NULL);

CREATE POLICY "Enable insert for authenticated users"
    ON classification_ground_truth FOR INSERT
    WITH CHECK (auth.uid() IS NOT NULL);

CREATE POLICY "Enable update for authenticated users"
    ON classification_ground_truth FOR UPDATE
    USING (auth.uid() IS NOT NULL);

-- 5. 헬퍼 뷰: Ground Truth와 현재 분류 비교
CREATE OR REPLACE VIEW classification_comparison AS
SELECT
    d.id,
    d.title,
    -- 현재 분류 추출 (제목의 prefix)
    CASE
        WHEN d.title ~ '^\[.*?\]' THEN
            substring(d.title from '^\[([^\]]+)\]')
        ELSE
            'UNCLASSIFIED'
    END as current_category,
    gt.correct_category,
    gt.confidence,
    gt.notes,
    -- 분류 일치 여부
    CASE
        WHEN d.title ~ '^\[.*?\]' AND
             substring(d.title from '^\[([^\]]+)\]') = gt.correct_category
        THEN true
        ELSE false
    END as is_correct
FROM documents d
JOIN classification_ground_truth gt ON d.id = gt.document_id;

COMMENT ON VIEW classification_comparison IS
    '현재 분류와 Ground Truth 비교 뷰. 정확도 측정에 사용';

-- 6. 정확도 계산 함수
CREATE OR REPLACE FUNCTION calculate_classification_accuracy()
RETURNS TABLE (
    total_docs bigint,
    correct_docs bigint,
    incorrect_docs bigint,
    unclassified_docs bigint,
    accuracy numeric
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        COUNT(*) as total_docs,
        COUNT(*) FILTER (WHERE is_correct = true) as correct_docs,
        COUNT(*) FILTER (WHERE is_correct = false AND current_category != 'UNCLASSIFIED') as incorrect_docs,
        COUNT(*) FILTER (WHERE current_category = 'UNCLASSIFIED') as unclassified_docs,
        ROUND(
            COUNT(*) FILTER (WHERE is_correct = true)::numeric /
            NULLIF(COUNT(*), 0) * 100,
            2
        ) as accuracy
    FROM classification_comparison;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION calculate_classification_accuracy IS
    'Ground Truth 기반 현재 분류 정확도 계산';

-- 7. 카테고리별 정밀도/재현율 계산 함수
CREATE OR REPLACE FUNCTION calculate_category_metrics(target_category varchar)
RETURNS TABLE (
    category varchar,
    true_positives bigint,
    false_positives bigint,
    false_negatives bigint,
    precision numeric,
    recall numeric,
    f1_score numeric
) AS $$
DECLARE
    tp bigint;
    fp bigint;
    fn bigint;
    prec numeric;
    rec numeric;
BEGIN
    -- True Positives: 현재도 target이고 정답도 target
    SELECT COUNT(*) INTO tp
    FROM classification_comparison
    WHERE current_category = target_category
      AND correct_category = target_category;

    -- False Positives: 현재는 target이지만 정답은 아님
    SELECT COUNT(*) INTO fp
    FROM classification_comparison
    WHERE current_category = target_category
      AND correct_category != target_category;

    -- False Negatives: 정답은 target이지만 현재는 아님
    SELECT COUNT(*) INTO fn
    FROM classification_comparison
    WHERE current_category != target_category
      AND correct_category = target_category;

    -- Precision = TP / (TP + FP)
    prec := CASE
        WHEN (tp + fp) > 0 THEN ROUND(tp::numeric / (tp + fp) * 100, 2)
        ELSE 0
    END;

    -- Recall = TP / (TP + FN)
    rec := CASE
        WHEN (tp + fn) > 0 THEN ROUND(tp::numeric / (tp + fn) * 100, 2)
        ELSE 0
    END;

    RETURN QUERY
    SELECT
        target_category as category,
        tp as true_positives,
        fp as false_positives,
        fn as false_negatives,
        prec as precision,
        rec as recall,
        CASE
            WHEN (prec + rec) > 0 THEN ROUND(2 * prec * rec / (prec + rec), 2)
            ELSE 0
        END as f1_score;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION calculate_category_metrics IS
    '특정 카테고리의 정밀도(Precision), 재현율(Recall), F1 점수 계산';

-- 사용 예시:
-- SELECT * FROM calculate_classification_accuracy();
-- SELECT * FROM calculate_category_metrics('계약서');
