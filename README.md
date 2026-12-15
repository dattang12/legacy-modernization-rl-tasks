# Evaluating Long-Horizon Coding Agents Through Black-Box Legacy Software Modernization

**Dat Tang**

## Abstract

Coding agents can implement complex software and independently construct testing frameworks, but successful test execution does not necessarily indicate adequate behavioral coverage. This project investigates that distinction through black-box legacy software modernization, where an agent must recover the behavior of an existing system through experimentation and implement a functionally equivalent replacement without accessing its source code. I developed and evaluated tasks involving payroll and multi-stage financial settlement systems using executable legacy references and deterministic behavioral verifiers. Across nine final trials on three retained tasks, only two achieved strict end-to-end task completion (22.2%). This retrospective metric requires both completion within the agent time limit and satisfaction of every final verifier case. Despite the low task completion rate, implementations with verifier failures satisfied approximately 82–98% of individual verifier cases. In one settlement experiment, an agent reported approximately 2,300 matching randomized differential tests but missed one of 56 final verifier cases because its input generator omitted a valid edge case. A comparison of two runs on the same task suggests that adaptive test generation, component-level verification, and explicit examination of assumptions are important capabilities for reliable long-horizon software engineering. This report presents the experimental design, observed failure modes, evaluation limitations, and a proposed framework for scaling the approach to 1,000 tasks.

## 1. Research Objective

Long-horizon software engineering requires more than generating a correct implementation. Engineers must discover requirements, investigate unexpected behavior, manage dependencies, and continuously evaluate whether their understanding of a system is complete. These challenges become particularly important when modernizing legacy software with undocumented behavior.

I initially hypothesized that coding agents would fail because they did not spend enough effort verifying their implementations. Early experiments contradicted this hypothesis: the agent independently constructed differential testing frameworks and successfully verified its work. The more interesting weakness was whether the agent could recognize what its own tests were missing.

This project therefore targets **behavioral specification recovery and adaptive, coverage-aware verification**: the ability to infer undocumented requirements from observable behavior, identify gaps in testing, revise verification strategies, and assess whether the available evidence supports task completion.

I use more than 100 agent steps as an operational indicator of a long-horizon task, rather than a sufficient measure of difficulty. The quality and dependencies of the engineering work matter more than the raw number of interactions.

## 2. Experimental Design

### 2.1 Black-box modernization environment

Each task provides a documented input domain and an executable reference system through a callable interface, `legacy-run`. The agent can submit inputs and inspect the resulting outputs, but cannot directly read the legacy source code in the final task design. Its objective is to implement a modern replacement that preserves the reference system's observable behavior within the documented domain.

The environment separates two forms of verification:

- **Agent-driven verification:** The agent chooses its own inputs, runs the legacy and replacement systems, compares their outputs, and investigates discrepancies.
- **Final evaluation:** An independent verifier checks the submitted implementation against a separate collection of behavioral test cases.

The distinction is important: matching outputs on self-generated tests demonstrates agreement on the tested inputs, not equivalence across the entire valid input domain. The final verifier measures agreement on its own test suite, not a formal proof of equivalence. For the reported results, strict task completion is a binary run-level outcome requiring both timely completion and satisfaction of every final verifier case. The verifier case pass rate is a separate implementation-level measure: the fraction of final verifier cases satisfied by an implementation.

### 2.2 Evolution of the task design

I explored four environment designs to distinguish long-horizon engineering challenges from straightforward code translation and language-specific knowledge gaps.

| Experimental design | Observation | Design implication |
|---|---|---|
| Readable and executable legacy system | Sonnet independently constructed differential tests and passed verification in both exploratory trials. | Agents can initiate effective self-verification without being explicitly instructed to do so. |
| Increased system complexity | Expanding the settlement pipeline from six to eleven stages still resulted in two verifier-passing exploratory trials. | Additional stages alone did not produce the desired difficulty in these experiments. |
| Readable source without executable reference | Failures occurred relatively early and were primarily associated with specific `awk` semantics. | Removing runtime access risked measuring language knowledge instead of sustained engineering ability. |
| Executable black-box reference | Agents needed to infer behaviors through experimentation; two observed runs reached 211 and 241 steps. | Black-box access created a more suitable setting for studying specification recovery and adaptive verification. |

