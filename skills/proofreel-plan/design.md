# Design rules for a plan

A plan decides the design before any code exists. These rules decide the engineering picks without asking the lead, and `proofreel plan check` enforces the parts a program can check (the gate names are in brackets). The project's own rules file (AGENTS.md, CLAUDE.md, CONTRIBUTING) comes first; when it conflicts with a rule here, follow the project and say so in the decision.

Sources: *A Philosophy of Software Design* (John Ousterhout), *Clean Code* (Robert C. Martin), *Design Patterns* (Gamma, Helm, Johnson, Vlissides). Use their words in decisions and reviews.

## 1. The bar

| Id | Rule |
|---|---|
| R1 | **You own it.** You maintain this code for years and nobody comes back to fix it. Pick as the owner, not as a contractor who leaves. |
| R2 | **Hold at 1M users and 10× the data for each user.** Look at the hot path and its latency, the main thread, one call or query for each item, lists, caches, logs and tables that only grow, many clients that retry at once, the cost of each model or network call, a slow or missing network, a crash, a restart, a second instance. |
| R3 | **Cheapest to change later.** Long term means the lowest cost of being wrong later, not the most machinery. A design for a need nobody has is debt too. Prefer the pick that keeps the most other options open. |
| R4 | **One owner for each job and each fact.** Reuse the existing owner. A second copy of a rule, list, limit, format or schema, in any language, is a defect. |
| R5 | **Deep modules.** A small interface with much behind it (section 3). |
| R6 | **Fix the root, for every caller.** The problem sets the scope, not the request. Move every caller to the one right way and delete the old ways in the same change. |
| R7 | **No temporary work.** No "for now", "later", "v1", stub, hack, workaround, quick fix or TODO in a plan or in code. If a pick does not hold, choose another design; never build it and explain it. [temporary] |
| R8 | **No server state for each live user** unless the feature cannot work without it. Clients retry; servers stay stateless. |
| R9 | **What a person makes survives a crash, a quit and the network.** Durable first, in sync later. |
| R10 | **Testable at the boundary.** Every outside system (OS, network, model, clock) is behind an interface with a fake. A fake never reaches production. |
| R11 | **Patterns only where they delete code** (section 5). |

## 2. Take the ask further

The person states one need. Build the version that holds when the need grows, so nobody comes back. Before you write the machine, answer four questions and write each answer as a `scale` item. They show on the page as "Beyond what you asked" and stay in the plan unless the lead says no. An item that adds a feature or a cost for each user also becomes a product call (`decision`). [scale]

1. **The general job** (`job`). What job sits behind the ask? Build the owner of that job, not the one case. "Export this report as PDF" is the job "turn any report into a file", with PDF as the first format.
2. **The next callers** (`callers`). Which 2–3 features of this kind come next, and what do they reuse? Name them; the interface must serve them without a change.
3. **At 1M users** (`load`). Load at the peak hour, growth of each store, cost for each user each day, and what fails first. Give numbers.
4. **What it implies** (`implied`). What the ask needs but does not say: delete, export, migrate old data, keyboard and screen reader, offline, a second device, quotas and limits, the empty and the error state.

## 3. Deep modules

**Complexity** is anything that makes the code hard to understand or to change. It comes from **dependencies** (code you cannot understand or change alone) and **obscurity** (important facts that are not obvious). Its symptoms are change amplification (one change, many edits), cognitive load (many facts to know) and unknown unknowns (you cannot tell what a change needs; the worst one). It grows one small shortcut at a time.

- **Deep module.** A module (function, type, package, service) is deep when a small interface hides much behavior. The interface is all a caller must know: signatures, order rules, error modes, units, threads. Each plan module states what it `hides`; a module that hides nothing is shallow. [deep]
- **Information hiding.** Each module hides design decisions: a file format, a protocol, a cache, a retry rule. Two modules that know the same decision leak it: a change to the decision changes both. [deep]
- **Split by knowledge, not by time.** "Read, then parse, then save" as three modules makes all three know the format (temporal decomposition).
- **Somewhat general.** The interface covers today's callers and the obvious next ones (`next_callers`). Special cases stay out of the general module.
- **Each layer adds something.** A pass-through method (same signature as what it calls) or a pass-through variable (carried by layers that do not use it) is a sign of a wrong split.
- **Pull complexity down.** The module handles the hard case so that no caller has to. Do not push a decision to the caller as an option the module could make.
- **Define errors out of existence.** Each error a caller must handle is interface. Change the meaning of the operation so the case is not an error, mask it low down, or join many into one handler. Never hide an error that changes the answer.
- **Design it twice.** For an interface with two or more callers, write two very different shapes (`twice`) and keep the one with the smaller interface and more behind it. [deep]

