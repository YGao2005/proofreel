export const meta = {
  name: 'proofreel-build-wave',
  description: 'Build one wave of plan packages in parallel: build, fresh review, fix',
  phases: [{ title: 'Build' }, { title: 'Review' }, { title: 'Fix' }],
}

const C = args.common
const REPORT = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['done', 'blocked', 'contract-change'] },
    head: { type: 'string' },
    tests: { type: 'array', items: { type: 'object', properties: { command: { type: 'string' }, result: { type: 'string' }, tail: { type: 'string' } }, required: ['command', 'result'] } },
    files: { type: 'array', items: { type: 'string' } },
    notes: { type: 'string' },
    contract_change: { type: 'string' },
  },
  required: ['status', 'head', 'tests', 'files', 'notes'],
}
const FINDINGS = {
  type: 'object',
  properties: {
    findings: { type: 'array', items: { type: 'object', properties: {
      severity: { type: 'string', enum: ['must', 'should'] },
      where: { type: 'string' }, problem: { type: 'string' }, case: { type: 'string' }, fix: { type: 'string' } },
      required: ['severity', 'where', 'problem', 'case'] } },
    summary: { type: 'string' },
  },
  required: ['findings', 'summary'],
}

const list = xs => (xs || []).map(x => `\`${x}\``).join(', ')
const rules = `
## Shared rules
- Plan: ${C.plan} (find your package by id in \`work\`: its owns, interface, tests, states, requirements, modules). Design rules: ${C.design}. Lead answers are recorded on each decision as \`pick\` (0-based index into options) and \`answered\`.
- Contract (read-only, already merged at ${C.contractSha} on ${C.integration}): ${list(C.contract)}. Never edit it. If the contract is wrong or too small, stop and return status contract-change with the exact change and why. Do not build on a guess.
- Edit only your package's \`owns\` paths (a path with a note in parentheses limits what you may change in that file). Wiring a new file into a module list or a build manifest is allowed and must be named in notes.
${C.offLimits?.length ? `- Do not touch ${list(C.offLimits)}.\n` : ''}- Builds and tests: ${C.build || 'run the commands the project documents (README, CONTRIBUTING, AGENTS.md).'}
- Follow the project's rules file (AGENTS.md, CLAUDE.md or CONTRIBUTING) for comments, style and checks.
- Never kill processes you did not start. Do not push, merge or open PRs. Commit on your branch only; last commit message starts "${C.product || 'Build'} <package>:"${C.trailer ? ` and ends with:\n${C.trailer}` : ''}
- Keep output short; send long logs to a file in $TMPDIR and grep it.`

function buildPrompt(p) {
  return `You build package \`${p.id}\` of the ${C.product || 'plan'} build. Other agents build other packages at the same time in other worktrees; the contract is all you share.

Worktree: \`${p.wt}\` (cd there first), branch \`${p.branch}\`, made from \`${C.integration}\`.
${p.brief}
${rules}

Done means: every test named in your package's \`tests\` field exists and passes, plus the contract checks named above for your part, run by you from the worktree. Return the report: status, head sha, each test command with pass/fail and its last lines, changed files, and notes (choices where the spec was silent, one per line; anything another package will trip on).`
}

function reviewPrompt(p, r) {
  return `Review package \`${p.id}\` of the ${C.product || 'plan'} build. You did not write it; be the skeptical owner. Do not edit any file.

Worktree \`${p.wt}\`, branch \`${p.branch}\`. Diff: \`git -C ${p.wt} diff ${C.integration}...HEAD\`. Read the package entry (id ${p.id}) in ${C.plan} \`work\` (owns, interface, tests), its brief below, the contract files (${list(C.contract)}), and the requirements and edge states the package owns.

Brief the builder had:
${p.brief}

Look for, each with file:line and a concrete failing case (no case, no finding):
1. A changed path outside the package's owns (other than a module-list or build-manifest wiring line), or any change to a contract file.
2. A behavior the package's tests field or brief requires that has no code or no test; a test that cannot fail.
3. Bugs: races, wrong offsets or units, lost data on crash, sleep or quit, unbounded growth, main-thread blocking, a swallowed error that turns into a wrong answer.
4. A fake or test double reachable from production code.
5. A helper that duplicates an existing one in the repo (grep by job, not name).
6. Design: a shallow module, a decision two modules both know, a flag argument, or temporary work ("for now", a stub, a TODO), against the design rules.
Run the package's tests yourself only if cheap, the way the shared rules say.
Builder's report notes, for context only: ${r ? r.notes : 'none'}
Return findings (must = bug, data loss, broken rule; should = missing test, duplicate, scale) and a one-paragraph summary.`
}

function fixPrompt(p, f) {
  return `You finish package \`${p.id}\` of the ${C.product || 'plan'} build after a review. Worktree \`${p.wt}\`, branch \`${p.branch}\` (cd there). For each finding below: verify it against the code; fix it, or reject it with evidence. Add a test for each fixed bug.
${rules}

Findings:
${JSON.stringify(f.findings, null, 1)}

Return the report; in notes, list each finding as fixed or rejected with the reason.`
}

const results = await pipeline(
  args.packages,
  p => agent(buildPrompt(p), { label: `build:${p.id}`, phase: 'Build', schema: REPORT, model: p.model }),
  (r, p) => {
    if (!r || r.status !== 'done') return { p, build: r, review: null, fix: null }
    return agent(reviewPrompt(p, r), { label: `review:${p.id}`, phase: 'Review', schema: FINDINGS })
      .then(rev => ({ p, build: r, review: rev, fix: null }))
  },
  async (x) => {
    if (!x || !x.review || !x.review.findings.length) return x
    const fix = await agent(fixPrompt(x.p, x.review), { label: `fix:${x.p.id}`, phase: 'Fix', schema: REPORT, model: x.p.model })
    return { ...x, fix }
  },
)
return results.filter(Boolean).map(x => ({
  id: x.p.id, branch: x.p.branch,
  build: x.build, findings: x.review ? x.review.findings : null, review_summary: x.review ? x.review.summary : null, fix: x.fix,
}))
