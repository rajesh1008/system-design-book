"""Availability and data-loss arithmetic for one region versus two (hypothetical figures)."""
HOURS = 8766  # hours in an average year (365.25 days)

def downtime_hours(avail): return (1 - avail) * HOURS

def active_passive(a_region, p_failover_ok, failover_minutes, outages_per_year):
    """Expected unavailability: each primary outage costs the failover time if failover works,
    or the whole outage if it does not (mean outage hours given by the single-region figure)."""
    mean_outage_h = downtime_hours(a_region) / outages_per_year
    per = p_failover_ok * (failover_minutes / 60) + (1 - p_failover_ok) * mean_outage_h
    return 1 - outages_per_year * per / HOURS

if __name__ == "__main__":
    a = 0.9995
    print(f"single region {a}: {downtime_hours(a):.2f} h/yr")
    print(f"two independent regions, perfect instant failover: {1 - (1 - a) ** 2:.8f}")
    for ok in (0.99, 0.9, 0.7):
        v = active_passive(a, ok, 15, 4)
        print(f"active-passive, failover succeeds {ok}, 15 min, 4 outages/yr: {v:.6f} ({downtime_hours(v):.2f} h/yr)")
    lag_s, rate_per_h = 30, 2000
    print(f"RPO exposure with {lag_s} s async lag at {rate_per_h} refund decisions/h: about {lag_s * rate_per_h / 3600:.1f} decisions in flight")
