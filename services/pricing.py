# USD per 1M tokens, paid Standard tier: https://aistudio.google.com/docs/pricing
# Thinking tokens are billed at the output rate. Update when switching models or when Google changes prices.
MODEL_PRICES_USD_PER_MILLION: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-4-hydrogen": (1.50, 7.50),
    "gemini-helium": (1.50, 7.50),
}

# Unknown models fall back to the most expensive known price so estimates err on the high side.
FALLBACK_PRICE_USD_PER_MILLION: tuple[float, float] = max(MODEL_PRICES_USD_PER_MILLION.values())


def estimate_cost_usd_micros(model: str, input_tokens: int, output_tokens: int) -> int:
    input_price, output_price = MODEL_PRICES_USD_PER_MILLION.get(model, FALLBACK_PRICE_USD_PER_MILLION)
    # Price per 1M tokens equals micro-dollars per token, so this yields integer micro-USD directly.
    return round(input_tokens * input_price + output_tokens * output_price)
