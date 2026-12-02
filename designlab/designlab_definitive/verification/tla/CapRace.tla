------------------------------- MODULE CapRace -------------------------------
(* Two agents approve goodwill against a per-case cap. PlusCal labels mark the   *)
(* atomic steps: with CheckAndWrite = FALSE the read and the write are separate  *)
(* steps, which is the race of Chapter 5's write-skew lab. Hypothetical amounts. *)
EXTENDS Naturals
CONSTANTS CheckAndWrite
Cap == 500
Amount == [a \in {"a1", "a2"} |-> 300]

(* --algorithm caprace
variables total = 0;
process agent \in {"a1", "a2"}
variables seen = 0;
begin
  Decide:
    if CheckAndWrite then
      if total + Amount[self] <= Cap then total := total + Amount[self]; end if;
    else
      seen := total;
  Write:
      if seen + Amount[self] <= Cap then total := total + Amount[self]; end if;
    end if;
end process;
end algorithm; *)
\* BEGIN TRANSLATION
VARIABLES pc, total, seen

vars == << pc, total, seen >>

ProcSet == ({"a1", "a2"})

Init == (* Global variables *)
        /\ total = 0
        (* Process agent *)
        /\ seen = [self \in {"a1", "a2"} |-> 0]
        /\ pc = [self \in ProcSet |-> "Decide"]

Decide(self) == /\ pc[self] = "Decide"
                /\ IF CheckAndWrite
                      THEN /\ IF total + Amount[self] <= Cap
                                 THEN /\ total' = total + Amount[self]
                                 ELSE /\ TRUE
                                      /\ total' = total
                           /\ pc' = [pc EXCEPT ![self] = "Done"]
                           /\ seen' = seen
                      ELSE /\ seen' = [seen EXCEPT ![self] = total]
                           /\ pc' = [pc EXCEPT ![self] = "Write"]
                           /\ total' = total

Write(self) == /\ pc[self] = "Write"
               /\ IF seen[self] + Amount[self] <= Cap
                     THEN /\ total' = total + Amount[self]
                     ELSE /\ TRUE
                          /\ total' = total
               /\ pc' = [pc EXCEPT ![self] = "Done"]
               /\ seen' = seen

agent(self) == Decide(self) \/ Write(self)

(* Allow infinite stuttering to prevent deadlock on termination. *)
Terminating == /\ \A self \in ProcSet: pc[self] = "Done"
               /\ UNCHANGED vars

Next == (\E self \in {"a1", "a2"}: agent(self))
           \/ Terminating

Spec == Init /\ [][Next]_vars

Termination == <>(\A self \in ProcSet: pc[self] = "Done")

\* END TRANSLATION
CapRespected == total <= Cap
==============================================================================
