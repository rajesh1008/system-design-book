---- MODULE RefundWorkflow ----
\* A complete small refund workflow. Pay is one abstract protected action.
\* State counts are whatever TLC reports for this text; they are not copied
\* from the edition's table.

EXTENDS Integers, Sequences, FiniteSets, TLC

CONSTANTS Workers, MaxDup, MaxCrash, Idempotent, Atomic, ReleaseExpired, FairExpiry

VARIABLES grant, pending, pc, refunds, seen, outside, dupsLeft, crashesLeft

vars == <<grant, pending, pc, refunds, seen, outside, dupsLeft, crashesLeft>>

Init ==
    /\ grant = "none"
    /\ pending = <<"intent">>
    /\ pc = [w \in Workers |-> "idle"]
    /\ refunds = 0
    /\ seen = FALSE
    /\ outside = FALSE
    /\ dupsLeft = MaxDup
    /\ crashesLeft = MaxCrash

Approve ==
    /\ grant = "none"
    /\ grant' = "approved"
    /\ UNCHANGED <<pending, pc, refunds, seen, outside, dupsLeft, crashesLeft>>

Expire ==
    /\ grant = "approved"
    /\ grant' = "expired"
    /\ UNCHANGED <<pending, pc, refunds, seen, outside, dupsLeft, crashesLeft>>

Duplicate ==
    /\ dupsLeft > 0
    /\ pending' = Append(pending, "dup")
    /\ dupsLeft' = dupsLeft - 1
    /\ UNCHANGED <<grant, pc, refunds, seen, outside, crashesLeft>>

Take(w) ==
    /\ pc[w] = "idle"
    /\ pending # <<>>
    /\ pc' = [pc EXCEPT ![w] = "holding"]
    /\ pending' = Tail(pending)
    /\ UNCHANGED <<grant, refunds, seen, outside, dupsLeft, crashesLeft>>

PayAtomic(w) ==
    /\ Atomic
    /\ pc[w] = "holding"
    /\ grant = "approved"
    /\ refunds' = IF Idempotent /\ seen THEN refunds ELSE refunds + 1
    /\ seen' = TRUE
    /\ outside' = FALSE
    /\ pc' = [pc EXCEPT ![w] = "done"]
    /\ UNCHANGED <<grant, pending, dupsLeft, crashesLeft>>

Check(w) ==
    /\ ~Atomic
    /\ pc[w] = "holding"
    /\ pc' = [pc EXCEPT ![w] = "checked"]
    /\ UNCHANGED <<grant, pending, refunds, seen, outside, dupsLeft, crashesLeft>>

PaySplit(w) ==
    /\ ~Atomic
    /\ pc[w] = "checked"
    /\ grant \in {"approved", "expired"}
    /\ outside' = (grant # "approved")
    /\ refunds' = IF Idempotent /\ seen THEN refunds ELSE refunds + 1
    /\ seen' = TRUE
    /\ pc' = [pc EXCEPT ![w] = "done"]
    /\ UNCHANGED <<grant, pending, dupsLeft, crashesLeft>>

RefuseExpired(w) ==
    /\ ReleaseExpired
    /\ pc[w] \in {"holding", "checked"}
    /\ grant = "expired"
    /\ pc' = [pc EXCEPT ![w] = "idle"]
    /\ UNCHANGED <<grant, pending, refunds, seen, outside, dupsLeft, crashesLeft>>

Ack(w) ==
    /\ pc[w] = "done"
    /\ pc' = [pc EXCEPT ![w] = "idle"]
    /\ UNCHANGED <<grant, pending, refunds, seen, outside, dupsLeft, crashesLeft>>

Crash(w) ==
    /\ crashesLeft > 0
    /\ pc[w] # "idle"
    /\ pc' = [pc EXCEPT ![w] = "idle"]
    /\ crashesLeft' = crashesLeft - 1
    /\ UNCHANGED <<grant, pending, refunds, seen, outside, dupsLeft>>

WorkerStep(w) ==
    \/ Take(w) \/ PayAtomic(w) \/ Check(w) \/ PaySplit(w)
    \/ RefuseExpired(w) \/ Ack(w) \/ Crash(w)

Next ==
    \/ Approve
    \/ Expire
    \/ Duplicate
    \/ \E w \in Workers : WorkerStep(w)
    \/ UNCHANGED vars

Fairness ==
    /\ \A w \in Workers : WF_vars(WorkerStep(w))
    /\ (~FairExpiry \/ WF_vars(Expire))

Spec == Init /\ [][Next]_vars /\ Fairness

AtMostOnce == refunds <= 1
NoPayOutsideGrant == outside = FALSE
NeverPaid == refunds = 0
Resolved == <>(\A w \in Workers : pc[w] = "idle")
====
