-- 03: Toxic-flow stratification by EVM transaction_index (top-of-block MEV/arb vs rest-of-block).
WITH base AS (
    SELECT
        p.label AS pool_label,
        p.fee_bps,
        CASE
            WHEN s.tx_index <= 3  THEN 'top_of_block (0-3)'
            WHEN s.tx_index <= 10 THEN 'mid_block (4-10)'
            ELSE 'rest_of_block (>10)'
        END AS block_slot,
        CASE
            WHEN s.tx_index <= 3  THEN 1
            WHEN s.tx_index <= 10 THEN 2
            ELSE 3
        END AS slot_order,
        s.notional_usdc,
        s.taker_side,
        s.exec_price_usdc,
        (
            SELECT f5.post_price_usdc
            FROM swaps f5
            WHERE f5.pool_address = s.pool_address
              AND f5.block_number >= s.block_number + 5
            ORDER BY f5.block_number ASC, f5.log_index ASC
            LIMIT 1
        ) AS price_plus_5b,
        c1.close_price AS cex_plus_1m
    FROM swaps s
    JOIN pools p  ON p.pool_address = s.pool_address
    JOIN blocks b ON b.block_number = s.block_number
    LEFT JOIN cex_prices c1
        ON c1.symbol = 'ETHUSDC'
       AND c1.minute_ts = ((b.timestamp / 60) * 60) + 60
),
pool_totals AS (
    SELECT pool_label, SUM(notional_usdc) AS pool_volume_usdc
    FROM base
    GROUP BY pool_label
),
scored AS (
    SELECT
        b.*,
        CASE WHEN b.price_plus_5b IS NOT NULL
             THEN -b.taker_side * (b.price_plus_5b - b.exec_price_usdc) / b.exec_price_usdc * 10000.0
        END AS lp_net_5b_bps,
        CASE WHEN b.cex_plus_1m IS NOT NULL
             THEN -b.taker_side * (b.cex_plus_1m - b.exec_price_usdc) / b.exec_price_usdc * 10000.0
        END AS lp_net_cex_1m_bps
    FROM base b
)
SELECT
    s.pool_label,
    s.block_slot,
    COUNT(*) AS swap_count,
    ROUND(SUM(s.notional_usdc), 2) AS volume_usdc,
    ROUND(100.0 * SUM(s.notional_usdc) / NULLIF(pt.pool_volume_usdc, 0), 1) AS volume_share_pct,
    ROUND(
        SUM(CASE WHEN s.lp_net_5b_bps IS NOT NULL THEN s.lp_net_5b_bps * s.notional_usdc ELSE 0 END)
        / NULLIF(SUM(CASE WHEN s.lp_net_5b_bps IS NOT NULL THEN s.notional_usdc ELSE 0 END), 0),
        2
    ) AS vw_lp_net_5b_bps,
    ROUND(
        SUM(CASE WHEN s.lp_net_cex_1m_bps IS NOT NULL THEN s.lp_net_cex_1m_bps * s.notional_usdc ELSE 0 END)
        / NULLIF(SUM(CASE WHEN s.lp_net_cex_1m_bps IS NOT NULL THEN s.notional_usdc ELSE 0 END), 0),
        2
    ) AS vw_lp_net_cex_1m_bps
FROM scored s
JOIN pool_totals pt ON pt.pool_label = s.pool_label
GROUP BY s.pool_label, s.block_slot, s.slot_order, pt.pool_volume_usdc
ORDER BY s.pool_label ASC, s.slot_order ASC;
