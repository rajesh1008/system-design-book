------------------------------ MODULE LakeshoreRefund ------------------------------
(* Hypothetical Lakeshore refund workflow: one approved refund command, delivered    *)
(* at least once to a pool of workers that may crash, lose responses and be          *)
(* partitioned from the payment provider. A teaching specification, not a model of  *)
(* any real payment system.                                                          *)
EXTENDS Naturals, FiniteSets

CONSTANTS Workers,            \* e.g. {w1, w2}
          MaxDup,             \* extra deliveries the broker may make
          MaxCrash,           \* worker crashes allowed
          MaxPartition,       \* partitions between workers and provider
          IdempotentProvider, \* provider deduplicates on the idempotency key
          CheckAtExecution,   \* gateway re-checks approval when the effect is requested
          ReconcileFirst      \* a worker looks the key up at the provider before acting

VARIABLES msgs,        \* undelivered copies of the refund command
          wstate,      \* worker -> "idle" | "claimed" | "called"
          approval,    \* "pending" | "granted" | "denied" | "expired"
          payments,    \* refunds actually executed by the provider
          keySeen,     \* provider has a record for the idempotency key
          ledger,      \* effect ledger entries (keyed, so a set)
          rejected,    \* the case was closed as rejected
          badPay,      \* history: a refund executed while approval was not granted
          dup, crashes, parts, partitioned

vars == <<msgs, wstate, approval, payments, keySeen, ledger, rejected, badPay,
          dup, crashes, parts, partitioned>>

Init == /\ msgs = 1 /\ wstate = [w \in Workers |-> "idle"] /\ approval = "pending"
        /\ payments = 0 /\ keySeen = FALSE /\ ledger = {} /\ rejected = FALSE
        /\ badPay = FALSE /\ dup = 0 /\ crashes = 0 /\ parts = 0 /\ partitioned = FALSE

\* ---- environment: broker, reviewer, clock, network -------------------------------
Duplicate == dup < MaxDup /\ msgs' = msgs + 1 /\ dup' = dup + 1
             /\ UNCHANGED <<wstate, approval, payments, keySeen, ledger, rejected, badPay, crashes, parts, partitioned>>
Grant     == approval = "pending" /\ approval' = "granted"
             /\ UNCHANGED <<msgs, wstate, payments, keySeen, ledger, rejected, badPay, dup, crashes, parts, partitioned>>
Deny      == approval = "pending" /\ approval' = "denied"
             /\ UNCHANGED <<msgs, wstate, payments, keySeen, ledger, rejected, badPay, dup, crashes, parts, partitioned>>
Expire    == approval \in {"pending", "granted"} /\ approval' = "expired"   \* approval TTL elapses
             /\ UNCHANGED <<msgs, wstate, payments, keySeen, ledger, rejected, badPay, dup, crashes, parts, partitioned>>
Partition == ~partitioned /\ parts < MaxPartition /\ partitioned' = TRUE /\ parts' = parts + 1
             /\ UNCHANGED <<msgs, wstate, approval, payments, keySeen, ledger, rejected, badPay, dup, crashes>>
Heal      == partitioned /\ partitioned' = FALSE
             /\ UNCHANGED <<msgs, wstate, approval, payments, keySeen, ledger, rejected, badPay, dup, crashes, parts>>

\* ---- workers ----------------------------------------------------------------------
\* Claim: take a copy of the command. Done cases are acknowledged at once (inbox check).
\* With ReconcileFirst a worker first looks the key up at the provider; if it cannot
\* reach the provider it does not claim, because it cannot know whether money moved.
Claim(w) ==
  /\ wstate[w] = "idle" /\ msgs > 0 /\ approval # "pending"
  /\ ~(ReconcileFirst /\ partitioned)
  /\ msgs' = msgs - 1
  /\ IF ledger # {} \/ rejected THEN UNCHANGED <<wstate, rejected>>
     ELSE IF ReconcileFirst /\ keySeen THEN wstate' = [wstate EXCEPT ![w] = "called"] /\ UNCHANGED rejected
     ELSE IF approval \in {"denied", "expired"} THEN rejected' = TRUE /\ UNCHANGED wstate
     ELSE wstate' = [wstate EXCEPT ![w] = "claimed"] /\ UNCHANGED rejected
  /\ UNCHANGED <<approval, payments, keySeen, ledger, badPay, dup, crashes, parts, partitioned>>

