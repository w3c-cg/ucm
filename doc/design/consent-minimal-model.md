# Consent: a minimal model for care coordination

Status: proposal for discussion, workshopped from PR #66. Non-normative until the
group adopts it.

PR #66 added consent and identity as a substantial model in its own right: 32
classes, 71 properties and 22 concept schemes. This proposal keeps what
cross-organization care coordination and beneficiary involvement need from
consent, and maps to the standards that already own the rest (FHIR Consent, the
W3C Data Privacy Vocabulary, ISO/IEC TS 27560, NIST SP 800-63).

The test for each term: what do care coordination activities (a referral, a handshake, a
disclosure) need to know about the consent behind it?

## Two kinds of consent

| | Cross-provider | Cross-client |
|---|---|---|
| Subject | One client | Several clients, or one person consenting for others |
| What it authorizes | Sharing and coordination among several providers | Covering a household or family, or acting for a minor or ward |
| Typical case | A release of information across CoC agencies; a referral carrying client data | A parent consenting for herself and her son; a guardian for a ward |

A directive can be both: a household release across providers is cross-client and
cross-provider.

## The model

**Classes (4)**

| Class | Parent | Meaning |
|---|---|---|
| `ConsentDirective` | `InformationArtifact` | One version of a grant |
| `ConsentInteraction` | `Process` | A grant, renewal, amendment or revocation, at a time |
| `ConsentGrantorRole` | `Role` | Grants, renews, amends or revokes consent |
| `ConsentProxyRole` | `ConsentGrantorRole` | Does so on someone else's behalf |

Subjects and recipients use existing UCM terms: a subject is a participation (for
example in `ClientRole`); a recipient is an `Entity`.

**Object properties (11)**

| Property | Domain → range | Meaning |
|---|---|---|
| `authorizedByConsent` | `Process` → `ConsentDirective` | The version a coordination act relied on |
| `consentSubject` | `ConsentDirective` → `Participation` | Whose information and coordination it covers |
| `permitsRecipient` | `ConsentDirective` → `Entity` | Who may receive and act |
| `permitsPurpose` | `ConsentDirective` → `skos:Concept` | For what purpose (open: DPV or HL7 values) |
| `coversInformation` | `ConsentDirective` → `skos:Concept` | Which information (open: DPV or HL7 values) |
| `hasConsentScope` | `ConsentDirective` → `skos:Concept` | Cross-provider, cross-client or both |
| `recordsConsentFrom` | `ConsentDirective` → `ConsentInteraction` | The interaction that produced this version |
| `supersedes` | `ConsentDirective` → `ConsentDirective` | The version it replaces |
| `revokes` | `ConsentInteraction` → `ConsentDirective` | The version a revocation ends |
| `hasConsentInteractionType` | `ConsentInteraction` → `skos:Concept` | Grant, renewal, amendment or revocation |
| `consentOnBehalfOf` | `Participation` → `Entity` | Whom a proxy acts for |

