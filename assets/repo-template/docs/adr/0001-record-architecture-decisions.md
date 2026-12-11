# 1. Record architecture decisions

- Status: Accepted
- Date: {{DATE}}
- Deciders: {{NAMES}}

## Context

Decisions about structure, technology and trade-offs are made throughout the project. Without a
record, the reasoning is lost, and later contributors (including future us) either repeat old
debates or change things without understanding why they were done that way.

## Decision

We will record significant architecture decisions as Architecture Decision Records in
`docs/adr/`, one Markdown file per decision, numbered sequentially, using the template in
`0000-adr-template.md`. A decision is significant when it is costly to reverse or when someone is
likely to ask "why did we do it this way?".

## Alternatives considered

| Option | Pros | Cons |
| --- | --- | --- |
| No written record | No effort | Reasoning lost; decisions relitigated |
| A wiki page | Easy to edit | Drifts from the code; not reviewed in PRs |
| ADRs in the repository | Versioned and reviewed with the code | Small writing effort per decision |

## Consequences

Each significant decision gets a short document reviewed in the same pull request as the change it
motivates. Accepted ADRs are not edited; when a decision changes, a new ADR supersedes the old one
and both remain for history.
