<!-- Non-normative. Maps the minimal consent model (doc/design/consent-minimal-model.md). The fuller mapping written for PR #66 is in git history and in doc/design/consent-concepts-plan.md. -->

# Mapping: NIEM 6.0 to UCM

Source: NIEM Model 6.0, OASIS Project Specification 02 (`niemopen/niem-model`, tag
`6.0-ps02`). The NIEM Core namespace is
`https://docs.oasis-open.org/niemopen/ns/model/niem-core/6.0/` (`nc:`). The Human
Services domain is `https://docs.oasis-open.org/niemopen/ns/model/domains/humanServices/6.0/`
(`hs:`).

**NIEM 6.0 has no consent, authorization-to-disclose or revocation type**, so UCM
maps its consent records onto NIEM's general `Document` and `Activity` types. The
rest is a gap; UCM only maps to NIEM.

| UCM | NIEM 6.0 | Notes |
|---|---|---|
| `ucm:Person` | `nc:PersonType` | |
| `ucm:Organization` | `nc:OrganizationType` | |
| `ucm:ConsentDirective` | `nc:DocumentType` | `nc:DocumentEffectiveDate` and `nc:DocumentExpirationDate` to `ucm:validDuring`. |
| `ucm:ConsentInteraction` | `nc:ActivityType` | `nc:ActivityDate` to `ucm:occursDuring`. |
| `ucm:ConsentProxyRole` authority | `hs:GuardianWardAssociation`, `hs:ChildLegalCustodyPartyAssociation`, `hs:CustodialEntity` | The legal basis for a guardian or custodian to consent for a child. |

**Deferred** with the rest of the identity and policy layers: identity and
identifier types, birth date, jurisdiction, sensitivity and privacy-category
mappings.
