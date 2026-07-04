"""Fault injection: prove the tests actually catch regressions.

A test suite that has never seen a failure is a suite you cannot trust. This
tool patches a known bug into testbed/app/logic.py, runs a target test layer,
and asserts the suite goes red -- then restores the original file. If a
mutation survives (tests still pass), that is a coverage hole and it is
reported.

    python -m testbed.faults            # run every mutant
    python -m testbed.faults --list     # list mutants only

This is mutation testing in miniature: each fault is a mutant, a failing
suite means the mutant was "killed". It is also the source of ground truth
for the classifier evaluation in testbed/evaluate.py: an injected bug is a
run that Argus should read as a regression.
"""

import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

LOGIC_PATH = Path("testbed/app/logic.py")
SUITE = "testbed/suites/pytest-selenium"


@dataclass
class Fault:
    name: str
    description: str
    find: str
    replace: str
    target: str  # pytest path most likely to catch it


FAULTS = [
    Fault(
        name="drop-commission-floor",
        description="remove the $1.00 minimum-commission floor",
        find="    return max(fee, MIN_COMMISSION)",
        replace="    return fee",
        target=f"{SUITE}/unit",
    ),
    Fault(
        name="skip-funds-check",
        description="stop checking buying power on buy orders",
        find='        if order_cost(qty, prices[symbol]) > account["cash"]:\n'
             '            return "insufficient funds"',
        replace="        pass",
        target=f"{SUITE}/api",
    ),
    Fault(
        name="off-by-one-oversell",
        description="allow selling one more share than held",
        find="        if qty > held:\n            return \"insufficient shares\"",
        replace="        if qty > held + 1:\n            return \"insufficient shares\"",
        target=f"{SUITE}/unit",
    ),
    Fault(
        name="wrong-rounding",
        description="round commission down instead of half-up",
        find="from decimal import Decimal, ROUND_HALF_UP",
        replace="from decimal import Decimal, ROUND_HALF_UP, ROUND_DOWN as ROUND_HALF_UP",
        target=f"{SUITE}/unit",
    ),
    Fault(
        name="buy-skips-commission",
        description="debit only notional on buys, dropping commission",
        find='        account["cash"] -= notional + fee',
        replace='        account["cash"] -= notional',
        target=f"{SUITE}/property",
    ),
]


def run_target(target: str) -> bool:
    """Return True if the target suite passes (i.e. the mutant SURVIVED)."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", target, "-q", "--no-header",
         "-p", "no:cacheprovider", "-p", "no:argus"],
        capture_output=True, text=True)
    return result.returncode == 0


def apply_fault(original: str, fault: Fault) -> str:
    if fault.find not in original:
        raise RuntimeError(
            f"fault {fault.name!r} no longer applies: anchor text not found in {LOGIC_PATH}")
    return original.replace(fault.find, fault.replace, 1)


def run_all(faults: list[Fault]) -> int:
    original = LOGIC_PATH.read_text(encoding="utf-8")
    killed, survived = [], []
    try:
        for fault in faults:
            LOGIC_PATH.write_text(apply_fault(original, fault), encoding="utf-8")
            suite_passed = run_target(fault.target)
            status = "SURVIVED" if suite_passed else "killed"
            if suite_passed:
                survived.append(fault)
            else:
                killed.append(fault)
            mark = "✗" if suite_passed else "✓"
            print(f"  {mark} {fault.name:<22} {status:<9} "
                  f"({fault.target}) -- {fault.description}")
    finally:
        LOGIC_PATH.write_text(original, encoding="utf-8")

    print(f"\nkilled {len(killed)}/{len(faults)} mutants")
    if survived:
        print("SURVIVING MUTANTS (coverage gaps):")
        for fault in survived:
            print(f"  - {fault.name}: {fault.description}")
        return 1
    print("all faults were caught -- the suite detects each seeded regression")
    return 0


def _force_utf8_stdout() -> None:
    """Windows consoles default to cp1252 and choke on the ✓/✗ glyphs below."""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):  # non-standard stream; nothing to do
        pass


def main(argv=None) -> int:
    _force_utf8_stdout()
    parser = argparse.ArgumentParser(prog="fault_injection", description=__doc__)
    parser.add_argument("--list", action="store_true", help="list mutants and exit")
    parser.add_argument("--only", help="run a single mutant by name")
    args = parser.parse_args(argv)

    if args.list:
        for fault in FAULTS:
            print(f"{fault.name:<22} -> {fault.target:<16} {fault.description}")
        return 0

    faults = FAULTS
    if args.only:
        faults = [f for f in FAULTS if f.name == args.only]
        if not faults:
            parser.error(f"no fault named {args.only!r}")

    if not LOGIC_PATH.exists():
        parser.error(f"run from the repo root; {LOGIC_PATH} not found")
    print(f"injecting {len(faults)} fault(s) into {LOGIC_PATH}\n")
    return run_all(faults)


if __name__ == "__main__":
    raise SystemExit(main())