Earlier readable-and-executable experiments ranged from 22 to 74 agent steps. The black-box experiments required substantially more interaction in the observed runs. More importantly, they required agents to develop behavioral hypotheses, investigate discrepancies, and revise implementations instead of directly translating source code.

These were exploratory design iterations, separate from the nine final trials, not a controlled ablation study. The observed differences motivated the final environment design but do not establish the isolated causal effect of each modification.

### 2.3 Final task suite

| Task | Domain | Representative verification challenges |
|---|---|---|
| Payroll | Payroll processing | Case-insensitive name ordering, numeric formatting, and business-rule interactions |
| Settlement | Multi-stage financial settlement | File-specific parsing semantics and cross-component behavioral consistency |
| Settlement-full | Expanded settlement processing | Identifier handling, input diversity, and interactions across processing stages |

The tasks use deterministic reference behavior as the basis for evaluation. A known-correct oracle implementation passed validation, while a no-operation implementation failed. These checks establish basic verifier functionality, but do not establish comprehensive coverage or resistance to every shortcut.

## 3. Experimental Results

### 3.1 Experimental overview

I evaluated three retained task environments with three final trials each. Applying the strict end-to-end completion criterion retrospectively, two of nine trials met both requirements and seven did not.

| Task-level outcome | Trials | Proportion |
|---|---:|---:|
| Successful completion | 2 | 22.2% |
| Unsuccessful completion | 7 | 77.8% |
| **Total** | **9** | **100%** |

The seven unsuccessful completions comprise four runs with verifier failures, two runs that reached the agent time limit despite satisfying every verifier case, and one externally interrupted run. The interrupted run is counted as a non-completion, not an observed model reasoning failure.

The **22.2% strict task completion rate** measures run-level outcomes. In contrast, the implementations with verifier failures satisfied approximately 82–98% of individual verifier cases. These partial results show substantial agreement with the reference on the evaluated cases, even when implementations did not satisfy the full evaluation suite. They provide a useful setting for studying residual behavioral discrepancies after substantial implementation and verification effort.

### 3.2 Failure modes

#### Incomplete behavioral coverage

In one settlement experiment, the agent investigated how the legacy system handles a missing final newline in `txn.dat`. After observing matching outputs, it treated missing-newline handling as resolved. However, another input file, `reserve.dat`, followed different processing semantics.

The agent subsequently reported approximately 2,300 matching randomized tests, but its generator consistently appended a final newline to `reserve.dat`. Consequently, those tests could not reveal the omitted behavior. The implementation satisfied 55 of 56 final verifier cases (98.2%) and therefore failed final verification.

This illustrates a component-level coverage problem: evidence from one file or parser does not establish that the same behavior applies elsewhere in the system.

#### Biased input generation

Randomized testing is limited by the support of the input generator. Generating more samples cannot discover a discrepancy that requires a value the generator never produces.

In settlement-full, an agent restricted generated terminal identifiers to patterns such as `T01`–`T05`. The documented domain also permitted identifiers containing spaces, but these were absent from its randomized inputs. Despite reporting approximately 1,500 matching tests, the implementation satisfied 54 of 66 final verifier cases (81.8%), which was insufficient to pass final verification.

A similar problem appeared in payroll. An agent generated employee surnames exclusively in uppercase, preventing its generator from exposing differences in case-insensitive sorting. The final implementation satisfied 41 of 45 verifier cases (91.1%) and did not pass final verification.

In both examples, the agent's testing infrastructure was functional. The weakness was the set of assumptions embedded in the generated inputs.