Reused as they are: `validDuring` (the directive's validity period), `occursDuring`
(when an interaction or act happened), the participation properties, and
`validFrom` and `validTo` on a participation (how long a proxy's authority lasts).
There are no new datatype properties.

**Concept schemes (2, 6 concepts)**: `ConsentScope` (`CrossProviderConsent`,
`CrossClientConsent`) and `ConsentInteractionType` (`ConsentGrant`,
`ConsentRenewal`, `ConsentAmendment`, `ConsentRevocation`). Purposes and
information categories stay in the vocabularies that own them. There is no status
scheme: status is derived (below).

## Semantics

1. **An act is judged as of its own time.** It is authorized if the directive
   version it cites permitted it at that time: the time falls within the
   version's `validDuring`, and no revocation or later version had ended it.
   Validation never compares against "now", so results do not change with the
   date the check runs.
2. **Revocation takes effect from its own time and does not reach back.** Acts
   before it stay authorized; information already shared cannot be recalled.
   This matches the reliance rule in HIPAA and 42 CFR Part 2.
3. **Implementers declare a revocation propagation window**: how long a
   revocation may take to reach every system that checks consent. Acts within
   the window count as authorized. The window is a conformance statement, not
   data, so the shapes compare times strictly.
4. **Amendment and renewal produce a new version.** The earlier version ends at
   the time of the interaction that produced the new one. Removing one recipient
   from a cross-provider consent is an amendment.
5. **A proxy's authority ends when the proxy's participation ends** (`validTo`,
   for example a minor's 18th birthday). From then on the directive no longer
   covers acts about that person, unless they granted consent themselves or
   another proxy's authority continues. Acts about the other subjects are
   unaffected.
6. **Disclosure fails closed when consent state is unknown.** Emergency access
   ("break the glass") is an explicit exception that requires an audit record.
   This is processing behavior for implementers, not something the shapes check.

## Shapes

Definitional (malformed data):
- a directive names at least one subject;
- a version comes from exactly one interaction;
- a version has at most one validity period;
- recipients, purposes, information categories and scopes are IRIs, not
  literals;
- an interaction has exactly one type;
- a version chain does not loop.

Recommended (warnings):
- a directive should have a validity period and at least one recipient, and an
  interaction should have a time;
- values come from the two schemes or are SKOS-mapped into them;
- a grant, renewal or amendment has a grantor; each grantor is a subject or a
  proxy acting for one;
- `consentOnBehalfOf` is used only with a proxy role;
- an interaction that revokes is typed as a revocation, and a revocation names
  what it revokes.

Three shapes implement the semantics above, each judged as of the act's time:
- `ConsentInForceShape`: the act falls outside the cited version's validity
  period;
- `ConsentEndedBeforeUseShape`: the version was revoked or superseded before the
  act;
- `ProxyAuthorityEndedShape`: the act concerns a person whose consent came from a
  proxy whose authority had ended.

The conformant example (`examples/shapes/ucm-core-shapes-example.ttl`) shows both
kinds of consent:
- Jamie's cross-provider consent, a referral relying on it, an amendment dropping
  one agency, a handshake relying on the new version, then a revocation;
- Dana's cross-client consent for herself and her son Eli.

`test-suites/test_core_shapes.py` has 24 cases for these shapes (C01 to C21, N08
to N10), including controls showing that a revocation leaves earlier acts
authorized.

## Compared with PR #66

| | PR #66 | Minimal model |
|---|---|---|
| Classes | 32 | 4 |
| Properties | 71 | 11, none of them datatype properties |
| Concept schemes | 22 (182 concepts across the spec) | 2 (39 across the spec) |
| Revocation | A status value, checked against the current status | A timed interaction, checked as of each act |
| Identity | A full assurance framework (IAL, AAL, FAL, credentials) | Existing participations and `MatchClaim` |
| DPV | 18 DPV terms redeclared in UCM, with statements added about them | Mapped with SKOS (`mapping/consent-mappings.ttl`); no DPV term redeclared |
| Expiry check | Compared with `NOW()` | Compared with the act's time |

**Deferred** (candidates for separate proposals or an optional module, or covered
by mapping to their source standards):
- identity assurance;
- birth date and its quality codes;
- deny and nested provisions;
- security and sensitivity labels;
- regulatory basis and consent policies;
- self-consent rules by jurisdiction;
- retention, withdrawal method and processing location;
- privacy notices;
- witnesses and verifiers;
- consent modality.

**Kept from PR #66's codegen work**: the normalizer's support for reused external
terms (`rdfs:isDefinedBy`, a single `dcam` domain or range), the FHIR mapping
options (`via`, `system`, `coding`, `resource-types`, `when`, `marker`,
`required`, `one-way`, `iri`), and the example coercion fixes.

**Not kept**: the shipped mapping no longer exports directives as FHIR R4
`Consent`. R4 requires `Consent.status`, which in this model is derived as of a
time, and the adapter cannot compute that yet. Interactions still export as
`Provenance`. A test-only `Consent` mapping keeps the mapping options covered.

## Open questions

1. **Revocation granularity**: is removing one recipient always an amendment (a
   new version), or should a revocation be able to end part of a directive?
2. **Withdrawn versus revoked**: DPV distinguishes the subject withdrawing from
   another party revoking. The revocation's participants already record who did
   it; does coordination need the distinction as a type?
3. **Revocation during a handoff**: should a revocation affect coordination in
   flight, for example moving `HandoffStatus` to Returned or Dropped, or closing
   the request with a reason? And are recipients who already received
   information notified?
4. **Identification**: are participations and `MatchClaim` enough for
   cross-organization coordination, or does the core need a minimal identifier
   (system and value)?
5. **FHIR export**: derive `Consent.status` in the adapter, or export only
   `Provenance` until R5?
6. **Naming**: `supersedes` is general, but its domain is `ConsentDirective`.
   Keep it, or rename it to `supersedesDirective`?
