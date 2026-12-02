"""Numbers for case studies 7 (cybersecurity analyst), 10 (credit underwriting) and 13 (sovereign platform),
Chapter 29 sections 29.8 to 29.14."""
import json
from . import socagent, underwriting, sovereign

def main():
    out = {"cs07_estimates": socagent.estimates(), "cs07_tiers": socagent.tiers(), "cs07_grid": socagent.grid(),
           "cs07_injection": socagent.injection(),
           "cs10_underwriting": underwriting.experiment(),
           "cs13_tco": sovereign.tco(), "cs13_break_even_sensitivity": sovereign.break_even_sensitivity(),
           "cs13_peak_hours_short_per_year": sovereign.availability(), "cs13_artefact_checks": sovereign.artefact_attacks()}
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