\* The provider call through the tool gateway. A replay is answered from the provider's
\* record before policy is re-evaluated; a new effect is refused if the gateway re-checks
\* approval and it is no longer granted. lost = TRUE: the effect happens but the response
\* is lost, so the worker stays "claimed" and will retry.
Call(w, lost) ==
  /\ wstate[w] = "claimed" /\ ~partitioned
  /\ IF IdempotentProvider /\ keySeen
     THEN /\ wstate' = [wstate EXCEPT ![w] = IF lost THEN "claimed" ELSE "called"]
          /\ UNCHANGED <<payments, keySeen, badPay, rejected>>
     ELSE IF CheckAtExecution /\ approval # "granted"
     THEN /\ rejected' = TRUE /\ wstate' = [wstate EXCEPT ![w] = "idle"]
          /\ UNCHANGED <<payments, keySeen, badPay>>
     ELSE /\ payments' = payments + 1 /\ keySeen' = TRUE
          /\ badPay' = (badPay \/ approval # "granted")
          /\ wstate' = [wstate EXCEPT ![w] = IF lost THEN "claimed" ELSE "called"]
          /\ UNCHANGED rejected
  /\ UNCHANGED <<msgs, approval, ledger, dup, crashes, parts, partitioned>>

Record(w) ==    \* write the effect ledger entry, then acknowledge the message
  /\ wstate[w] = "called"
  /\ ledger' = ledger \cup {"refund-C1"} /\ wstate' = [wstate EXCEPT ![w] = "idle"]
  /\ UNCHANGED <<msgs, approval, payments, keySeen, rejected, badPay, dup, crashes, parts, partitioned>>

Crash(w) ==     \* lose local state; the unacknowledged message is redelivered
  /\ wstate[w] # "idle" /\ crashes < MaxCrash
  /\ wstate' = [wstate EXCEPT ![w] = "idle"] /\ msgs' = msgs + 1 /\ crashes' = crashes + 1
  /\ UNCHANGED <<approval, payments, keySeen, ledger, rejected, badPay, dup, parts, partitioned>>

Quiescent == msgs = 0 /\ \A w \in Workers : wstate[w] = "idle" /\ approval # "pending"
Terminated == Quiescent /\ UNCHANGED vars   \* explicit, so TLC can tell termination from deadlock

Next == \/ Duplicate \/ Grant \/ Deny \/ Expire \/ Partition \/ Heal \/ Terminated
        \/ \E w \in Workers : Claim(w) \/ Call(w, FALSE) \/ Call(w, TRUE) \/ Record(w) \/ Crash(w)

Fairness == /\ WF_vars(Grant \/ Deny \/ Expire) /\ WF_vars(Heal)
            /\ \A w \in Workers : WF_vars(Claim(w)) /\ WF_vars(Call(w, FALSE)) /\ WF_vars(Record(w))
FairnessNoHeal == /\ WF_vars(Grant \/ Deny \/ Expire)
                  /\ \A w \in Workers : WF_vars(Claim(w)) /\ WF_vars(Call(w, FALSE)) /\ WF_vars(Record(w))

Spec       == Init /\ [][Next]_vars /\ Fairness
SpecNoHeal == Init /\ [][Next]_vars /\ FairnessNoHeal

\* ---- properties -------------------------------------------------------------------
TypeOK == /\ msgs \in Nat /\ wstate \in [Workers -> {"idle", "claimed", "called"}]
          /\ approval \in {"pending", "granted", "denied", "expired"} /\ payments \in Nat
AtMostOnePayment       == payments <= 1
NoPaymentWithoutApproval == ~badPay
LedgerMatchesProvider  == Quiescent => ((payments = 1) <=> (ledger # {}))
NotBothPaidAndRejected == ~(ledger # {} /\ rejected)
EventuallySettled      == <>[](Quiescent /\ (ledger # {} \/ rejected))
=====================================================================================