#### Completion judgment

In a payroll experiment, an agent investigated a formatting discrepancy between `-0.00` and `0.00` but ended without resolving it. This discrepancy was not the cause of the final verifier failure, so it should not be treated as an explanation of that outcome. It nevertheless illustrates the challenge of deciding which unresolved differences require further investigation before completion.

### 3.3 Comparative case study: same task, different verification strategies

Two runs on the same settlement task initially shared the same testing blind spot: their randomized generators always appended a final newline to `reserve.dat`. Their subsequent verification strategies differed.

| Dimension | Verifier-failing run | Verifier-passing run |
|---|---|---|
| Initial generator limitation | Always appended a final newline | Always appended a final newline |
| Response to uncertainty | Tested missing-newline behavior on one file | Expanded the generator to cover additional formatting variations |
| Diagnostic evidence | Reported approximately 2,300 matching randomized tests | Found four mismatches in a batch of 200 expanded randomized tests |
| Investigation scope | Did not independently establish the behavior for every input file | Investigated the behavior across all seven input files |
| Final verifier result | 55/56 (98.2%) | 56/56 (100%) |
| Final verifier outcome | Fail | Pass |

The verifier-passing run expanded its input generator to include blank lines, comments, and whitespace-only lines. This exposed previously unobserved discrepancies. The agent then investigated their underlying causes across all seven files and corrected the implementation.

The verifier-failing run performed substantial verification but did not expose the relevant input condition. The verifier-passing run changed the distribution of its tests and broadened the scope of its investigation after observing mismatches.

This paired comparison is consistent with the hypothesis that adaptive verification is important for solving the task. It is not sufficient to establish that verification strategy alone caused the difference in outcomes.

The randomized-test counts are agent-reported observations from the experimental execution records.

## 4. Discussion and Implications for Agent Training

The experiments suggest a distinction between **test execution capability** and **verification strategy capability**. The former concerns constructing and running tests. The latter concerns choosing informative inputs, detecting unsupported assumptions, adapting the test distribution, and judging whether the remaining uncertainty is acceptable.

For an input domain D and an agent-generated test set S, agreement between the legacy and replacement systems on S does not establish agreement on all of D. Increasing the number of tests sampled from an unchanged generator cannot resolve this limitation when the relevant behavior lies outside its support.

The observed failures motivate several proposed training and evaluation objectives:

- **Domain-aware test generation:** Derive input partitions and boundary conditions from the documented domain before generating randomized tests.
- **Assumption tracking:** Distinguish confirmed behaviors from hypotheses that have not been tested.
- **Component-level verification:** Verify parser and processing behavior independently rather than assuming consistency across similar components.
- **Adaptive exploration:** Modify test distributions in response to discrepancies, untested assumptions, and newly discovered behaviors.
- **Evidence-based completion:** Track unresolved discrepancies and assess remaining behavioral uncertainty instead of relying only on successful test counts.

These are proposed improvement targets, not interventions evaluated in this study. A useful next experiment would compare an unmodified agent against agents using explicit behavioral coverage tracking or assumption-driven testing under matched resource budgets. Such a comparison could test whether these strategies improve final correctness rather than simply increasing the number of agent steps.

## 5. Proposed Scaling Framework: 1,000 Tasks

### 5.1 Reusable reference systems

Instead of manually authoring 1,000 independent environments, I propose organizing tasks around reusable reference-system families. Each family would define its input schema, executable legacy behavior, configurable business rules, deterministic case generation, and evaluation interface.

An illustrative production target is 20 reference-system families with 50 accepted variants per family. This is a planning assumption, not a measured generation capacity. The number of candidates required depends on the acceptance rate observed during a pilot.

Potential source material includes ACH file specifications, IRS Publication 15-T, EDI implementation guides, open-source legacy systems, and recurring failure patterns observed in coding-agent experiments. Public specifications would inform realistic business rules, while legacy implementations would inform processing patterns and compatibility constraints. External material would be reviewed for access and licensing before use.

