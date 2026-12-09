WITH deduplicated AS (
    SELECT
        prompt_id,
        task_type,
        model_name,
        is_correct,
        confidence,
        latency_ms,
        created_at,
        run_id,
        ROW_NUMBER() OVER (
            PARTITION BY prompt_id, model_name
            ORDER BY created_at DESC, run_id DESC
        ) AS rn
    FROM eval_logs
),
clean_logs AS (
    SELECT * FROM deduplicated WHERE rn = 1
)
SELECT
    a.prompt_id,
    a.task_type,
    a.is_correct AS a_correct,
    a.confidence AS a_conf,
    b.is_correct AS b_correct,
    b.confidence AS b_conf,
    CASE WHEN b.latency_ms IS NULL THEN 1 ELSE 0 END AS b_timeout
FROM clean_logs AS a
INNER JOIN clean_logs AS b
    ON a.prompt_id = b.prompt_id
WHERE a.model_name = $baseline
  AND b.model_name = $candidate
ORDER BY a.prompt_id;
