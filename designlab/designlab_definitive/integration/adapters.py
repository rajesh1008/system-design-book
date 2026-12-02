"""Ports and adapters (hexagonal architecture) and an anti-corruption layer for a refund effect.

The domain speaks RefundRequest. Two adapters implement the same LedgerPort:
  * ErpJournalAdapter: emits a balanced double-entry journal for a general-ledger system.
  * MainframeAdapter: emits a fixed-width record whose amount is packed decimal (COBOL COMP-3),
    the layout described by a copybook, for a hypothetical legacy revenue-accounting system.
The PssStatusACL translates a legacy reservation system's status codes into domain states and
refuses codes it does not know instead of guessing.
"""
from dataclasses import dataclass
from decimal import Decimal

@dataclass(frozen=True)
class RefundRequest:
    refund_id: str
    booking_ref: str
    amount: Decimal        # in the currency's major unit, two decimals
    currency: str
    reason: str

class LedgerPort:
    def post(self, r: RefundRequest): raise NotImplementedError

class ErpJournalAdapter(LedgerPort):
    ACCOUNTS = {"refund_liability": "2105", "cash_clearing": "1020"}
    def post(self, r):
        lines = [
            {"account": self.ACCOUNTS["refund_liability"], "debit": r.amount, "credit": Decimal("0")},
            {"account": self.ACCOUNTS["cash_clearing"], "debit": Decimal("0"), "credit": r.amount},
        ]
        return {"document_type": "RF", "reference": r.refund_id, "currency": r.currency,
                "header_text": f"{r.booking_ref} {r.reason}"[:25], "lines": lines}

def journal_balanced(doc):
    return sum(l["debit"] for l in doc["lines"]) == sum(l["credit"] for l in doc["lines"])

# ---- COBOL COMP-3 (packed decimal): two digits per byte, last nibble is the sign (C=+, D=-, F=unsigned)
def pack_comp3(value: Decimal, digits: int, scale: int) -> bytes:
    q = int((value * (10 ** scale)).to_integral_value())
    sign = 0xD if q < 0 else 0xC
    s = str(abs(q)).rjust(digits, "0")
    if len(s) > digits:
        raise OverflowError(f"{value} does not fit PIC S9({digits - scale})V9({scale})")
    nibbles = [int(c) for c in s] + [sign]
    if len(nibbles) % 2:
        nibbles = [0] + nibbles
    return bytes((nibbles[i] << 4) | nibbles[i + 1] for i in range(0, len(nibbles), 2))

def unpack_comp3(b: bytes, scale: int) -> Decimal:
    nibbles = []
    for byte in b:
        nibbles += [byte >> 4, byte & 0xF]
    sign = nibbles.pop()
    if sign not in (0xC, 0xD, 0xF) or any(n > 9 for n in nibbles):
        raise ValueError("invalid packed decimal")
    q = int("".join(map(str, nibbles)))
    return Decimal(-q if sign == 0xD else q).scaleb(-scale)

# Copybook (hypothetical):  01 RFND-REC.  05 RFND-ID PIC X(12).  05 BKG-REF PIC X(6).
#                            05 RFND-AMT PIC S9(7)V99 COMP-3.  05 CURR PIC X(3).  05 RSN PIC X(4).
LAYOUT = [("RFND-ID", 12, "X"), ("BKG-REF", 6, "X"), ("RFND-AMT", 5, "P"), ("CURR", 3, "X"), ("RSN", 4, "X")]

class MainframeAdapter(LedgerPort):
    def post(self, r):
        out = b""
        vals = {"RFND-ID": r.refund_id, "BKG-REF": r.booking_ref, "CURR": r.currency, "RSN": r.reason}
        for name, length, kind in LAYOUT:
            if kind == "P":
                out += pack_comp3(r.amount, 9, 2)
            else:
                v = vals[name]
                if len(v) > length:
                    raise ValueError(f"{name} longer than PIC X({length})")
                out += v.ljust(length).encode("cp037")      # EBCDIC (US/Canada code page)
        return out

def parse_mainframe(rec: bytes):
    pos, out = 0, {}
    for name, length, kind in LAYOUT:
        chunk = rec[pos:pos + length]; pos += length
        out[name] = unpack_comp3(chunk, 2) if kind == "P" else chunk.decode("cp037").rstrip()
    return out

class UnknownStatus(Exception):
    pass

class PssStatusACL:
    """Translate hypothetical legacy segment status codes into domain states."""
    MAP = {"HK": "confirmed", "TK": "schedule_changed", "UN": "flight_cancelled", "HX": "cancelled",
           "UC": "not_confirmed", "KL": "confirmed_from_waitlist"}
    REFUNDABLE = {"flight_cancelled", "schedule_changed"}
    def translate(self, code):
        if code not in self.MAP:
            raise UnknownStatus(code)
        return self.MAP[code]
    def refund_eligible(self, code):
        return self.translate(code) in self.REFUNDABLE
