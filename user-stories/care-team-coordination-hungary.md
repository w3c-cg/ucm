# Care Team Coordination in Hungary: One Person, Three Doors

Dec 16, 2026 · Sándor Árpád Csapai

## Overview

In a Hungarian city district, a GP practice, a family support service
(családsegítő szolgálat) and a municipal housing office each hold a
separate record of the same woman. This story shows how UCM lets the
three organizations coordinate around one stable `Person`, with roles
that change by context and consent that is granted — and revoked — per
purpose and per recipient.

It is written to show three UCM ideals at work:

- **Stable identity, contextual roles.** One `Person` holds a
  `PatientRole`, a `ClientRole` and a `ResidentRole` at the same time,
  each through its own `Participation`.
- **Consent as a first-class object.** Every sharing rule is a
  `ConsentDirective` with `permitsPurpose`, `permitsRecipient` and
  `coversInformation` — not a checkbox buried in one system's database.
- **Revocation is visible.** When consent is withdrawn, a new directive
  `revokes` the old one, and every participant can see the change.

All people and organizations are fictional.

## Personas

| Persona | Who they are | Roles assumed (context) | What they need |
| --- | --- | --- | --- |
| **Anna Kovács**, 58 | Lives alone in a municipal rental flat; type 2 diabetes; recently lost her part-time job. | `PatientRole` (Clinical), `ClientRole` (Social Care), `ResidentRole` (Housing) | To tell her story once, and to decide who sees what. |
| **Dr. Péter Nagy** | Anna's GP (háziorvos). | `ProviderRole` (Clinical) | To know that social and housing support is in place, without receiving case files he does not need. |
| **Réka Szabó** | Social worker at the district family support service. | `CoordinatorRole` (Social Care) | One view of the team, the open tasks, and what Anna has consented to share with whom. |
| **Gábor Tóth** | Housing officer at the municipality. | `ProviderRole` (Housing) | Verified identity and eligibility context, without medical detail. |

**Organizations:** the GP practice, the family support service and the
municipal housing office are each an `Organization`. Together they form
one `CareTeam` around Anna.

## User story

> **As a** social worker coordinating Anna's support (Réka),
> **I want** a cross-domain care team where Anna is one person with
> contextual roles, and every shared statement is covered by a consent
> directive Anna controls,
> **so that** the GP, the family support service and the housing office
> coordinate without duplicating her record or oversharing her data.

Supporting stories:

- **As a** person receiving care (Anna), **I want** to grant consent per
  purpose and per recipient — clinical statements to the team for care
  coordination, but not my diagnosis for research — **so that** I stay
  in control of my own information.
- **As a** housing officer (Gábor), **I want** referrals to arrive with
  a confirmed identity and eligibility context, **so that** I can act
  without asking Anna to re-prove who she is.
- **As a** GP (Dr. Nagy), **I want** to see that a care team exists and
  who coordinates it, **so that** I can refer into it instead of
  starting a parallel process.

### Scenario: Anna's three doors

1. **The GP visit.** Anna sees Dr. Nagy for a diabetes review. The visit
   is a `ClinicalEncounter`; she participates in a `PatientRole` within
   the `ClinicalCareContext`. A `DiagnosisStatement` is recorded.
2. **A social need surfaces.** Anna mentions she lost her job and is
   behind on rent. Dr. Nagy opens a `CareCoordinationInteraction` with
   `ActivityFocus` "stable housing and income support" and sends a
   `CoordinationRequest` to the family support service.
3. **Matching identity.** The family support service already knows Anna
   as a client from two years ago. A `MatchClaim` asserts both records
   refer to the same `Person`. No duplicate person is created.
4. **The team forms.** Réka `acceptsRequest` and takes the
   `CoordinatorRole` in the `SocialCareContext`. Anna joins the
   `CareTeam` with a `ClientRole`; Gábor joins from the housing office.
   Anna also holds a `ResidentRole` in the `HousingContext` for her
   municipal flat.
5. **Consent, granted narrowly.** Anna signs a `ConsentDirective`:
   `coversInformation` `ClinicalStatement`, `permitsPurpose`
   care-coordination, `permitsRecipient` the care team. A second
   directive covers `HousingStatement`s for the housing office. She
   explicitly does not consent to research use of her `DiagnosisStatement`.
6. **Coordination with boundaries.** Réka sees the team's statements and
   open tasks. Gábor sees housing eligibility context but no clinical
   detail. Dr. Nagy sees that housing support is active, not the case
   file. Each view is derived from the same graph plus Anna's directives.
7. **Revocation.** Anna later withdraws consent for sharing clinical
   statements beyond the GP practice. A new `ConsentDirective` `revokes`
   the earlier one. The team's shared view updates immediately; the
   history of what was shared, when, and under which directive remains
   auditable.
8. **Roles change, the person doesn't.** When Anna finds work again,
   her `ClientRole` participation ends (`validTo`). Her `PatientRole`
   and `ResidentRole` continue. No `Person` record changes.

## Acceptance criteria

The story is done when a UCM-conformant graph of the scenario can
answer each of these:

- [ ] **One person, many roles.** Anna is a single `Person` with at
      least three concurrent `Participation`s, each `assumesRole` a
      different `Role` and each scoped by a different `SemanticContext`.
- [ ] **Identity is resolved, not duplicated.** A `MatchClaim` links
      the GP and family-support references; no second `Person` exists.
- [ ] **Consent is explicit and narrow.** Each shared `Statement` is
      covered by a `ConsentDirective` naming purpose, recipient and
      information type; research use of the `DiagnosisStatement` is
      denied by the absence of a permitting directive.
- [ ] **Revocation propagates.** After the revoking directive, queries
      for clinical statements by non-GP team members return nothing,
      while the audit trail of prior sharing remains.
- [ ] **Membership is negotiated.** Every `CareTeam` member traces back
      to a `CoordinationRequest`, a `Handshake`, and an `acceptsRequest`.
- [ ] **Roles end, people don't.** The `ClientRole` participation has a
      `validTo`; the `Person` and other participations are unchanged.

## Why this story

Hungary's care landscape — GPs, district family support services and
municipal housing — is a compact example of the fragmentation UCM
addresses: three doors, three records, one person. The consent
directives are the heart of the story, because in this setting trust
depends on Anna being able to say "this, to them, for that purpose —
and no further", and to change her mind visibly.
