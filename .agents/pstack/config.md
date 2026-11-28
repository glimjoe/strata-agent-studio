# pstack configuration for Strata

## Parent task

- runtime: Codex
- recommendation: inherit-parent
- boundary: repository configuration does not change the active parent model

## Budget

- profile: balanced
- verified: 2026-11-28 against the active collaboration tool schema

## Model routes

- default child: gpt-6-luna@high
- routine work: gpt-6.2-sol@high
- complex work: gpt-6.2-sol@high
- bug-fix: gpt-6.2-sol@high
- perf-issue: gpt-6.2-sol@high
- hillclimb: gpt-6.2-sol@high
- hardest tasks: gpt-6.1-terra@high
- how explorers: gpt-6-luna@high
- how explainer: gpt-6.2-sol@high
- why investigators: gpt-6-luna@high
- why synthesizer: gpt-6.1-terra@high
- arena runners: gpt-6-luna@high, gpt-6.2-sol@high, gpt-6.1-terra@high
- architect runners: gpt-6-luna@high, gpt-6.2-sol@high, gpt-6.1-terra@high
- interrogate reviewers: gpt-6.1-terra@high
- arena cross-judge pool: gpt-6.1-terra@high
- reflect tooling: gpt-6-luna@high
- reflect judgment: gpt-6.1-terra@high
- reflect divergent: gpt-6-luna@high
- reflect synthesizer: gpt-6.1-terra@high
- swarm workers: gpt-6-luna@high
- issue review: gpt-6.1-terra@high
- acceptance review: gpt-6.1-terra@high

## Runtime policy

- workflow: [task-sized collaboration](../../docs/AGENT_WORKFLOW.md), not a mandatory round
- simple changes: parent; no required subagent
- targeted verification: 1-2 Luna and one independent Terra; no candidates means no triage or implementation handoff
- coding: one Sol and one independent Terra; triage only if necessity or scope is unclear
- full experience: five Luna only for explicitly scoped comprehensive checks
- triggers: user requests and necessary checks inside an active authorized task; no scheduled or infinite background loop
- completion: stop at the current done condition; queue unrelated candidates for later
- maximum parallel children: 3
- default arena candidates: 3
- default review panel: 1
- model routing: fresh child, fork_turns none, explicit configured model and effort; report runtime uncertainty
- ownership: parent dispatches; children do not delegate; separate writing paths
- isolation: synthetic data and separate state; local by default, without assuming all SDK telemetry is disabled
- verification: important results checked independently at an exact revision; relevant checks only
- documentation: one primary report or existing issue with receipts; update affected manuals and non-trivial Agent Notes
- external writes: existing task/session authorization only; configuration grants none
- publication: no automatic push, PR, merge, or issue closure
- effective scope: project guidance overrides upstream global defaults; not a scheduler
