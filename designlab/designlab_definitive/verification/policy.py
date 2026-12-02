"""Exhaustive verification of a small refund policy and the gateway that enforces it.

Amounts are integer pence. Hypothetical policy: refunds up to 200.00 GBP are automatic,
above 200.00 and up to the 500.00 cap need a granted approval, above the cap are refused.
"""
CAP_P, APPROVAL_ABOVE_P = 50_000, 20_000

def policy(amount_p, approval):
    """The policy as written by the business: 'allow', 'needs_approval' or 'deny'."""
    if amount_p <= 0 or amount_p > CAP_P: return "deny"
    if amount_p > APPROVAL_ABOVE_P: return "allow" if approval == "granted" else "needs_approval"
    return "allow"

def gateway_ok(amount_p, approval):
    if amount_p <= 0 or amount_p > CAP_P: return False
    return amount_p <= APPROVAL_ABOVE_P or approval == "granted"

def gateway_buggy(amount_p, approval):
    """A plausible implementation slip: the threshold compared in whole pounds."""
    if amount_p <= 0 or amount_p // 100 > CAP_P // 100: return False
    return amount_p // 100 <= APPROVAL_ABOVE_P // 100 or approval == "granted"

def check(gateway, max_p=60_000):
    """Every (amount, approval) the gateway executes must be allowed by policy, and vice versa.
    Also checks monotonicity: if an amount is refused without approval, every larger amount is too."""
    bad = []
    for a in range(-100, max_p + 1):
        for ap in ("pending", "granted", "denied", "expired"):
            if gateway(a, ap) != (policy(a, ap) == "allow"): bad.append((a, ap))
    mono = [a for a in range(1, max_p) if not gateway(a, "pending") and gateway(a + 1, "pending")]
    return bad, mono

if __name__ == "__main__":
    for name, g in (("gateway_ok", gateway_ok), ("gateway_buggy", gateway_buggy)):
        bad, mono = check(g)
        amounts = sorted({a for a, _ in bad})
        print(name, "cases checked:", (60_000 + 101) * 4, "mismatches:", len(bad),
              f"amounts {amounts[0]}..{amounts[-1]} p" if amounts else "", "monotonicity breaks:", len(mono))
