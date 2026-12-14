# Long-Horizon Agentic Software Engineering: Legacy Software Modernization

**Dat Tang**

## 1. Targeted Capability

### 1.1 Problem and Objective

In this project, long-horizon software engineering tasks are defined as tasks requiring more than 100 agent steps. However, the number of steps is only one way to measure the horizon of a task.

My goal was to identify a specific area of software engineering where current models still have meaningful weaknesses. Given the 48-hour time limit, I wanted to design tasks that were not only difficult but also useful for understanding why models fail and how they could improve through training.

### 1.2 Research and Sub-domain Selection

Before I dive into working on the problem, I spent time understanding the project requirements, researching, and exploring different task ideas with coding agents. I had some previous experience with Harbor at Originalis, but I wanted to better understand its evaluation framework before building my own environments.

During my planning process, I studied SWE-Marathon paper, and it was helpful for me to list out several possible direction/ For example, db imgragion, deprecated library replacement, and so on.

I chose legacy software modernization because it combines several important software engineering skills. it is related to our problem of long horizontal software engineer task because legacy modernization often requires engineers to discover undocumented behaviors. Errors in one processing stage can also affect later stages, so it is a good candidate for for long-horizon software engineering tasks

Another reason is evaluation reliability. I could compare the outputs of the original system and the modern implementation to measure behavioral equivalence. This provided a deterministic way to evaluate correctness without relying heavily on subjective judgment. I was learned the deterministic way to evaluate the model from Mark when I worked with him in Originalis

After reviewing the scope independently, I realized that the original plan was too ambitious for short time, then I decided to focus on one task family first and expend only if I could show the meaningful weaknesses.

### 1.3 Experimental Journey and Strategic Decisions

*(All of my approach was logged inside the zip file)*

My first thought was that the model could implement most of the required functionality but would not spend enough effort verifying its implementation against the original system.

But, the result was against to what I am expected, then i change my approach so many times

#### First approach: readable and runnable legacy

I started with a multi-stage settlement-processing system written in Bash and awk. The model was asked to modernize the system while preserving its original behavior.

However, it contradicts my expectation. Sonnet built its own differential testing framework, generated randomized test inputs, and passed both trials. It means that the model is already capable of verifying its implementation by itself without telling me how to do so. -> my first thought was wrong

#### Second approach: Increasing system complexity

My 2nd thought is the increasing number of processing stages and dependencies between them. This idea makes sense for most of us because basically more stuffs leads to more complicated and more challenging.

I expanded the system from six to eleven stages, and expected these extra added increase the difficulty. However, the model still passed both trials within relatively few agent steps.

From this approach, I realized that increasing the size of the system did not necessarily create the type of long-horizon difficulty I was looking for.

#### Third approach: Removing the legacy runtime

