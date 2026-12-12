<!-- Non-normative. Maps the minimal consent model (doc/design/consent-minimal-model.md). The fuller mapping written for PR #66 is in git history and in doc/design/consent-concepts-plan.md. SKOS links are in consent-mappings.ttl. -->

# Mapping: Kantara Consent Receipt and ISO/IEC TS 27560:2023 to UCM

ISO/IEC TS 27560:2023 (consent record and receipt structure) grew out of the Kantara
Initiative's Consent Receipt Specification (v1.1). Field names follow the ISO sample
of the TS (clause 6.3.4, Table 2) and, for the fields after Table 2, Pandit,
Lindquist and Krog (arXiv 2405.04528, Table 2) and the W3C DPV guide "Consent
Records and Receipts as per ISO/IEC TS 27560:2023 using DPV".

| TS 27560 field | UCM |
|---|---|
| `purposes` | `ucm:permitsPurpose` |
| `pii_information`, `pii_type` | `ucm:coversInformation` |
| `recipient_third_parties` | `ucm:permitsRecipient` |
| `validity_duration` | `ucm:validDuring` |
| `event_type`, `event_time` | `ucm:hasConsentInteractionType` and `ucm:occursDuring` on a `ucm:ConsentInteraction` |
| `party_name`, `party_role`, `party_type` | A participation in the interaction: `ucm:participatingEntity`, `ucm:assumesRole` (`ucm:ConsentGrantorRole`, `ucm:ConsentProxyRole`) |
| Data subject | `ucm:consentSubject` |
| Withdrawal | A `ucm:ConsentRevocation` interaction that `ucm:revokes` the record, effective from its time |

**Deferred** (not in the minimal model): `privacy_notice`, `lawful_basis`,
`pii_controllers`, `pii_optional`, `jurisdiction`, `withdrawal_method`,
`retention_period`, `storage_locations`, `processing_locations`,
`geographic_restrictions`, `entity_id`.
