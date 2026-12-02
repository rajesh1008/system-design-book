------------------------------ MODULE LockOrder ------------------------------
(* Two workers each need the case lock and the ledger lock. With OppositeOrder  *)
(* they acquire them in opposite orders and TLC reports a deadlock.             *)
EXTENDS Naturals
CONSTANTS OppositeOrder
(* --algorithm locks
variables holder = [l \in {"case", "ledger"} |-> "none"];
process w \in {"w1", "w2"}
variables first = "case", second = "ledger";
begin
  Order:
    if OppositeOrder /\ self = "w2" then first := "ledger"; second := "case"; end if;
  TakeFirst:
    await holder[first] = "none"; holder[first] := self;
  TakeSecond:
    await holder[second] = "none"; holder[second] := self;
  Work:
    holder := [l \in {"case", "ledger"} |-> "none"];
end process;
end algorithm; *)
\* BEGIN TRANSLATION
VARIABLES pc, holder, first, second

vars == << pc, holder, first, second >>

ProcSet == ({"w1", "w2"})

Init == (* Global variables *)
        /\ holder = [l \in {"case", "ledger"} |-> "none"]
        (* Process w *)
        /\ first = [self \in {"w1", "w2"} |-> "case"]
        /\ second = [self \in {"w1", "w2"} |-> "ledger"]
        /\ pc = [self \in ProcSet |-> "Order"]

Order(self) == /\ pc[self] = "Order"
               /\ IF OppositeOrder /\ self = "w2"
                     THEN /\ first' = [first EXCEPT ![self] = "ledger"]
                          /\ second' = [second EXCEPT ![self] = "case"]
                     ELSE /\ TRUE
                          /\ UNCHANGED << first, second >>
               /\ pc' = [pc EXCEPT ![self] = "TakeFirst"]
               /\ UNCHANGED holder

TakeFirst(self) == /\ pc[self] = "TakeFirst"
                   /\ holder[first[self]] = "none"
                   /\ holder' = [holder EXCEPT ![first[self]] = self]
                   /\ pc' = [pc EXCEPT ![self] = "TakeSecond"]
                   /\ UNCHANGED << first, second >>

TakeSecond(self) == /\ pc[self] = "TakeSecond"
                    /\ holder[second[self]] = "none"
                    /\ holder' = [holder EXCEPT ![second[self]] = self]
                    /\ pc' = [pc EXCEPT ![self] = "Work"]
                    /\ UNCHANGED << first, second >>

Work(self) == /\ pc[self] = "Work"
              /\ holder' = [l \in {"case", "ledger"} |-> "none"]
              /\ pc' = [pc EXCEPT ![self] = "Done"]
              /\ UNCHANGED << first, second >>

w(self) == Order(self) \/ TakeFirst(self) \/ TakeSecond(self) \/ Work(self)

(* Allow infinite stuttering to prevent deadlock on termination. *)
Terminating == /\ \A self \in ProcSet: pc[self] = "Done"
               /\ UNCHANGED vars

Next == (\E self \in {"w1", "w2"}: w(self))
           \/ Terminating

Spec == Init /\ [][Next]_vars

Termination == <>(\A self \in ProcSet: pc[self] = "Done")

\* END TRANSLATION
==============================================================================
