# Liquidity Deployment Brief: Uniswap v3 ETH/USDC (5 bps vs 30 bps)

## Executive Verdict
Across blocks 26571341 to 26572339 (1930 decoded swaps, 203 CEX candles), the higher-performing fee tier on CEX-referenced +1m LP net markout is ETH-USDC-30bps at 17.54 bps (estimated net LP P&L 24328.33 USDC on 13872456.72 USDC volume). Recommendation: SELECTIVE DEPLOYMENT.

## Pool-Level Fee Revenue vs CEX-Referenced Markouts
- ETH-USDC-5bps (5.0 bps fee): 1612 swaps, 9444422.43 USDC volume, 4722.21 USDC gross fees, CEX +1m LP net markout 2.69 bps (+5m: 5.47 bps), estimated +1m net LP P&L 2542.34 USDC, toxic volume share 47.1%.
- ETH-USDC-30bps (30.0 bps fee): 318 swaps, 13872456.72 USDC volume, 41617.37 USDC gross fees, CEX +1m LP net markout 17.54 bps (+5m: 20.1 bps), estimated +1m net LP P&L 24328.33 USDC, toxic volume share 36.0%.

## DEX Block-Horizon Markouts (+1, +5, +25 Blocks)
- ETH-USDC-5bps: +1 block 4.14 bps, +5 blocks 3.32 bps, +25 blocks 5.03 bps (implied +25b adverse selection -0.03 bps).
- ETH-USDC-30bps: +1 block 23.87 bps, +5 blocks 21.53 bps, +25 blocks 16.12 bps (implied +25b adverse selection 13.88 bps).

## Top-of-Block MEV vs Rest-of-Block Flow (tx_index)
- ETH-USDC-30bps | top_of_block (0-3): 13 swaps (4.4% of pool volume, 606330.94 USDC), +5b LP net markout 27.96 bps, CEX +1m LP net markout 20.21 bps.
- ETH-USDC-30bps | mid_block (4-10): 15 swaps (3.1% of pool volume, 425469.61 USDC), +5b LP net markout 20.83 bps, CEX +1m LP net markout 11.7 bps.
- ETH-USDC-30bps | rest_of_block (>10): 290 swaps (92.6% of pool volume, 12840656.17 USDC), +5b LP net markout 21.25 bps, CEX +1m LP net markout 17.6 bps.
- ETH-USDC-5bps | top_of_block (0-3): 96 swaps (10.2% of pool volume, 961697.81 USDC), +5b LP net markout 8.35 bps, CEX +1m LP net markout 7.31 bps.
- ETH-USDC-5bps | mid_block (4-10): 125 swaps (6.5% of pool volume, 611676.95 USDC), +5b LP net markout -1.02 bps, CEX +1m LP net markout -0.95 bps.
- ETH-USDC-5bps | rest_of_block (>10): 1391 swaps (83.3% of pool volume, 7871047.67 USDC), +5b LP net markout 3.04 bps, CEX +1m LP net markout 2.41 bps.

## Desk Takeaway
In this sample, the weakest flow bucket on CEX +1m markout is ETH-USDC-5bps | mid_block (4-10) at -0.95 bps. Headline gross fee revenue overstates realised LP returns once adverse selection is measured against CEX reference prices; any active quoting or range-management decision should evaluate multi-week windows across volatile CEX regimes rather than extrapolating from a single short block range.
