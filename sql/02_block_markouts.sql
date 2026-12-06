-- 02: DEX block-horizon LP markouts (+1, +5, +25 blocks) using exact fill price vs future pool mid.
-- Sign convention:
--   taker_side = +1 (taker buys ETH, LP sells ETH), -1 (taker sells ETH, LP buys ETH).
--   lp_net_markout_bps = -taker_side * (p_future - exec_price_usdc) / exec_price_usdc * 10000
--   Because exec_price_usdc already embeds the swap fee paid by the taker, lp_net_markout_bps
--   is the LP's net markout (fee minus adverse selection). Positive = profitable LP flow.
WITH future_prices AS (
    SELECT
        s.pool_address,
        p.label AS pool_label,
        p.fee_bps,
        s.block_number,
        s.log_index,
        s.notional_usdc,
        s.taker_side,
        s.exec_price_usdc,
        (
            SELECT f1.post_price_usdc
            FROM swaps f1
            WHERE f1.pool_address = s.pool_address
              AND f1.block_number >= s.block_number + 1
            ORDER BY f1.block_number ASC, f1.log_index ASC
            LIMIT 1
        ) AS price_plus_1b,
        (
            SELECT f5.post_price_usdc
            FROM swaps f5
            WHERE f5.pool_address = s.pool_address
              AND f5.block_number >= s.block_number + 5
            ORDER BY f5.block_number ASC, f5.log_index ASC
            LIMIT 1
        ) AS price_plus_5b,
        (
            SELECT f25.post_price_usdc
            FROM swaps f25
            WHERE f25.pool_address = s.pool_address
              AND f25.block_number >= s.block_number + 25
            ORDER BY f25.block_number ASC, f25.log_index ASC
            LIMIT 1
        ) AS price_plus_25b
    FROM swaps s
    JOIN pools p ON p.pool_address = s.pool_address
),
scored AS (
    SELECT
        pool_label,
        fee_bps,
        notional_usdc,
        CASE WHEN price_plus_1b IS NOT NULL
             THEN -taker_side * (price_plus_1b - exec_price_usdc) / exec_price_usdc * 10000.0
        END AS lp_net_1b_bps,
        CASE WHEN price_plus_5b IS NOT NULL
             THEN -taker_side * (price_plus_5b - exec_price_usdc) / exec_price_usdc * 10000.0
        END AS lp_net_5b_bps,
        CASE WHEN price_plus_25b IS NOT NULL
             THEN -taker_side * (price_plus_25b - exec_price_usdc) / exec_price_usdc * 10000.0
        END AS lp_net_25b_bps
    FROM future_prices
)
SELECT
    pool_label,
    fee_bps,
    COUNT(*) AS total_swaps,
    ROUND(SUM(notional_usdc), 2) AS total_volume_usdc,
    ROUND(
        SUM(CASE WHEN lp_net_1b_bps IS NOT NULL THEN lp_net_1b_bps * notional_usdc ELSE 0 END)
        / NULLIF(SUM(CASE WHEN lp_net_1b_bps IS NOT NULL THEN notional_usdc ELSE 0 END), 0),
        2
    ) AS vw_lp_net_1b_bps,
    ROUND(
        SUM(CASE WHEN lp_net_5b_bps IS NOT NULL THEN lp_net_5b_bps * notional_usdc ELSE 0 END)
        / NULLIF(SUM(CASE WHEN lp_net_5b_bps IS NOT NULL THEN notional_usdc ELSE 0 END), 0),
        2
    ) AS vw_lp_net_5b_bps,
    ROUND(
        SUM(CASE WHEN lp_net_25b_bps IS NOT NULL THEN lp_net_25b_bps * notional_usdc ELSE 0 END)
        / NULLIF(SUM(CASE WHEN lp_net_25b_bps IS NOT NULL THEN notional_usdc ELSE 0 END), 0),
        2
    ) AS vw_lp_net_25b_bps,
    ROUND(
        fee_bps - (
            SUM(CASE WHEN lp_net_25b_bps IS NOT NULL THEN lp_net_25b_bps * notional_usdc ELSE 0 END)
            / NULLIF(SUM(CASE WHEN lp_net_25b_bps IS NOT NULL THEN notional_usdc ELSE 0 END), 0)
        ),
        2
    ) AS vw_adverse_selection_25b_bps
FROM scored
GROUP BY pool_label, fee_bps
ORDER BY fee_bps ASC;