| Red flag | What you see |
|---|---|
| Shallow module | The interface is almost as large as the body. Deletion test: delete it, and the callers get no more complex. |
| Information leakage | Two modules know the same decision (a format, a limit, a key name). |
| Temporal decomposition | The split follows the steps of a process, not the knowledge each part hides. |
| Overexposure | A caller must learn rare features to use the common case. |
| Pass-through | A method or a variable only passes through. |
| Repetition | The same code or the same knowledge is in two places. |
| Special-general mixture | A general module holds code for one caller. |
| Conjoined methods | One method cannot be understood without another. |
| Configuration push | A flag moves a decision to the caller that the module could make. |
| Vague name | `data`, `manager`, `handle`, `info`, `util`. |
| Hard to describe | The module's job does not fit one short sentence (`job`). |
| Nonobvious code | You must read another file to understand one line. |

## 4. Clean code

- **Names.** One precise name for one thing, everywhere, in code, docs and UI. If a good name is hard to find, the design is often wrong.
- **Small functions that do one thing, at one level of abstraction.** A function that reads a file and decides a policy does two things.
- **No flag arguments.** A boolean or mode that makes one function serve two callers is two functions.
- **Command-query separation.** A function changes state or answers a question, not both.
- **Errors as values or exceptions, never as codes the caller may ignore.** No silent fallback that turns an error into a wrong answer.
- **Boundaries.** Wrap each outside API in an adapter that the project owns, with a fake for tests (R10).
- **Tests** are fast, independent and repeatable, and fail when the behavior breaks. One test that pins the interface beats ten that pin the body.
- **No comment as an excuse.** Names and types carry the meaning; a comment that explains a limit is a design that needs to change (R7).

## 5. Patterns that pay

A pattern removes a repeated conditional, a copy or a hard dependency. Use one only when you can name the code it deletes. A tagged union (enum with data), an interface (protocol, trait) and a closure do the work of most class patterns with less code.

| Smell | Pattern | Gain |
|---|---|---|
| The same switch on a kind in several places | **Strategy**: one type per kind behind an interface, or one enum method that holds the switch | A new kind changes one place |
| Several booleans describe one lifecycle | **State**: one enum, one transition function (the plan's machine) | Impossible states cannot be written |
| Code calls a system API directly, so a test cannot fake it | **Adapter**: a small interface, the real adapter, a fake | Tests run without the system |
| Callers repeat the same steps on a subsystem | **Facade**: one deep function | The steps and their order are hidden |
| Many parts react when one value changes | **Observer**: one published value or stream | No hand-kept listener lists |
| Actions must be queued, logged, undone, approved or replayed | **Command**: an enum of actions | One place to log, approve, undo |
| The same retry, timing, cache or log wraps many calls | **Decorator**: a wrapper with the same interface | The behavior is in one place |
| Construction depends on the run mode (real, fake, test) | **Factory**: one `make` | Mode checks are in one place |
| Two subsystems copy a shared value between them | **Mediator**: one owner both talk to | The subsystems do not know each other |

Do not use: a singleton for state; a pattern for one case (an interface with one conforming type is a guess; the real one and a fake make two); inheritance to share code; a flag or mode argument; a layer that only renames.

## 6. The user flow

The machine is the user flow as a designer draws it, and the tests run the same machine.

- Every branch the system decides is a **decision** state with a question; each way out is a transition `via` it with a `branch` label. A state with two or more guarded exits needs one. [flow]
- Every state reaches an **end**: an End pill, a final state or the last main state. A state with no way out is a trap. [flow]
- Interrupts that can happen anywhere (quit, sleep, crash, out of quota) are `global`, drawn once in the ANY TIME band.
- **One example** walks the main path with a real person, real names, times and numbers, step by step along real transitions. Add a second only for another main path that the first cannot show; three at most. Edge cases live in the decision exits and the checks. [flow]

## 7. Proof and coverage

- Each requirement says how it is proved: `proof` (a run of the real app shows it, with steps or states), `test` (named), or `you` (only a person can judge it). A nonfunctional requirement has a number. Every edge state is in a requirement. [proof]
- Each new or changed state, each requirement and each module has exactly one owner work package; no file is owned twice; packages depend on each other without a cycle. [coverage]
- A module that stores data says how it grows and how long it is kept; each outside call says its cost. [scale]

## 8. Engineering decisions

Each engineering decision names the rules that decided it (`rules: ["R2", "R5"]`). Each option is a real way a good team would build it; do not write a weak option to lose. Each option has:

- **How it works**: a 3–6 box diagram or a numbered sequence.
- **At scale**: the cost at 1M users and 10× data (time, memory, rows, calls, money).
- **Locks in**: what is hard to change later (a wire format, a schema, a public interface, data on disk).
- **Fails how**: the failure and who sees it.
- **Reuse**: what the next feature of this kind gets.
- **Prior art**: who builds it this way, when you know it.
- **Why not** (options not picked): the rule that rejected it.

## 9. What goes to the lead

Engineering is decided by these rules and shown as decided, with the alternatives, so the lead can learn from it and flip it. Ask the lead only when it is:

- **Taste**: how it looks, sounds, moves or reads.
- **The person's experience**: steps, defaults, words, what interrupts them.
- **A company or domain call**: a promise to the person (what is kept, what leaves the device, consent), price or cost for each user, brand, product direction, or a `scale` item that adds a feature or a cost.
- **A conflict with a written project rule.** Ask about the promise in the person's words, not about the mechanism.

Give your recommendation on each, and push back when you think the lead is wrong.
