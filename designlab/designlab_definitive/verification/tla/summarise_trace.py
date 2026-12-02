"""Print a TLC counterexample as one line per step: action and the variables that changed."""
import re, sys
def parse(path):
    txt = open(path).read(); steps = []
    for m in re.finditer(r'^State (\d+): <(.*?)>\n(.*?)(?=^State \d+: |^State \d+: Stuttering|^Back to state|^\d+ states generated|\Z)', txt, re.S | re.M):
        n, act, body = m.groups(); st = {}
        for vm in re.finditer(r'/\\ (\w+) = (.*?)(?=\n/\\ |\n\n|\Z)', body, re.S):
            st[vm.group(1)] = " ".join(vm.group(2).split())
        steps.append((int(n), act.split(" line")[0].split(" of module")[0], st))
    tail = re.search(r'^(State \d+: Stuttering|Back to state.*)$', txt, re.M)
    return steps, (tail.group(1) if tail else None)
if __name__ == "__main__":
    steps, tail = parse(sys.argv[1]); prev = {}
    for n, act, st in steps:
        diff = {k: v for k, v in st.items() if prev.get(k) != v and k not in ("dup", "crashes", "parts")}
        print(f"{n:2d} {act:12s} " + ", ".join(f"{k}={v}" for k, v in diff.items())); prev = st
    if tail: print("   " + tail)
