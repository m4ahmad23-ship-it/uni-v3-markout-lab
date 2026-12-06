// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "../src/SwapEmitter.sol";

/// @notice Minimal dependency-free test verifying Uniswap v3 Swap topic0 hash and ABI layout.
///         Run with `forge test` if Foundry is installed.
contract SwapEmitterTest {
    SwapEmitter internal emitter = new SwapEmitter();

    bytes32 internal constant EXPECTED_TOPIC0 =
        0xc42079f94a6350d7e6235f29174924f928cc2ac818eb64fed8004e115fbcca67;

    function testSwapTopic0MatchesUniswapV3() public view {
        require(emitter.SWAP_TOPIC0() == EXPECTED_TOPIC0, "topic0 mismatch");
    }

    function testEmitNegativeAmountsAndTick() public {
        emitter.emitSwap(
            address(0x1111111111111111111111111111111111111111),
            address(0x2222222222222222222222222222222222222222),
            int256(2500_000000),          // +2,500 USDC into pool
            int256(-1_000000000000000000), // -1 WETH out of pool
            uint160(1584563250285286751870879006720000),
            uint128(12000000000000000000),
            int24(-198080)
        );
    }
}
