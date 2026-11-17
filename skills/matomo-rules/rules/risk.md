---
set: risk
title: Change risk
applies: ["**"]
---

# Change risk

How risky a change is to ship, judged with `references/risk.md`. Informal: these rules never change
a release finding's severity. `matomo-develop` applies them while planning and verifying;
`matomo-dev-review` checks the recorded result. `matomo-ci-review` does not apply this set.

### RISK-01 · Risk is classified while planning
`process` `major`

The plan addresses every `references/risk.md` area, or one the component's profile adds, whose
signal fires for the change (`inventory.py` `risk_signals`): listed with every trigger it meets, at
the highest level among them, with the files, or dismissed as `not listed: <reason>`. Other areas
whose trigger the change meets are listed too. The hand-back and PR description carry it as the
Risk section.

### RISK-02 · High risk is confirmed before implementing
`process` `minor`

When any area is `high`, the user sees the areas, the planned tests and evidence, and anything
proposed for postponing, and confirms before the first edit — and again when the review of the change
raises an area to `high`. Until then the plan has an open question, so no plan record exists.

### RISK-03 · Expected tests and evidence are done or listed
`process` `major`

For every listed area, each local or CI item its triggers expect (`references/risk.md`) is done, with
its result in the Risk section, or listed there as a postponed item with the reason; a CI item is
postponed with "runs on CI". Release QA items are noted, not required.

### RISK-04 · The Risk section is true
`process` `major`

The Risk section of a hand-back or PR description is a finding when: an area whose signal fires is
neither listed nor dismissed; a test is reported as done that the diff does not contain; or a
measurement could not have produced the stated result (an EXPLAIN of a query the change does not
contain, a result without dataset or environment). A different level, or a dismissal reason the review
does not share, is recorded in the Risk block, not reported as a finding.
