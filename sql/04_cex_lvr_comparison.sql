-- 04: CEX-referenced LVR / adverse selection and Net LP P&L comparison (5 bps vs 30 bps).
WITH joined AS (
    SELECT
        p.label AS pool_label,
        p.fee_bps,
        s.notional_usdc,
        s.fee_usdc,
        s.taker_side,
        s.exec_price_usdc,
        c0.close_price AS cex_t0,
        c1.close_price AS cex_1m,
        c5.close_price AS cex_5m
    FROM swaps s
    JOIN pools p  ON p.pool_address = s.pool_address
    JOIN blocks b ON b.block_number = s.block_number
    LEFT JOIN cex_prices c0
        ON c0.symbol = 'ETHUSDC'
       AND c0.minute_ts = (b.timestamp / 60) * 60
    LEFT JOIN cex_prices c1
        ON c1.symbol = 'ETHUSDC'
       AND c1.minute_ts = ((b.timestamp / 60) * 60) + 60
    LEFT JOIN cex_prices c5
        ON c5.symbol = 'ETHUSDC'
       AND c5.minute_ts = ((b.timestamp / 60) * 60) + 300
),
scored AS (
    SELECT
        pool_label,
        fee_bps,
        notional_usdc,
        fee_usdc,
        CASE WHEN cex_t0 IS NOT NULL
             THEN -taker_side * (cex_t0 - exec_price_usdc) / exec_price_usdc * 10000.0
        END AS lp_net_t0_bps,
        CASE WHEN cex_1m IS NOT NULL
             THEN -taker_side * (cex_1m - exec_price_usdc) / exec_price_usdc * 10000.0
        END AS lp_net_1m_bps,
        CASE WHEN cex_5m IS NOT NULL
             THEN -taker_side * (cex_5m - exec_price_usdc) / exec_price_usdc * 10000.0
        END AS lp_net_5m_bps
    FROM joined
)
SELECT
    pool_label,
    fee_bps,
    COUNT(*) AS total_swaps,
    SUM(CASE WHEN lp_net_1m_bps IS NOT NULL THEN 1 ELSE 0 END) AS cex_matched_swaps,
    ROUND(SUM(notional_usdc), 2) AS total_volume_usdc,
    ROUND(SUM(fee_usdc), 2) AS gross_fee_usdc,
    ROUND(
        SUM(CASE WHEN lp_net_t0_bps IS NOT NULL THEN lp_net_t0_bps * notional_usdc ELSE 0 END)
        / NULLIF(SUM(CASE WHEN lp_net_t0_bps IS NOT NULL THEN notional_usdc ELSE 0 END), 0),
        2
    ) AS vw_lp_net_t0_bps,
    ROUND(
        SUM(CASE WHEN lp_net_1m_bps IS NOT NULL THEN lp_net_1m_bps * notional_usdc ELSE 0 END)
        / NULLIF(SUM(CASE WHEN lp_net_1m_bps IS NOT NULL THEN notional_usdc ELSE 0 END), 0),
        2
    ) AS vw_lp_net_1m_bps,
    ROUND(
        SUM(CASE WHEN lp_net_5m_bps IS NOT NULL THEN lp_net_5m_bps * notional_usdc ELSE 0 END)
        / NULLIF(SUM(CASE WHEN lp_net_5m_bps IS NOT NULL THEN notional_usdc ELSE 0 END), 0),
        2
    ) AS vw_lp_net_5m_bps,
    ROUND(
        SUM(CASE WHEN lp_net_1m_bps IS NOT NULL THEN (lp_net_1m_bps / 10000.0) * notional_usdc ELSE 0 END),
        2
    ) AS est_net_lp_pnl_1m_usdc,
    ROUND(
        100.0 * SUM(CASE WHEN lp_net_1m_bps < 0 THEN notional_usdc ELSE 0 END)
        / NULLIF(SUM(CASE WHEN lp_net_1m_bps IS NOT NULL THEN notional_usdc ELSE 0 END), 0),
        1
    ) AS toxic_volume_share_1m_pct
FROM scored
GROUP BY pool_label, fee_bps
ORDER BY fee_bps ASC;
