// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Minimal Uniswap v3 Swap event emitter used to verify exact ABI log encoding
///         (topic0 signature hash, indexed address topics, and 5-word non-indexed data payload)
///         against the Python decoder in src/markout_lab/decoder.py.
contract SwapEmitter {
    event Swap(
        address indexed sender,
        address indexed recipient,
        int256 amount0,
        int256 amount1,
        uint160 sqrtPriceX96,
        uint128 liquidity,
        int24 tick
    );

    bytes32 public constant SWAP_TOPIC0 =
        keccak256("Swap(address,address,int256,int256,uint160,uint128,int24)");

    function emitSwap(
        address sender,
        address recipient,
        int256 amount0,
        int256 amount1,
        uint160 sqrtPriceX96,
        uint128 liquidity,
        int24 tick
    ) external {
        emit Swap(sender, recipient, amount0, amount1, sqrtPriceX96, liquidity, tick);
    }
}
