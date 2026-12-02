"""Edge deployment memory arithmetic: weights plus KV cache against a device budget.
Model shapes are hypothetical; the formulas are standard for decoder-only transformers with
grouped-query attention: KV bytes = 2 * layers * kv_heads * head_dim * context * bytes_per_value."""

def weights_gb(params_b, bits):
    return params_b * 1e9 * bits / 8 / 1e9

def kv_gb(layers, kv_heads, head_dim, ctx, bytes_per=2):
    return 2 * layers * kv_heads * head_dim * ctx * bytes_per / 1e9

SHAPES = {"1B": dict(params_b=1.0, layers=16, kv_heads=8, head_dim=64),
          "3B": dict(params_b=3.0, layers=28, kv_heads=8, head_dim=128),
          "8B": dict(params_b=8.0, layers=32, kv_heads=8, head_dim=128)}

def table(budget_gb=6.0, ctx=8192):
    rows = []
    for name, s in SHAPES.items():
        for bits in (16, 8, 4):
            w = weights_gb(s["params_b"], bits); kv = kv_gb(s["layers"], s["kv_heads"], s["head_dim"], ctx)
            rows.append((name, bits, round(w, 2), round(kv, 2), round(w + kv, 2), w + kv <= budget_gb))
    return rows
