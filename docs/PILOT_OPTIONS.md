# Three pilot options

Pick **one**. The goal is a 2–4 week study with public or non-sensitive data, a real user, and a measurable error rate. Do not start with “national deployment”.

---

## Option A (recommended): Physics question retrieval with teacher labels

**Why you:** you are a physics education student; you can reach teachers and public question banks.

**Question:** When does embedding similarity correctly identify “same knowledge point / same verification rule”, and when does it produce a confident wrong reuse?

**Data:**

- 300–500 public physics questions/explanations (textbook, exam bank, open educational resources);
- 100–200 human-labeled pairs: same knowledge point / same solution schema / different;
- no student data, no names, no grades.

**Methods:**

- two embeddings (MiniLM + a Chinese/BGE model);
- calibrated threshold on a train split;
- precision, coverage, conditional false acceptance;
- 10 sampled errors reviewed by 2 teachers;
- optional: 2-week shadow-mode retrieval for 5 teachers.

**Deliverable:**

- 1 calibration figure;
- 1 error taxonomy (surface similarity / different assumption / notation / concept confusion);
- 1 two-page teacher-facing report;
- go/no-go for a larger pilot.

**Risk:** low. No automated grading, no student data, no high-stakes decisions.

---

## Option B: Public-service FAQ semantic cache

**Why:** directly tests the “semantic cache” use case; a local agency or university service center may provide public FAQ.

**Question:** At what threshold does a cache reduce repeated queries without wrong reuse of eligibility/rule answers?

**Data:**

- 300–500 public FAQ items and paraphrases;
- department-labeled “same answer” pairs;
- no personal case data.

**Methods:**

- same calibration/coverage analysis;
- cost per correct answer (tokens/time);
- error review with domain staff;
- shadow mode only, no automated decisions.

**Deliverable:** 2-page policy brief + threshold/coverage table + error taxonomy.

**Risk:** medium. Public-service errors can affect access; keep human review and appeal.

---

## Option C: Code/tool documentation retrieval

**Why:** easiest to get labels and ground truth; low ethical risk.

**Question:** Does embedding similarity retrieve the right API/function when the query uses different vocabulary?

**Data:**

- 500–1,000 public documentation chunks;
- 200 query–answer pairs with ground-truth function;
- open-source license.

**Methods:**

- retrieval precision@k / MRR;
- threshold calibration;
- conditional false accept (wrong API but high similarity);
- cost per successful retrieval.

**Deliverable:** benchmark + error taxonomy + reproducible script.

**Risk:** low. But it is less connected to your public-AI/education narrative.

---

## Recommendation

Start with **Option A**. It fits your identity, gives you access to teachers, produces a real error taxonomy, and is ethically low-risk. It also gives you a credible answer to “what did you do after the negative result?”

## Two-week plan (Option A)

| Day | Task |
|---|---|
| 1–2 | define “same knowledge point / same verification rule” with 2 teachers |
| 3–4 | collect 300 public questions; deduplicate |
| 5–6 | sample 150 pairs; double-label; compute agreement |
| 7–8 | embed with 2 models; calibrate threshold on train split |
| 9 | evaluate coverage / conditional error / error taxonomy |
| 10 | teacher review of 10 errors |
| 11–12 | write 2-page report; decide go/no-go |
| 13–14 | archive data; present to teachers; ask for next-step letter |

## What would make it a failure (and still useful)

- The threshold does not transfer across the two embedding models.
- Coverage is too low to be useful.
- Errors cluster in a specific concept (e.g., “work” vs “energy”).
- Teachers do not trust the retrieved items.

A negative result with a clear error taxonomy is a valid output. Do not force a positive story.
