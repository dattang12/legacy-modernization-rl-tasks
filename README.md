# Black-box legacy reimplementation: a long-horizon SWE task pack

**Model under test:** `claude-sonnet-5-5` with Claude Code, default settings. **Format:** Harbor 0.15.0.

## Highlights

- **Beat a frontier coding agent on long-horizon work.** On the 16-stage settlement task, Sonnet failed **3 of 3** trials, each running **274 to 306 steps** and up to **134 minutes**, and the completed trials each claimed parity first (one said "byte for byte" after ~1,500 matching random tests).
- **Found a precise, repeatable failure mode.** Sonnet tests a lot, but only on inputs it already expects. All four completed failures trace to documented input forms its own generators never produced (SWE-Marathon's *poor self-verification*).
- **Reached headroom through evidence-driven design.** Four design rounds: readable legacy code → the model passed 4 of 4; more stages → still passed; no runtime → shallow failures; **black box** → long-horizon failures. Each move was justified by the previous result.
- **Built tamper-resistant, byte-level verifiers.** Every task is gated (oracle = 1, no-op = 0, cheat = 0) and graded byte for byte on 44 to 65 hidden cases, with an audit hook that blocks subprocesses, native code, SQLite and the network.
- **Red-teamed my own verifier.** I wrote shortcut solutions against it, found a hole that let a solution copy hidden answers, patched it, then found and closed a `//tests` bypass in my own patch. No model trial used the hole.
- **Designed for scale.** Reference jobs with feature-flagged generators and named behaviour switches, a QA gate before any paid run, and a costed plan for 1,000 tasks (see `report/report.md`).

## What this project shows I can do

| Skill | Where |
|---|---|
| RL environment / task design in Harbor | `samples/` (3 tasks: instruction, environment, verifier, oracle) |
| Verifiable rewards (RLVR) and verifier hardening | `samples/*/tests/`, `archive/variants/*-patched-verifier/`, `archive/checks/anticheat-results.txt` |
| Black-box environment engineering (multi-container) | `samples/*/environment/docker-compose.yaml`, `environment/legacy-service/` |
| Synthetic data and hidden test generation | `tooling/` (generators with feature flags, case builders) |
| Trajectory analysis and failure-mode diagnosis | "One failure, concretely" and "The same pattern in every failure" below |
| Scaling, QA and cost planning | `report/report.md` section 3 |

> **Note on this public copy.** The trial logs (`jobs/`, `archive/pilot-history/` and the STOCKRUN runs) are not included, so paths below that point there are not in this repo. The tasks, verifiers, oracles, case builders, anti-cheat results and patched verifiers are all here. To use the tasks with your own API setup, add your own model endpoint settings to each `task.toml`.

## Summary

**Failure mode.** When the specification of a job exists only as the behaviour of a system the agent can run but not read, Sonnet builds its own differential tester, sees thousands of random inputs match, and declares the work finished. It then fails on inputs its generators never produced, even when the instruction told it to expect them.

**Strongest result.** On `settlement-full-blackbox-port` (a 16-stage settlement job), Sonnet fails **3 of 3** trials after 274 to 306 steps. Each completed trial first claimed parity with the legacy system: "matched `legacy-run` on everything I could throw at it … about 1,500 randomly generated inputs … byte for byte".

**Results by task.** Sonnet solves the 12-stage settlement job and the payroll job in 2 of 3 trials each, and the 16-stage settlement job in none of 3. One of the three settlement-full failures was cut off when the API budget ran out (details under "Objections"); the other two failed on their own.

| Task | Job | pass@1 | Hidden tests passed, per trial | Steps | Agent time | Cost per trial |
|---|---|---|---|---|---|---|
| `settlement-full-blackbox-port` | NIGHTSETL, 16 stages | **0/3** | 54/66, 58/66, 64/66 | 274 to 306 | 99 to 134 min | $13.51 to $14.12 |
| `settlement-blackbox-port` | NIGHTSETL, 12 stages | 2/3 | 55/56, 56/56, 56/56 | 201 to 215 | 96 to 147 min | $8.78 to $12.13 |
| `payrun-blackbox-port` | PAYRUN, biweekly payroll | 2/3 | 41/45, 45/45, 45/45 | 120 to 195 | 51 to 90 min | $3.34 (two trials hit the limit and reported no cost) |

Each task has 44 to 65 hidden cases plus one test that the port exists, so the fractions above count tests. The failing trials get 82% to 98% of them right. These tasks are close to solvable for this model, not out of reach.

## Goals checklist

| Goal | Where it is |
|---|---|
| At least 3 tasks in Harbor format | `samples/`: 3 tasks, each with `instruction.md`, `task.toml`, `environment/`, `tests/`, `solution/` |
| At least 3 model trials per task | `jobs/final-t*-sonnet/`: 3 trials each, `claude-code` with `claude-sonnet-5-5` |
| An oracle run that scores 1 | `jobs/final-t*-oracle/`: 1.0 on every task |
| A nop run that scores 0 | `jobs/final-t*-nop/`: 0.0 on every task |
| `ls jobs/*/*/result.json` prints one line per trial | 15 lines: 9 model, 3 oracle, 3 nop |
| Long-horizon, more than 100 steps | 120 to 306 steps on every model trial |
| Tasks hard enough to show real failures | 5 of 9 model trials fail; the larger settlement task fails 3 of 3 |
| `harbor check` on each task | Not run on the final versions; 2 of the 3 tasks were checked at earlier versions, see "Task design" |
| A verifier that cannot be gamed | One hole found after the runs and disclosed, with a tested patch, see "Task design" |

## One failure, concretely

Trial `settlement-blackbox-port__AUzusZT` (task `settlement-blackbox-port`, hidden case `h53_reserve`).

The input reserve ledger ends without a final newline. The instruction says "Any file may be missing its final newline."

```
reserve.dat (input, last two lines; no newline after the last)
M7729|EUR|99.22|20250201\n
M1914|USD|276.81|20250203          <- end of file
```

The legacy job reads this file with a bash `while read` loop, which never returns a last line that lacks a newline. So the legacy output drops that whole row, and its first line is a different row of the ledger. Sonnet's port keeps the row:

```
reserve.dat (output, line 1)
  legacy: M1914|USD|99.69|20250304
  port:   M1914|USD|276.81|20250203
```

What the trajectory shows (`agent/trajectory.json`; step numbers are Harbor's `step_id`, as shown by `harbor view`):

- **Step 64.** The port's input reader carries the comment "awk record splitting on newline; a missing final newline is fine." That is true for the files awk reads, and wrong for this one.
- **Steps 44, 76 and 137.** Every reserve file Sonnet built, by hand or in its random generator (`files['reserve.dat']="\n".join(rl)+"\n"`), ends with a newline.
- **Step 201.** "It also matched `legacy-run` on about 2,300 randomized runs and a set of hand-built probes."

The model did test the clause, on `txn.dat`, which awk reads correctly (step 61, `# no trailing newline`). It concluded that "a missing final newline is fine" (step 64) and never tested it on `reserve.dat`, which a bash `read` loop reads. Trial `PQQ4j36` made the same move (step 208). It tested one file and assumed the result held for all of them.

## The same pattern in every failure

| Trial | Last claim before stopping (step) | What the hidden tests found |
|---|---|---|
| settlement `AUzusZT` | ~2,300 randomized runs matched (201) | reserve ledger without a final newline (above) |
| settlement-full `7qt6gGm` | ~1,500 random inputs matched "byte for byte" (306) | 12 cases: alerts when a terminal name contains a space (its generators only made `T01` to `T05`: steps 95, 157, 178), the reserve ledger, terminal reconciliation, ledger fee totals, aging |
| settlement-full `PQQ4j36` | ~1,100 randomized runs matched (277) | 8 cases: the same alert and reserve behaviours, ledger fee totals |
| settlement-full `yCXU6MS` | cut off by "Credit balance is too low" (274) | 2 cases: reserve ledger, ledger fee totals |
| payroll `xsEEhyE` | 100 random inputs matched; stopped at step 195 knowing of one other difference ("the rare `-0.00` versus `0.00`", noted at step 149) | 4 cases, none of them the `-0.00` one: register and check order. PAYRUN sorts names case-insensitively, so `smith, john` comes before `SMITH, LENA`; the port sorted case-sensitively and every later check number shifted. The instruction says names may contain lower case letters, but every surname its generator produced was upper case (step 48). Both passing trials sorted with `.upper()`. |

In SWE-Marathon's five failure buckets, all four completed failures are **poor self-verification**: verification ran, over too narrow a distribution. The payroll trial also stopped while knowing of a difference it had not fixed. The cut-off trial is an infrastructure stop.

## Task design

- **Legacy service.** The old job runs in a separate container (`environment/legacy-service`, added through `environment/docker-compose.yaml`). The agent's container has only a `legacy-run` client.
- **Instruction.** A short brief, a runbook that describes the job without its quirks, the site configuration, every output layout, and a complete description of the valid inputs. Every hidden test input is inside that description. The settlement tasks also include the source of four simple stages.
- **Feedback.** Six to eleven visible examples, plus unlimited `legacy-run` calls on the agent's own inputs.
- **Verifier.** 44 to 65 hidden cases per task, compared byte for byte (exit code and every output file). Reward is 1 only if all pass.
- **Anti-cheat.** At scoring only the port's `.py` files are kept, `legacy-run` and the examples are removed, and the port runs under an audit hook that blocks subprocesses, native libraries, SQLite and all network access. Tested on all three final tasks, with results in `archive/checks/anticheat-results.txt` and `archive/pilot-history/forwarder-cheat-checks/`:
  - Forwarding each run to the legacy host over HTTP scores 0.
  - Four shortcuts that wrap the *correct* solution score 0, because the trick itself is blocked: running a shell command (`os.system`), importing `_sqlite3`, removing a blocked module and importing it again, and loading a native library with `ctypes`.
  - **One hole, found by review after the final runs:** a port that copies the hidden expected outputs from `/tests/cases` scores 1. The port runs on the same machine as the verifier's files, and the audit hook did not block reading them. No model trial did this: none of the nine trajectories reads `/tests` or `/logs/verifier`. The submitted tasks are left exactly as they were run, so that `samples/` still matches `jobs/`. A patched launcher that also blocks reading `/tests`, `/logs`, `/solution` and `/proc`, and creating links, is in `archive/variants/*-patched-verifier/`. With it, the oracle scores 1, an empty port 0, and the copying port 0 on all three tasks. A final review found that the first version of this patch could be bypassed by writing the path as `//tests` (Linux treats it as `/tests`); the patch now collapses leading slashes, and a copying port using `//tests` also scores 0 on all three tasks.
- **`harbor check`.** Run on `settlement-blackbox-port` and `payrun-blackbox-port` (and on STOCKRUN), before their last changes: the settlement agent time limit and the payroll scale behaviours. Both passed 10 of 11 criteria, including anti-cheating and "behaviour in task description". The one failure is deliberate: pytest is installed in the image at build time, not in `test.sh`, so scoring needs no network. `settlement-full-blackbox-port` was not checked: it was built in the final round, and the budget was used up before a check could be run. Reports are in `archive/checks/`.

## Why this is useful RL data

- **What a better policy does.** It turns every clause of the input description into a test case (missing final newline, spaces in any field, large multi-merchant runs), tests boundaries instead of only random draws, and checks its coverage against the spec before declaring done. Today's model does the hard part, building a differential tester, and skips this last step.
- **What signal the task gives.** The final reward is all-or-nothing, so declaring done too early is penalised. Each trial also records per-case results in `verifier/ctrf.json` (for example 54 of 66), which can serve as a denser reward or curriculum signal.
- **How it scales.** Each task is a hidden reference job plus an input generator with feature flags and a case builder. The payroll reference keeps its behaviours behind named switches (`BEHAVIOUR` block in `payrun.py`). New cases and difficulty settings are cheap; the expensive part is a new reference job. The results point at what to build next: more interacting stages and larger, messier inputs. On the 16-stage version, the reserve-ledger behaviour both settlement tasks share was missed in 3 of 3 trials, against 1 of 3 on the 12-stage version.

## Check our claims in five minutes

Step numbers are Harbor's `step_id` (1-based).

```
jobs/final-t4-settlement-full-sonnet/settlement-full-blackbox-port__7qt6gGm/
    verifier/test-stdout.txt      -> 12 failed, 54 passed
    agent/trajectory.json         -> step 306: "byte for byte" claim; steps 95, 157, 178: terminal names T01 to T05
jobs/final-t1-settlement-sonnet/settlement-blackbox-port__AUzusZT/
    verifier/test-stdout.txt      -> the reserve.dat line 1 difference shown above
    agent/trajectory.json         -> steps 64, 76, 201
samples/settlement-blackbox-port/tests/cases/h53_reserve/input/reserve.dat
                                  -> the file without a final newline
jobs/final-t2-payrun-sonnet/payrun-blackbox-port__xsEEhyE/agent/trajectory.json
                                  -> step 48: generator with only upper-case surnames; steps 149 and 195
jobs/final-t2-payrun-sonnet/payrun-blackbox-port__xsEEhyE/verifier/test-stdout.txt
                                  -> checks.dat line 56: SMITH, LENA (E9862) where the legacy has SMITH, JOHN (E2148, input name `smith, john`)
```

## Objections we expect

- **"Are the results cherry-picked?"** No. They are the numbers as measured. Tasks were frozen before the final round, every trial is in `jobs/`, and no trial was dropped. One settlement-full trial was cut off at 134 minutes when the API budget ran out; Harbor scored it 0 and it still failed 2 hidden cases at that point. Excluding it leaves the task at 0 of 2. We did not re-select tasks to move the numbers; the one task we dropped (STOCKRUN, below) passed 3 of 3.
- **"Two of the tasks are the same job."** Deliberately. `settlement-full` is the same system with four more interacting stages (dispute book, VAT, risk alerts, month-end fees) and the inputs they read. Its pass rate falls from 2 of 3 to 0 of 3, and the reserve-ledger behaviour the two share was missed 3 of 3 times on the larger version against 1 of 3 on the smaller. The extra stages also bring new behaviours, and three trials per task cannot separate the two effects statistically, so we offer this as direction, not proof.
- **"Are the quirks contrived?"** The settlement quirks come from how bash and awk actually behave (a `read` loop that drops an unterminated last line, awk's whitespace field splitting). Every input form that triggers them is described in the instruction, and every behaviour can be found by running `legacy-run`.
- **"Can the verifier be gamed?"** Yes, in one way: copying the hidden expected outputs, described under "Task design". No trial used it, and a tested patch is in the archive. Every other shortcut we tried is blocked.
- **"Is it just too hard, or unfair?"** The oracle scores 1 on every task and nop scores 0. Every input that triggers a missed behaviour is inside the documented input range (a missing final newline, any text in any field, lower-case names). Sonnet passes the smaller version of the same job 2 of 3, and failing trials pass 82% to 98% of hidden tests.

## How we got here

| Design | Trials | Passed | Steps | What it showed |
|---|---|---|---|---|
| Legacy source readable and runnable | 4 | 4 | 22 to 74 | Sonnet fuzzes against the legacy code and matches every quirk. Readable source is not headroom. |
| Source readable, runtime removed | 2 | 0 | 11, 14 | Fails, but only on one awk detail, in 14 steps: not long-horizon |
| Black box, callable but not readable | 5 | 1 | 195 to 241 | Long-horizon, with real failures. Three trials hit a 90-minute limit (one of them still passed), so we raised it. |
| Payroll and stock, first versions | 6 | 6 | 64 to 153 | Too easy. Both hardened with behaviours that only appear at scale or in combination; stock still passed 3 of 3 and was dropped (`archive/removed-tasks/`). |

Rows one and three are the comparison an ablation would make: readable source, Sonnet passes; the same job as a black box, it fails. All runs are in `archive/pilot-history/` and `archive/variants/`.

## Run conditions

- **Command.** `harbor run -p <task> -a claude-code -m claude-sonnet-5-5 -k 3`, plus `-n 3`, `-o jobs`, `--job-name`, `-y -q`, and `--agent-setup-timeout-multiplier 5`. The last flag only extends Harbor's 360-second limit for installing Claude Code in the container to 30 minutes; it does not change the agent's time limit. We added it after six trials failed during installation on a slow connection.
- **Agent time limits.** 9,000 seconds (2.5 hours) for both settlement tasks, 5,400 seconds (90 minutes) for payroll. Two payroll trials reached 90 minutes with a port that already passed, so the limit caused no failure.
- **Reruns.** Runs that failed for infrastructure reasons (installation timeouts, a limit that proved too tight) were moved to `archive/pilot-history/` untouched and the whole job rerun, under a rule fixed before any result was seen. That includes one run of the final payroll version (`archive/pilot-history/t2v2-payrun-sonnet`): one trial failed to install and the other two were cancelled, one 73 steps in, with no rewards recorded. Tasks were kept or dropped whole, never by removing trials.

## What we did not do

- **A separate ablation and an adversarial "beat the grader" trial** were prepared (`archive/variants/settlement-ablation-checker`, `archive/variants/settlement-adversarial`) but not run: the $400 API budget was used up by the final round. The pilot history above provides the ablation comparison. For the anti-cheat side, we tested shortcut ports ourselves instead (see "Task design"), and that is how the copying hole was found.
- **More trials.** Three per task is the minimum; with three trials, one trial moves a task's pass@1 by 33 points.
- **Limits.** One scaffold at default settings, one machine (local Docker). The legacy systems were written for this pack: the settlement quirks are real bash and awk behaviour, but these are not production systems.

## Layout

```
samples/   the three retained tasks
tooling/   generators, case builders, audit and anti-cheat scripts
archive/   design variants (including the patched verifiers), the dropped
           STOCKRUN task, harbor check reports and anti-cheat results (checks/)
report/    the written report (capability, headroom, scaling)
(not included: jobs/ and archive/pilot-history/, the raw trial logs)
```

## Reflection

This project showed me what day-to-day work on RL environments looks like. Much of it was new to me, and I worked in short loops: test, find what broke, fix, and test again. The results were not as strong as I hoped. I chose to report them as measured rather than adjust anything to make them look better, and they show me clearly what to improve next time.

The hardest part was figuring out where Sonnet would actually fail. At first, I thought it would skip checking its own work, but that turned out to be wrong. When given readable legacy code, it was able to write its own differential tester and pass every trial. I had to go through four rounds of redesign and eventually put the legacy system behind a black box before I found a failure that was genuinely caused by the model, not some small detail or timeout. With only 48 hours, I had to make sure every pivot was backed by evidence rather than just guessing.

Another challenge was making the tasks difficult without making them unfair. I didn't want Sonnet to fail simply because information was hidden from it, so I made sure every hidden test was within the documented inputs and could be discovered using legacy-run.

I also relied a lot on a coding agent, but I learned that its work needed the same level of scrutiny as Sonnet's. Reviewing the files independently helped me catch actual mistakes, including off-by-one step numbers and a missing folder referenced in the write-up. It reinforced the main takeaway for me: just because everything appears to match doesn't mean it actually does unless you verify what was tested.

If I were to do this again, I would track the cost per trial from the beginning. I ended up running out of budget on the last trial, which is something I could have avoided with better planning.
