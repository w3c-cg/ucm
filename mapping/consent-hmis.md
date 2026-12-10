<!-- Non-normative. Maps the minimal consent model (doc/design/consent-minimal-model.md). The fuller mapping written for PR #66 is in git history and in doc/design/consent-concepts-plan.md. -->

# Mapping: HMIS (HUD and All Chicago) to UCM

| HMIS | UCM |
|---|---|
| ROI record | `ucm:ConsentDirective` with `ucm:hasConsentScope ucm:CrossProviderConsent` |
| Household ROI (members selected) | One directive with several `ucm:consentSubject` participations and `ucm:CrossClientConsent`, or one directive per member, as All Chicago does |
| Client signature and date | A `ucm:ConsentInteraction` of type `ucm:ConsentGrant`, with `ucm:occursDuring` and a `ucm:ConsentGrantorRole` participation |
| Guardian signs for a child under 18 | A `ucm:ConsentProxyRole` participation with `ucm:consentOnBehalfOf` the child and `ucm:validTo` the child's 18th birthday; acts about the child after that are no longer covered |
| Participating agencies | `ucm:permitsRecipient` |
| Start Date and End Date | `ucm:validDuring`. Re-confirmation is a `ucm:ConsentRenewal` producing a new directive that `ucm:supersedes` the old one |
| Client revokes the ROI | A `ucm:ConsentRevocation` interaction that `ucm:revokes` the directive; sharing that happened before it stays authorized |
| Release Granted Yes or No | Derived: a directive in force at the time of the act |

**Deferred** (not in the minimal model): Full, Limited and No Sharing levels (they
need deny provisions), record locks and sensitivity labels, witnesses, consent
modality (inferred, verbal, written), the posted privacy notice and CoC consent
policies.