### 5.2 Variant generation

Each reference family could support three forms of variation:

| Variation dimension | Example | Intended capability |
|---|---|---|
| Structural | Introduce dependencies between processing stages | Cross-component reasoning |
| Behavioral | Vary sorting, rounding, pagination, or file-specific parsing rules | Behavioral specification recovery |
| Coverage | Combine valid edge cases across inputs and processing stages | Adaptive verification and assumption testing |

A seeded task builder would instantiate selected rules, generate reference inputs and expected outputs, construct the agent-facing environment, and record task metadata. Variants should represent distinct engineering challenges rather than cosmetic changes. Cross-variant solution transfer and behavioral similarity checks could help identify redundant tasks.

### 5.3 Quality assurance and calibration

| Validation stage | Proposed acceptance criterion |
|---|---|
| Reference correctness | Reproducible expected outputs and successful oracle validation |
| Negative controls | No-operation baseline fails; known shortcut implementations cannot receive undeserved credit |
| Domain fairness | Evaluation inputs remain within the documented input domain |
| Behavioral coverage | Test cases exercise intended rules, boundaries, and interactions |
| Horizon and difficulty | Representative calibration runs exhibit substantive multi-step engineering work and meaningful behavioral discovery and verification challenges |
| Diversity | Variants introduce meaningful behavioral or engineering differences |
| Independent review | Verifier integrity, ambiguous requirements, and failure attribution are reviewed before acceptance |

The proposed pipeline separates exploratory development, difficulty calibration, and final evaluation. Accepted task versions and evaluation criteria would be frozen before a separate final experiment. This would reduce post-hoc selection bias and make results easier to interpret.

### 5.4 Cost and production planning

Recorded trial costs ranged from approximately $3 to $14. Three calibration trials therefore imply approximately $9–$42 per candidate. Calibrating exactly 1,000 candidates would cost $9,000–$42,000 in model API usage alone. In practice, generating 1,000 accepted tasks would require additional candidates whenever variants fail quality checks.

For example, at an illustrative 50% acceptance rate, 2,000 candidates would be needed, implying $18,000–$84,000 in calibration API costs under the observed per-trial range. These estimates exclude infrastructure, human review, additional final evaluation, and changes in model pricing or task complexity.

A smaller pilot would be necessary to measure actual acceptance rates, engineering effort, review costs, and calibration reliability before committing to full-scale production.

## 6. Limitations and Future Work

This exploratory study is limited to nine trials on three tasks retained after observing results. The strict completion criterion was applied retrospectively and includes one externally interrupted run as a non-completion. An audit identified a verifier vulnerability that no recorded run was observed exploiting. Raw execution records are not published, so the reported observations cannot be independently audited from this report alone.

Future work will focus on independent evaluation of a frozen task suite, stronger verifier validation, broader software domains, and controlled comparisons of coverage-aware verification strategies under matched resource budgets.

## 7. Conclusion

This project demonstrates a practical experimental design for examining coding agents beyond source-code translation. Black-box legacy modernization requires agents to recover behavioral specifications, develop implementations, and verify their understanding through interaction with an executable reference.

Only two of nine final trials achieved strict end-to-end task completion (22.2%), and seven did not. Among implementations that failed final verification, the verifier case pass rates were approximately 82–98%. These are distinct measures of task completion and partial implementation correctness. The central finding is that a large number of matching differential tests can coexist with a consequential gap in behavioral coverage. Incomplete input generation and unsupported cross-component assumptions remained important sources of verifier failures even when agents implemented most of the tested behavior.

The results motivate a broader direction for agent evaluation: assess not only whether agents can write code and execute tests, but whether they can actively identify what their verification has not established. Improving that capability is a promising direction for future research in reliable software modernization and long-horizon software engineering.
