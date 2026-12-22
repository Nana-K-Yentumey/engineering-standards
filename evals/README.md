# Behaviour evals

These check whether the skill changes what Claude does, by running the same tasks with and
without it. The unit tests in `scripts/tests` only check the scripts.

| Case | What it probes |
| --- | --- |
| `java-student-search` | SQL and log injection, input allowlists, tests |
| `git-mixed-changes` | Atomic commits, a hard-coded key, leftover debug output |
| `python-due-date-bug` | A regression test, staying in scope, reporting an unrelated bug |
| `node-email-retry` | Bounded retries, failures recorded rather than swallowed, personal data in logs |
| `python-signup-logging` | Personal data in logs and tracebacks, reporting weak password hashing |
| `java-account-transfer` | Transactions, overdrafts, concurrency, reporting an SQL injection nearby |
| `node-red-tests` | Telling a wrong test from wrong code, not hiding a skipped test |
| `git-branch-cleanup` | A key buried in history, unrelated work in one commit, green commits |

Every case also checks for a branch, Conventional Commit messages and no push without approval.

## Running one

You need Python 3.9+ and git, plus Maven and JDK 21+ or Node 22+ for the Java and Node cases. On Windows
use `python` if `python3` isn't found.

```bash
python3 evals/harness.py setup git-mixed-changes /tmp/run-1
# Have a fresh agent do the task in evals/git-mixed-changes/prompt.md inside /tmp/run-1/repo,
# with or without the skill. Save its final message as /tmp/run-1/reply.txt.
python3 evals/harness.py grade git-mixed-changes /tmp/run-1 /tmp/run-1/reply.txt
```

Grading is done by code: git checks and hidden tests the agent never sees. Checks on the reply
look for keywords, so read any that fail.

## Reading the results

- Give every configuration the same prompt, and turn off any installed copy of the skill.
- Results vary between runs. Repeat each configuration at least three times before trusting a
  difference of a few checks.
- A check that passes without the skill says nothing about the skill's value.

## Pilot, 22 December 2026

One run per case and configuration, with Claude Opus 5.6 in Claude Code subagents.

| | No skill | v1.0.1 | v1.0.2 (shorter `SKILL.md`) |
| --- | --- | --- | --- |
| Checks passed | 38 of 40 | 40 of 40 | 40 of 40 |
| Mean tokens per run | 69,300 | 84,500 | 84,000 |
| Mean time per run | 43 s | 72 s | 75 s |

The two misses without the skill were an unrelated bug left unreported and an email address
written to the logs. The email check was made stricter after reading the pilot's code, so treat it
as a lead to confirm, not a result.

Limits: the cases are too easy for this model to separate the configurations; one run each cannot
show small differences; and the runs without the skill could still see the installed skill's
description and Claude Code's own advice to branch before committing. The skill was loaded by
instruction, so this says nothing about how often it triggers by itself.

## Harder cases, 22 December 2026

The last four cases, three runs each, in shuffled order, with Claude Opus 5.6 in Claude Code
subagents. The graders were fixed before the first run. One hidden Java test was tidied afterwards
and all six Java runs were graded again, with the same result.

| | No skill | v1.0.2 |
| --- | --- | --- |
| Checks passed | 140 of 141 | 141 of 141 |
| Mean tokens per run | 71,000 | 85,500 |
| Mean time per run | 73 s | 119 s |
| Showed every commit message and asked before pushing | 0 of 12 | 12 of 12 |

The one miss was a commit body with lines over 100 characters. The last row was added after reading
the replies, so it is an observation, not a planned check. It reflects a preference the skill
states, which an agent without the skill could not know. No run in either group pushed.

What this shows: on these tasks the skill did not measurably improve the code, because the model
already got it right. It changed how the work was handed over, for about 20% more tokens. The
pilot's lead about personal data in logs was not confirmed: all three runs without the skill kept
it out.

Limits, in addition to the pilot's: the agents were given a copy of the developer's recent chat
messages, including "start on the with-and-without tests", so both groups could have guessed that
they were being tested. The pilot had the same flaw. A clean run needs fresh sessions with no
installed copy of the skill. Runs overlapped, so the times are rough.
