# Two-week pilot template

Use this to ask a school, department, or unit for a **small, reversible, low-risk** pilot. Do not ask for “national deployment” or “data access” first.

## 1. One-line problem

> We want to test whether a semantic-reuse layer can reduce [specific task] without increasing [specific error], using only [public/non-sensitive] data.

Example:

> We want to test whether a semantic cache can reduce repeated lesson-planning queries for physics teachers, without increasing wrong-topic reuse.

## 2. Owner and scope

| Field | Content |
|---|---|
| Problem owner | (name/role) |
| Pilot lead | (you) |
| Duration | 2 weeks |
| Users | (e.g., 5–10 teachers) |
| Data | public / anonymized / no student data |
| Decisions affected | none / advisory only |
| Rollback | delete index, restore old workflow |

## 3. What we will measure

- **Coverage**: fraction of queries that hit the reuse layer.
- **Precision**: fraction of hits that are actually correct.
- **Conditional false acceptance**: errors among hits.
- **Time/token cost**: per successful task.
- **User judgment**: would you use this answer? (1–5)
- **Failure review**: 10 sampled errors, with reasons.

## 4. What we will not do

- No student personal data.
- No automated grading or discipline.
- No production deployment.
- No claims beyond the pilot.
- No publication of identifiable data.

## 5. Two-week plan

| Day | Activity |
|---|---|
| 1–2 | define task, collect public/anonymized examples |
| 3–4 | baseline: manual / keyword / existing workflow |
| 5–7 | build small index; calibrate threshold on a train split |
| 8–9 | shadow mode: run alongside existing workflow, no decisions |
| 10 | error review with owner |
| 11–12 | write 2-page result; decide go/no-go |
| 13–14 | present; archive or delete data |

## 6. Go/no-go criteria

Proceed only if:

- coverage is high enough to matter;
- conditional false acceptance is acceptable to the owner;
- cost per correct task is lower than baseline;
- users can explain and override the system;
- the owner is willing to sign the next-stage scope.

Stop if any of these fail. A negative result is a valid output.

## 7. One-page ask

> “Can we run a 2-week shadow-mode pilot on [task], using only [data], with no automated decisions and a full rollback? We will give you a 2-page result and delete the data afterward.”

That is the whole ask. Keep it small enough that a busy person can say yes.
