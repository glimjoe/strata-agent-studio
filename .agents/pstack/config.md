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

- maximum parallel children: 3
- default arena candidates: 3
- default review panel: 1
- model routing: fresh child, fork_turns none, explicit configured model and effort
- round ownership: parent dispatches all roles; children do not spawn further agents
- experience: five distinct Luna user scenarios in bounded waves, all slices required
- isolation: independent local state, browser profiles, ports, and output paths
- implementation: one Sol owns accepted changes; reviewers do not edit application code
- verification: independent Terra checks the original repro and acceptance criteria at an exact revision
- documentation: every delivered change links an Issue, appropriate checks, and an accurate repository record
- external writes: GitHub issues and issue comments in glimjoe/strata-agent-studio are authorized for this round
- online application calls: local backend only unless separately authorized
- publication: no automatic push, PR creation, or merge
- effective scope: this project file overrides upstream global pstack config paths
