-- 01: Hourly swap volume, swap count, and gross LP fee revenue per pool.
WITH enriched AS (
    SELECT
        p.label AS pool_label,
        p.fee_bps,
        strftime('%Y-%m-%d %H:00', b.timestamp, 'unixepoch') AS hour_utc,
        s.notional_usdc,
        s.fee_usdc
    FROM swaps s
    JOIN pools p  ON p.pool_address = s.pool_address
    JOIN blocks b ON b.block_number = s.block_number
)
SELECT
    pool_label,
    fee_bps,
    hour_utc,
    COUNT(*)                              AS swap_count,
    ROUND(SUM(notional_usdc), 2)          AS volume_usdc,
    ROUND(SUM(fee_usdc), 2)               AS gross_fee_usdc,
    ROUND(AVG(notional_usdc), 2)          AS avg_swap_usdc
FROM enriched
GROUP BY pool_label, fee_bps, hour_utc
ORDER BY hour_utc ASC, fee_bps ASC;