*(I read this approach from this article https://nhimg.org/glossary/legacy-runtime-dependency/)*

In the article, they mention that removing the ability to execute the original legacy system would make the task more difficult. Since the model was able to use the original system to verify its implementation, I wanted to investigate what would happen if it could read the legacy source code but could not execute it.

Although the model failed under this setup, the failures occurred within relatively few steps and were mainly related to specific awk behaviors.

Then I realized that this approach was more related to language-specific knowledge gaps than long-horizon software engineering skills.

#### Fourth approach: Black-box legacy modernization

Based on 3 observations, I changed my design. Instead of providing the complete legacy source code, I made the original system accessible through a callable interface, `legacy-run`.

The model could run the original system with different inputs and observe its outputs, but it could no longer directly translate the source code.

This would be fit to the coding task. The model now needed to investigate thoughtfully system behaviors, form hypotheses, design test cases, analyze outputs, implement the replacement, and verify its assumptions throughout the process.

This approach produced trajectories of 211 and 241 steps, compared with 22–74 steps in the earlier readable and runnable experiments. However, I don't really care about the step increase. What I care about is that the model now has to discover unknown behaviors, investigate differences, and understand how its decisions could affect later processing stages.

### 1.4 Final Targeted Capability

After all my approaches, and learning from each of them, I recognize that the weakness was not whether the model could test its implementation, but whether it could recognize what its tests were missing.

Therefore, the final capability I targeted was **behavioral specification recovery and adaptive, coverage-aware verification in long-horizon legacy software modernization**.

In other words, I wanted to evaluate whether an agent could:

- Discover undocumented system behaviors through experimentation.
- Identify assumptions and gaps in its own testing strategy.
- Investigate unexpected results and adjust its approach.
- Determine whether its test coverage provides enough evidence that the implementation is correct.

## 2. Defending the Headroom

### 2.1 Overview of Results

My submission got pass@1 of 44.4%, which was not met the requested target of the requirement (40% or less)

Another task candidate, STOCKRUN, passed all three final trials. After observing these results, I decided to exclude it because it did not show the level of difficulty I was targeting. If I include the STOCKRUN, the mean would increase to 58.3%

Although I did not remove any individual trials from the retained tasks, this decision introduced selection bias into the reported result.

Additionally, two successful payroll trials reached the agent time limit but still passed the verifier. One settlement-full trial was interrupted because I ran out of API budget. I regretted this task because I lost the opportunity to observe a complete trajectory.

Although the final pass rate did not meet my target, I believe the completed failure trajectories provide useful evidence of specific weaknesses in the model's software engineering capabilities.

### 2.2 Task Difficulty and Fairness

Throughout the development process, I wanted to make sure that the difficulty came from the engineering problem itself rather than unfair evaluation conditions. Each task provided a documented input domain and access to the original system through `legacy-run`. This allowed the model to discover undocumented behaviors by running experiments against the legacy system.

The oracle and nop validation results also confirmed that correct implementations could pass the verifier, while empty implementations could not.

More importantly, the four completed unsuccessful final trajectories still passed approximately 82 - 98% of their verifier tests.

It means that the model is able to implement most of the required functionality, but its verification and investigation were not enough to discover certain behaviors.

From my training perspective, I am considering these failures more valuable because the model was already close to solving the task. Improving its engineering strategy could potentially help it complete similar tasks successfully.

### 2.3 Identified Failure Modes

There were a few different failures when I implemented: Incomplete behavioral coverage, Biased input generation,Completion judgment. Detail below

#### Incomplete behavioral coverage

One failure I knew was that the model sometimes made general assumptions based on limited evidence.

Clear evidence is in the settlement trajectory AUzusZT. Model tested a missing final newline on one input file at step 61, and concluded at step 64 that missing final newlines were handled correctly. However, when I compared the outputs, other input files were processed differently. Another similar mistake appeared in the settlement-full trajectory PQQ4j36 at step 208.

This made me realize that verifying a behavior in one component does not guarantee that the same behavior applies to the entire system. Therefore, verification coverage is not guaranteed.

#### Biased input generation

Another failure was that the model generated randomized test inputs based on its own limited assumptions.

In the settlement-full trajectory 7qt6gGm, the model generated terminal identifiers using a limited pattern, T01–T05, at steps 95, 157, and 178. It prevented its test generator from testing valid terminal IDs that contain spaces. Although the model reported approximately 1,500 matching randomized tests at step 306, it still passed only 54 out of 66 verifier tests.

I also observed a similar issue in the payroll trajectory xsEEhyE. At step 48, the model generated employee surnames using only uppercase letters. As a result, it failed to discover that the legacy system sorts names without considering uppercase or lowercase letters. The trajectory passed only 41 out of 45 verifier tests.

What I learned from these examples is that generating more random inputs does not help if the generator itself is based on incorrect or limited assumptions.

#### Completion judgment

I also recognize weaknesses in how the model decided when its implementation was complete.

In one payroll trajectory xsEEhyE, the model checked a formatting difference between -0.00 and 0.00 at step 149 but ended the execution at step 195 without resolving it. Although this difference did not cause the final verifier failure, it made me question how the model evaluates whether unresolved differences are important to investigate before completing a task.

### 2.4 Trajectory Evidence and Interpretation

The strongest evidence supporting my interpretation comes from comparing two trajectories on the same settlement task: AUzusZT, which is failed, and K3FFvvD, which is succeeded.

Both agents initially created randomized input generators that always added a final newline to `reserve.dat`. This means that both agents started with the same gap in their test coverage.

However, their later verification strategies were different

| | AUzusZT | K3FFvvD |
|---|---|---|
| Initial blind spot | Always adds a final newline | Always adds a final newline |
| Verification approach | Tests the behavior on one input file | Expands the input generator and investigates mismatches |
| Investigation scope | Assumes the behavior applies to other files | Independently checks all seven input files |
| Verifier result | 55/56 | 56/56 |
| Final outcome | Fail | Pass |

#### Unsuccessful trajectory: AUzusZT

At step 61, the model tested a missing final newline on `txn.dat`. At step 64, it concluded that missing final newlines were handled correctly. However, this conclusion did not apply to `reserve.dat` because the legacy system processed these two files differently.

The model later reported approximately 2,300 matching randomized tests. Despite this large number of successful tests, its input generator did not show the missing newline behavior in `reserve.dat`.

What surprised me was that the model had already spent a good amount of effort testing its implementation, but all the successful tests still did not reveal the behavior that caused it to fail.

#### Successful trajectory: K3FFvvD

At step 173, the model expanded its input generator to include blank lines, comments, and whitespace-only lines. This change indirectly generated inputs that exposed the missing newline behavior.

At step 179, the model found four mismatches in 200 randomized tests.

Instead of ignoring these differences or only fixing the immediate problem, the model investigated their cause.

At step 186, it checked the behavior across all seven input files and corrected its implementation at step 187.

What I found particularly interesting was that the successful agent did not stop after identifying the problem in one file. It investigated whether similar problems existed in other parts of the system.

#### Interpretation

When I compared these two trajectories, I found that both agents initially made the same mistake in their input generators. However, their end led to different results.

The successful agent changed testing strategy, investigated the unexpected differences, and checked whether the same behavior applied to other files, which the once the unsuccessful agent skipped.

This suggests to me that the model already has the ability to solve the problem, but it does not consistently apply the engineering strategies needed to discover all relevant behaviors.

From a training perspective, I would focus on improving the model's ability to:

- Explore a wider range of valid inputs.
- Identify and verify untested assumptions.
- Test different components independently.
- Adapt testing strategies based on new findings.
- Recognize gaps in test coverage.

I believe these skills would also be useful in other software engineering tasks, such as debugging, refactoring, and software migration.

### 2.5 Limitations and Lessons Learned

There are four main areas I would improve in future iterations:

- **More trials:** Run more experiments to better understand which factors affect task difficulty and how often these failure modes occur.
- **Task selection:** Finalize tasks before the final evaluation to avoid selection bias
- **Verifier reliability:** Check for verifier vulnerabilities before running expensive evaluations. Although none of the recorded trajectories exploited the identified vulnerability, it was still a weakness in my evaluation design.
- **Budget management:** Track actual API costs from the beginning to have the better plan for the whole project

For this project, I learned a lot from them, but the value thing I gained from this is that passing validation checks does not guarantee correctness. In future projects, I would spend more time thinking about what my existing checks might be missing instead of only relying on their successful results.

## 3. Scaling to 1,000 Tasks

### 3.1 Scaling Strategy

When mentioned to scale up to 1000 tasks, I would consider "reusable" something. Indeed, instead of manually creating 1000 independent environments, I would build reusable reference systems where the execution environment, input generator, and evaluation infrastructure could be reused across multiple task variants.

For example, when I finish the first task of a settlement reference system with several public classes, It allows me to create new task variants without rebuilding the entire environment for each task.

My existing implementation already provides a starting point for this approach, although additional automation would be needed for production scale generation.

### 3.2 Data Sources

I would use three main data sources:

| Data source | What I would extract | Potential tasks |
|---|---|---|
| NACHA ACH file formats | Transaction formats and validation rules | Payment processing and reconciliation |
| IRS Publication 15-T | Payroll withholding calculations | Payroll modernization |
| ANSI X12 EDI implementation guides | Business record formats and processing requirements | Inventory and purchase-order systems |
| Open-source COBOL, Bash, Perl and Java systems | Legacy implementation patterns and undocumented behaviors | Legacy system modernization |
| Existing model failure trajectories | Recurring weaknesses in model behavior | Targeted verification and behavioral recovery tasks |

I would use public specifications to understand realistic business requirements and open-source legacy systems to understand how these requirements are implemented in practice.

Instead of directly copying existing repositories, I would combine these findings to build controlled reference systems and generate synthetic input data.

I would also use previous model failure trajectories to decide which behaviors should be included in future tasks. Before using external sources, I would review their licensing carefully.

### 3.3 Data Augmentation

Once I have a working reference system, I would look for different ways to create new tasks from it.

First, I could add new processing stages, similar to what I did with settlement and settlement-full. However, based on my experiments, I learned that adding more stages alone does not necessarily make a task more difficult. I would focus more on creating dependencies between those stages.

Another way is to change the business rules within the same system. For example, in payroll, I could create different combinations of sorting, rounding, check-number assignment, and pagination. This would allow me to create different engineering problems while reusing the same infrastructure.

I would also look at previous model failures when designing new tasks. For example, since I observed that the model sometimes assumes different input files behave in the same way, I could design tasks where each file has different parsing or formatting rules.

One concern I have with this approach is that generating many variations could lead to repetitive tasks. To avoid this, I would check whether an existing solution could solve a new task without significant changes. If it could, I would reconsider whether the new task provides enough training value.

**Reusable reference system:** Realistic business rules and legacy behavior

| Structural | Behavioral | Coverage |
|---|---|---|
| New stages and dependencies | New rules and interactions | New discovery challenges |

**Meaningfully different task variants:** Validated for fairness, diversity, and difficulty

### 3.4 Production Quality Assurance

From this project, I learned that discovering a problem after running model evaluations is real expensive! When producing tasks at a larger scale, I would want to identify as many problems as possible before spending API resources. I would therefore divide the QA process into automated validation, model calibration, and independent human review.

| QA stage | Acceptance criteria | Reviewer |
|---|---|---|
| Reference validation | Deterministic and reproducible expected outputs | Automated |
| Correctness validation | Oracle = 1, nop = 0 | Automated |
| Verifier security | All known shortcut implementations score 0 | Automated + human |
| Fairness and coverage | Hidden inputs are within the documented domain | Automated + human |
| Difficulty calibration | Meets a predefined pass-rate target | Automated + human |
| Horizon validation | Representative trajectories exceed 100 steps and contain meaningful engineering work | Automated + human |
| Failure analysis | Failures relate to the targeted capability rather than infrastructure or ambiguity | Human |
| Diversity review | No superficial or near-duplicate tasks | Automated + human |

If a task fails an automated check, I would identify the problem and run the validation again after fixing it. If the task passes the technical checks but does not expose meaningful model weaknesses, I would redesign or discard it.

I would use automated checks for objective requirements and human review for decisions. It includes fairness, task diversity, and the interpretation of failure trajectories.

Once a task meets the acceptance criteria, I would freeze it and conduct a separate final evaluation. This would help avoid the selection bias I encountered with STOCKRUN.

### 3.5 Production Planning and Cost Management

Based on my experiments, each recorded trial costs range around $3-14. It means that three calibration trials would cost around $9–42 per candidate task. Since I ran out of API budget during this project, I would first run a smaller pilot to measure how many variants per family pass QA, how much human review is required, and the actual API cost before committing to full-scale production.
