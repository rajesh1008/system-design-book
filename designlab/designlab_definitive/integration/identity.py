"""Delegated identity for agents: an OAuth 2.0 Token Exchange (RFC 8693) style broker, modelled.

A person signs in through the enterprise identity provider (SSO) and holds a token with scopes.
An agent acting for that person asks the broker to exchange the person's token for one aimed at a
single downstream API. The safe broker issues  scope = requested ∩ user ∩ agent_allowed ∩ api_accepts,
sets aud to the one API, records the agent in an `act` claim, and never outlives the subject token.
A naive broker copies the requested scopes. The lab checks both exhaustively over a small universe.
"""
from itertools import combinations

SCOPES = ("bookings.read", "refunds.create", "refunds.approve", "loyalty.credit", "profile.read")

def subsets(universe):
    for r in range(len(universe) + 1):
        for c in combinations(universe, r):
            yield frozenset(c)

def exchange_safe(user_tok, agent, requested, api, now, max_ttl=300, max_depth=2):
    if user_tok["exp"] <= now:
        raise PermissionError("subject token expired")
    depth = len(user_tok.get("act_chain", ()))
    if depth >= max_depth:
        raise PermissionError("delegation depth exceeded")
    scope = frozenset(requested) & user_tok["scope"] & agent["allowed"] & api["accepts"]
    if not scope:
        raise PermissionError("no grantable scope")
    return {"sub": user_tok["sub"], "aud": api["name"], "scope": scope,
            "act_chain": tuple(user_tok.get("act_chain", ())) + (agent["client_id"],),
            "exp": min(user_tok["exp"], now + max_ttl)}

def exchange_naive(user_tok, agent, requested, api, now, max_ttl=3600, max_depth=99):
    return {"sub": user_tok["sub"], "aud": "*", "scope": frozenset(requested),
            "act_chain": (agent["client_id"],), "exp": now + max_ttl}

def violations(tok, user_tok, agent, api):
    v = []
    if not tok["scope"] <= user_tok["scope"]: v.append("exceeds user")
    if not tok["scope"] <= agent["allowed"]: v.append("exceeds agent registration")
    if tok["aud"] != api["name"]: v.append("audience not pinned")
    if tok["exp"] > user_tok["exp"]: v.append("outlives subject token")
    return v

def exhaustive(broker, api_accepts=frozenset(SCOPES[:3])):
    """Every combination of user scopes, agent allowance and request: 32^3 = 32,768 cases."""
    api = {"name": "refunds-api", "accepts": api_accepts}
    counts = {"cases": 0, "issued": 0, "refused": 0, "violating": 0, "by_kind": {}}
    for us in subsets(SCOPES):
        user_tok = {"sub": "agent-desk-user-17", "scope": us, "exp": 1_000_900}
        for al in subsets(SCOPES):
            agent = {"client_id": "rebooking-agent", "allowed": al}
            for rq in subsets(SCOPES):
                counts["cases"] += 1
                try:
                    tok = broker(user_tok, agent, rq, api, now=1_000_000)
                except PermissionError:
                    counts["refused"] += 1; continue
                counts["issued"] += 1
                v = violations(tok, user_tok, agent, api)
                if v:
                    counts["violating"] += 1
                    for kind in v:
                        counts["by_kind"][kind] = counts["by_kind"].get(kind, 0) + 1
    return counts

def deprovision_exposure(token_ttl_s, scim_lag_s, introspect=False):
    """Seconds an agent token can still be used after the person is removed from the directory:
    the SCIM push lag plus, without introspection at the API, the remaining token lifetime (worst case)."""
    return scim_lag_s if introspect else scim_lag_s + token_ttl_s
