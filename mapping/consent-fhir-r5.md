<!-- Non-normative. Maps the minimal consent model (doc/design/consent-minimal-model.md). The fuller mapping written for PR #66 is in git history and in doc/design/consent-concepts-plan.md. SKOS links are in consent-mappings.ttl. -->

# Mapping: FHIR R5 Consent to UCM

A UCM `ConsentDirective` is one version of a grant. FHIR keeps one `Consent`
resource and changes its status; UCM keeps every version and derives status from
times, so an amendment is a new directive that `ucm:supersedes` the old one.

| FHIR R5 `Consent` | UCM |
|---|---|
| `Consent` | `ucm:ConsentDirective`, one version |
| `status` | Derived, not stored: `active` while the time is within `ucm:validDuring` and no revocation or later version has ended the directive; `inactive` otherwise |
| `subject` | `ucm:consentSubject`, a participation; its `participatingEntity` is the person. A cross-client directive has several subjects: R5 `subject` takes one reference (a `Group` covers a household), or export one `Consent` per subject |
| `date` | `occursDuring` of the interaction the directive `ucm:recordsConsentFrom` |
| `period` | `ucm:validDuring` |
| `grantor` | Participations in that interaction with `ucm:ConsentGrantorRole`, or `ucm:ConsentProxyRole` with `ucm:consentOnBehalfOf` |
| `grantee` | `ucm:permitsRecipient` |
| `decision` | `permit`. The minimal model records grants; deny provisions are deferred |
| `provision.actor` | `ucm:permitsRecipient` |
| `provision.purpose` | `ucm:permitsPurpose` (DPV purposes or HL7 purpose of use) |
| `provision.documentType`, `.resourceType`, `.securityLabel`, `.code` | `ucm:coversInformation` (DPV personal-data categories or HL7 codes) |
| `provision.period` | The directive's `ucm:validDuring`; there are no per-provision periods |
| `category` | Closest is `ucm:hasConsentScope` (cross-provider, cross-client); FHIR categories are not modeled |

**Revocation and amendment.** R5 has no element for either. A revocation is a
`ucm:ConsentInteraction` that `ucm:revokes` a version from its own time; an
amendment or renewal produces a new version. In FHIR both show as the status
changing to `inactive`, with a `Provenance` recording the act.

**Deferred** (not in the minimal model): `verification`, `manager`, `controller`,
`policyBasis`, `regulatoryBasis`, `sourceAttachment`, `sourceReference`,
`policyText`, deny and nested provisions, `provision.action`,
`provision.dataPeriod`, `provision.data`, `provision.expression`.

## Generated adapter (FHIR R4)

`codegen/profiles/ucm-fhir-mapping.yaml` maps each `ConsentInteraction` to an R4
`Provenance`. Directives are not exported as R4 `Consent` yet: R4 requires
`Consent.status`, and status here is derived as of a time, which the adapter
cannot compute. `Provenance.target` therefore carries the directive's IRI as an
identifier.

| R4 `Provenance` | UCM | Read back |
|---|---|---|
| `target` | The version the interaction produced (`recordsConsentFrom`, inverse) or revoked (`revokes`, marked) | yes, each to its own property |
| `recorded` | `occursDuring` instant | yes |
| `activity` | `hasConsentInteractionType` (grant, renewal, amendment, revocation) | yes |
| `agent.who` | The grantor's or proxy's entity | yes |
| `agent.role` | The participation's role | yes |
| `agent.onBehalfOf` | `consentOnBehalfOf` | yes |

The consent subject is not an agent of the act, so it is left out. `target`,
`recorded` and `agent` are 1..* in R4, so the adapter warns when UCM has no value
for one. R4 `Provenance` has no `identifier`, so the adapter carries the UCM IRI
in the node-iri extension.
