# Uniswap v3 Microstructure Analysis Report

- Block range: `26571341` to `26572339`
- Total decoded swaps: `1930`
- CEX reference 1m candles: `203`

## CEX-Referenced LVR & Net LP P&L (5 bps vs 30 bps)
| pool_label | fee_bps | total_swaps | cex_matched_swaps | total_volume_usdc | gross_fee_usdc | vw_lp_net_t0_bps | vw_lp_net_1m_bps | vw_lp_net_5m_bps | est_net_lp_pnl_1m_usdc | toxic_volume_share_1m_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ETH-USDC-5bps | 5.0 | 1612 | 1612 | 9444422.43 | 4722.21 | 3.39 | 2.69 | 5.47 | 2542.34 | 47.1 |
| ETH-USDC-30bps | 30.0 | 318 | 318 | 13872456.72 | 41617.37 | 20.21 | 17.54 | 20.1 | 24328.33 | 36.0 |

## Block-Horizon LP Markouts (+1, +5, +25 Blocks)
| pool_label | fee_bps | total_swaps | total_volume_usdc | vw_lp_net_1b_bps | vw_lp_net_5b_bps | vw_lp_net_25b_bps | vw_adverse_selection_25b_bps |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ETH-USDC-5bps | 5.0 | 1612 | 9444422.43 | 4.14 | 3.32 | 5.03 | -0.03 |
| ETH-USDC-30bps | 30.0 | 318 | 13872456.72 | 23.87 | 21.53 | 16.12 | 13.88 |

## Toxic-Flow Stratification by EVM tx_index
| pool_label | block_slot | swap_count | volume_usdc | volume_share_pct | vw_lp_net_5b_bps | vw_lp_net_cex_1m_bps |
| --- | --- | --- | --- | --- | --- | --- |
| ETH-USDC-30bps | top_of_block (0-3) | 13 | 606330.94 | 4.4 | 27.96 | 20.21 |
| ETH-USDC-30bps | mid_block (4-10) | 15 | 425469.61 | 3.1 | 20.83 | 11.7 |
| ETH-USDC-30bps | rest_of_block (>10) | 290 | 12840656.17 | 92.6 | 21.25 | 17.6 |
| ETH-USDC-5bps | top_of_block (0-3) | 96 | 961697.81 | 10.2 | 8.35 | 7.31 |
| ETH-USDC-5bps | mid_block (4-10) | 125 | 611676.95 | 6.5 | -1.02 | -0.95 |
| ETH-USDC-5bps | rest_of_block (>10) | 1391 | 7871047.67 | 83.3 | 3.04 | 2.41 |

## Hourly Volume & Gross Fee Revenue
| pool_label | fee_bps | hour_utc | swap_count | volume_usdc | gross_fee_usdc | avg_swap_usdc |
| --- | --- | --- | --- | --- | --- | --- |
| ETH-USDC-5bps | 5.0 | 2026-12-06 13:00 | 374 | 2250421.3 | 1125.21 | 6017.17 |
| ETH-USDC-30bps | 30.0 | 2026-12-06 13:00 | 53 | 1614192.65 | 4842.58 | 30456.47 |
| ETH-USDC-5bps | 5.0 | 2026-12-06 14:00 | 526 | 3191140.47 | 1595.57 | 6066.81 |
| ETH-USDC-30bps | 30.0 | 2026-12-06 14:00 | 102 | 3479832.41 | 10439.5 | 34116.0 |
| ETH-USDC-5bps | 5.0 | 2026-12-06 15:00 | 465 | 2666264.39 | 1333.13 | 5733.9 |
| ETH-USDC-30bps | 30.0 | 2026-12-06 15:00 | 133 | 6809913.47 | 20429.74 | 51202.36 |
| ETH-USDC-5bps | 5.0 | 2026-12-06 16:00 | 247 | 1336596.27 | 668.3 | 5411.32 |
| ETH-USDC-30bps | 30.0 | 2026-12-06 16:00 | 30 | 1968518.19 | 5905.55 | 65617.27 |
