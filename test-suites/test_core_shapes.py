"""Test the UCM core shapes.

  1. Baseline example conforms with zero results (warnings included).
  2. Extension: adopters' own predicates and types add no results.
  3. Seeded defects: each produces exactly its expected results, nothing else.
  4. Inference: type constraints behave differently with and without it.
  5. Closure: what sh:closed would do to the same extension data.
  6. Lint: the shapes file obeys its own convention, and mutations are caught.
  7. Meta-validation: both shapes files are valid SHACL (SHACL-for-SHACL).

Usage: python3 test_core_shapes.py <dir>
<dir> must hold unified-care-model.ttl and ucm-lifecycle-vocabularies.ttl
(in the https://www.w3.org/ns/ucm# namespace), ucm-core-shapes.ttl,
ucm-shapes-lint.ttl, and examples/shapes/ucm-core-shapes-example.ttl.
"""
import sys
from rdflib import Graph, BNode, Literal, URIRef
from rdflib.namespace import RDF, SH
from pyshacl import validate

D = sys.argv[1] if len(sys.argv) > 1 else "."
PFX = """
@prefix ucm:  <https://www.w3.org/ns/ucm#> .
@prefix ex:   <http://example.org/ucm/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix time: <http://www.w3.org/2006/time#> .
@prefix xsd:  <http://www.w3.org/2001/XMLSchema#> .
@prefix prov: <http://www.w3.org/ns/prov#> .
@prefix fhir: <http://hl7.org/fhir/> .
@prefix hmis: <http://example.org/hmis#> .
@prefix cco:  <https://www.commoncoreontologies.org/AgentOntology#> .
"""

def shapes_graph(mutate=None):
    s = Graph(); s.parse(f"{D}/ucm-core-shapes.ttl", format="turtle")
    if mutate:
        s.parse(data=PFX + "@prefix sh: <http://www.w3.org/ns/shacl#> . @prefix ucmsh: <https://www.w3.org/ns/ucm#> .\n" + mutate, format="turtle")
    return s

def data_graph(extra=""):
    g = Graph()
    for f in ["unified-care-model.ttl", "ucm-lifecycle-vocabularies.ttl", "examples/shapes/ucm-core-shapes-example.ttl"]:
        g.parse(f"{D}/{f}", format="turtle")
    if extra:
        g.parse(data=PFX + extra, format="turtle")
    return g

def name(node, s):
    if isinstance(node, BNode):
        parent = s.value(None, SH.property, node)
        path = s.value(node, SH.path)
        p = str(parent).split("#")[-1] if parent else "?"
        return f"{p}/{str(path).split('#')[-1] if path else '?'}"
    return str(node).split("#")[-1]

def results(g, s=None, inference="none"):
    s = s or shapes_graph()
    _, rep, _ = validate(g, shacl_graph=s, inference=inference, advanced=True)
    out = set()
    for r in rep.subjects(RDF.type, SH.ValidationResult):
        f = rep.value(r, SH.focusNode)
        fname = str(f) if isinstance(f, Literal) else str(f).rstrip("/").rsplit("/", 1)[-1]
        out.add((str(rep.value(r, SH.resultSeverity)).split("#")[-1],
                 name(rep.value(r, SH.sourceShape), s), fname))
    return out

def hdr(t): print("\n" + "=" * 70 + "\n" + t + "\n" + "=" * 70)
V, W = "Violation", "Warning"
failures = 0

# ------------------------------------------------------------------ 1
hdr("1. BASELINE")
base = results(data_graph())
print(f"   results on conformant example: {len(base)}", sorted(base) if base else "")
failures += bool(base)

# ------------------------------------------------------------------ 2
EXTENSION = """
ex:p-res     hmis:projectType 13 ; prov:wasDerivedFrom ex:hmis-enrollment-88 .
ex:assess-1  a hmis:CoordinatedEntryAssessment ; hmis:assessmentLevel "Housing Needs" .
ex:enc-1     a fhir:Encounter ; fhir:Encounter.class "AMB" .
ex:person-a  hmis:personalId "P-001" .
ex:stmt-1    prov:wasAttributedTo ex:cm-1 .
ex:req-2     a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ;
             ucm:hasLifecycleState hmis:Referred ; hmis:referralSource "CES" .
hmis:Referred a skos:Concept ; skos:inScheme hmis:ReferralStatus ; skos:exactMatch ucm:Pending .
ex:partner-cm a cco:ont00001262 .                     # typed only in CCO
ex:p-partner a ucm:Participation ; ucm:participatingEntity ex:partner-cm ;
             ucm:occursWithin ex:req-2 ; ucm:assumesRole ex:role-coord2 ;
             hmis:sourceSystem "Partner HMIS" .
ex:role-coord2 a ucm:CoordinatorRole .
"""
hdr("2. EXTENSION  adopter predicates, types, local vocabulary")
ext_none = results(data_graph(EXTENSION)) - base
print(f"   new results, no inference: {sorted(ext_none)}")
expected = {(W, "Participation-entityType", "p-partner")}
ok = ext_none == expected
print(f"   only the CCO-typed participant is flagged, as a Warning: {'PASS' if ok else 'FAIL'}")
failures += not ok
ext_owl = results(data_graph(EXTENSION), inference="owlrl")
print(f"   results with OWL RL inference (baseline + extension): {sorted(ext_owl) or 'none'}")
failures += bool(ext_owl)

# ------------------------------------------------------------------ 3
# A cross-client consent with a ten-year validity period, so the proxy's end is the only thing that lapses
LONG_CONSENT = (
    "ex:ci-long a ucm:ConsentInteraction ; ucm:hasConsentInteractionType ucm:ConsentGrant ; ucm:occursDuring ex:t-dana-grant . "
    "ex:p-long-grantor a ucm:Participation ; ucm:participatingEntity ex:dana ; ucm:occursWithin ex:ci-long ; "
    "ucm:assumesRole ex:role-consent-grantor . "
    "ex:p-long-proxy a ucm:Participation ; ucm:participatingEntity ex:dana ; ucm:occursWithin ex:ci-long ; "
    "ucm:assumesRole ex:role-consent-proxy ; ucm:consentOnBehalfOf ex:eli ; "
    'ucm:validTo "2031-04-10T00:00:00-07:00"^^xsd:dateTimeStamp . '
    "ex:cd-long a ucm:ConsentDirective ; ucm:recordsConsentFrom ex:ci-long ; "
    "ucm:consentSubject ex:p-dana-subject , ex:p-eli-subject ; ucm:permitsRecipient ex:org-shelter ; ucm:validDuring ex:t-long . "
    'ex:t-long a time:ProperInterval ; time:hasBeginning [ time:inXSDDateTimeStamp "2026-12-02T15:00:00-08:00"^^xsd:dateTimeStamp ] ; '
    'time:hasEnd [ time:inXSDDateTimeStamp "2036-12-02T00:00:00-08:00"^^xsd:dateTimeStamp ] . '
)
ACT_IN_2031 = (
    "ex:req-later a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:authorizedByConsent ex:cd-long ; "
    "ucm:occursDuring ex:t-2031 . "
    "ex:p-later a ucm:Participation ; ucm:participatingEntity ex:{person} ; ucm:occursWithin ex:req-later ; "
    "ucm:assumesRole ex:role-consent-client . "
    'ex:t-2031 a time:Instant ; time:inXSDDateTimeStamp "2031-06-01T09:00:00-07:00"^^xsd:dateTimeStamp .'
)

CASES = [
 ("D01 two participating entities",
  "ex:p-x a ucm:Participation ; ucm:participatingEntity ex:cm-1, ex:org-ecm ; ucm:occursWithin ex:req-1 .",
  {(V, "Participation-entity", "p-x")}),
 ("D02 participation with no process",
  "ex:p-x a ucm:Participation ; ucm:participatingEntity ex:cm-1 .",
  {(V, "Participation-process", "p-x")}),
 ("D03 literal as participating entity",
  'ex:p-x a ucm:Participation ; ucm:participatingEntity "Jane Doe" ; ucm:occursWithin ex:req-1 .',
  {(V, "Participation-entity", "p-x"), (W, "Participation-entityType", "p-x")}),
 ("D04 process claims a participation that occurs elsewhere",
  "ex:req-1 ucm:hasParticipant ex:p-res .",
  {(V, "ParticipationProcessConsistencyShape", "p-res")}),
 ("D05 entity claims a participation naming someone else",
  "ex:cm-1 ucm:participatesThrough ex:p-res .",
  {(V, "ParticipationEntityConsistencyShape", "p-res")}),
 ("D06 validTo before validFrom",
  'ex:p-x a ucm:Participation ; ucm:participatingEntity ex:cm-1 ; ucm:occursWithin ex:req-1 ; '
  'ucm:validFrom "2026-10-01T00:00:00Z"^^xsd:dateTimeStamp ; ucm:validTo "2026-09-01T00:00:00Z"^^xsd:dateTimeStamp .',
  {(V, "ParticipationValidityShape", "p-x")}),
 ("D07 both temporal encodings on one participation",
  "ex:p-cm ucm:enactiveDuring ex:t-assess .",
  {(W, "DualTemporalEncodingShape", "p-cm")}),
 ("D08 membership in two groups",
  "ex:mem-a ucm:membershipIn ex:hh-002 . ex:hh-002 a ucm:Household .",
  {(V, "Membership-group", "mem-a")}),
 ("D09 membership with no member",
  "ex:mem-x a ucm:Membership ; ucm:membershipIn ex:hh-001 .",
  {(V, "Membership-member", "mem-x")}),
 ("D10 handshake that negotiates nothing",
  "ex:hs-x a ucm:Handshake .",
  {(V, "Handshake-negotiates", "hs-x"), (W, "CoordinativeActivityShape", "hs-x")}),
 ("D11 handshake cycle",
  "ex:hs-a a ucm:Handshake ; ucm:negotiates ex:hs-b . ex:hs-b a ucm:Handshake ; ucm:negotiates ex:hs-a .",
  {(V, "HandshakeAcyclicShape", "hs-a"), (V, "HandshakeAcyclicShape", "hs-b"),
   (W, "CoordinativeActivityShape", "hs-a"), (W, "CoordinativeActivityShape", "hs-b")}),
 ("D12 two lifecycle states",  # req-1 is closed, so Pending also contradicts its closure reason
  "ex:req-1 ucm:hasLifecycleState ucm:Pending .",
  {(V, "LifecycleState-single", "req-1"), (W, "ClosedWhilePendingShape", "req-1")}),
 ("D13 lifecycle state as a literal",
  'ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:hasLifecycleState "pending" .',
  {(V, "LifecycleState-single", "req-x"), (W, "LifecycleState-anchored", "req-x")}),
 ("D14 local state concept, unmapped",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:hasLifecycleState ex:OnHold . "
  "ex:OnHold a skos:Concept ; skos:inScheme ex:LocalStates .",
  {(W, "LifecycleState-anchored", "req-x")}),
 ("D15 projection with no backing participation",
  "ex:sci-1 a ucm:SocialCareInteraction ; ucm:hasClient ex:person-a .",
  {(W, "ProjectionBackingShape", "sci-1")}),
 ("D16 coordination request with no focus",
  "ex:req-x a ucm:CoordinationRequest .",
  {(W, "CoordinativeActivityShape", "req-x")}),
 ("D17 statement with two dates",
  'ex:stmt-1 ucm:statementDate "2026-09-04T09:00:00-07:00"^^xsd:dateTime .',
  {(V, "Statement-date", "stmt-1")}),
 ("D18 statement with no context",
  'ex:stmt-x a ucm:ObservationStatement ; ucm:statementDate "2026-09-04T09:00:00-07:00"^^xsd:dateTime .',
  {(W, "Statement-context", "stmt-x")}),
 ("D19 temporal context as a bare literal",
  'ex:enc-1 ucm:occursDuring "2026-09-05"^^xsd:date .',
  {(V, "TemporalEntityShape", "2026-09-05")}),
 ("D20 interval that ends before it begins",
  "ex:enc-1 ucm:occursDuring ex:t-bad . ex:t-bad a time:ProperInterval ; "
  'time:hasBeginning [ time:inXSDDateTimeStamp "2026-09-05T12:00:00-07:00"^^xsd:dateTimeStamp ] ; '
  'time:hasEnd [ time:inXSDDateTimeStamp "2026-09-05T11:00:00-07:00"^^xsd:dateTimeStamp ] .',
  {(V, "TemporalOrderShape", "t-bad")}),
 ("D21 statement date as free text",
  'ex:stmt-y a ucm:SocialCareStatement ; ucm:madeWithinContext ex:ctx-housing ; ucm:statementDate "last Tuesday" .',
  {(V, "Statement-date", "stmt-y")}),
 ("D22 two closure reasons",
  "ex:req-1 ucm:hasClosureReason ucm:OutOfArea .",
  {(V, "ClosureReason-single", "req-1")}),
 ("D23 referral disposition as a literal",
  'ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:hasReferralDisposition "accepted" .',
  {(V, "ReferralDisposition-single", "req-x"), (W, "ReferralDisposition-anchored", "req-x")}),
 ("D24 concept from another scheme",
  "ex:hs-x a ucm:Handshake ; ucm:negotiates ex:req-1 ; ucm:hasHandshakeFulfillment ucm:HandoffAssumed .",
  {(W, "HandshakeFulfillment-anchored", "hs-x")}),
 ("D25 local commitment status, unmapped",
  "ex:commit-x a ucm:CareCommitment ; ucm:hasCommitmentStatus ex:Paused . "
  "ex:Paused a skos:Concept ; skos:inScheme ex:LocalStatuses .",
  {(W, "CommitmentStatus-anchored", "commit-x")}),
 ("D26 two handoff statuses",
  "ex:hs-1 ucm:hasHandoffStatus ucm:HandoffShared .",
  {(V, "HandoffStatus-single", "hs-1")}),
 ("D27 closure reason on a pending request",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; "
  "ucm:hasReferralDisposition ucm:ReferralPending ; ucm:hasClosureReason ucm:ClientUnreachable .",
  {(W, "ClosedWhilePendingShape", "req-x")}),
 ("D28 closure reason while the lifecycle state is pending",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; "
  "ucm:hasLifecycleState ucm:Pending ; ucm:hasClosureReason ucm:ClosedNoLongerNeeded .",
  {(W, "ClosedWhilePendingShape", "req-x")}),
 ("D29 delivery reported on a declined request",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:hasReferralDisposition ucm:ReferralDeclined . "
  "ex:hs-x a ucm:Handshake ; ucm:negotiates ex:req-x ; ucm:hasHandshakeFulfillment ucm:FulfillmentPartial .",
  {(W, "FulfillmentAfterDeclineShape", "hs-x")}),
 ("D30 delivery reported on a request whose adopter state matches Withdrawn",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:hasReferralDisposition hmis:Cancelled . "
  "hmis:Cancelled a skos:Concept ; skos:inScheme hmis:ReferralStatus ; skos:exactMatch ucm:ReferralWithdrawn . "
  "ex:hs-x a ucm:Handshake ; ucm:negotiates ex:req-x ; ucm:hasHandshakeFulfillment ucm:FulfillmentConfirmed .",
  {(W, "FulfillmentAfterDeclineShape", "hs-x")}),
 # ---- controls: must stay silent ----
 ("N01 handshake chain grounded in a focused process",
  "ex:hs-c a ucm:Handshake ; ucm:negotiates ex:hs-1 .",
  set()),
 ("N02 local state concept mapped with skos:exactMatch",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:hasLifecycleState ex:Queued . "
  "ex:Queued a skos:Concept ; skos:inScheme ex:LocalStates ; skos:exactMatch ucm:Pending .",
  set()),
 ("N03 projection backed by a subclass of the role",
  "ex:sci-1 a ucm:SocialCareInteraction ; ucm:hasClient ex:person-a ; ucm:hasParticipant ex:p-cli . "
  "ex:p-cli a ucm:Participation ; ucm:participatingEntity ex:person-a ; ucm:occursWithin ex:sci-1 ; "
  "ucm:assumesRole ex:r-intake . ex:r-intake a ex:IntakeClientRole . ex:IntakeClientRole rdfs:subClassOf ucm:ClientRole .",
  set()),
 ("N04 dateTimeStamp validity, correctly ordered",
  'ex:p-x a ucm:Participation ; ucm:participatingEntity ex:cm-1 ; ucm:occursWithin ex:req-1 ; '
  'ucm:validFrom "2026-09-01T00:00:00Z"^^xsd:dateTimeStamp ; ucm:validTo "2026-10-01T00:00:00Z"^^xsd:dateTimeStamp .',
  set()),
 ("N05 adopter closure reason mapped with skos:broadMatch",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:hasClosureReason hmis:NoBedsAvailable . "
  "hmis:NoBedsAvailable a skos:Concept ; skos:inScheme hmis:ExitReasons ; skos:broadMatch ucm:ProgramCapacity .",
  set()),
 ("N06 declined request closed with a reason, nothing delivered",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; "
  "ucm:hasReferralDisposition ucm:ReferralDeclined ; ucm:hasClosureReason ucm:ProgramCapacity . "
  "ex:hs-x a ucm:Handshake ; ucm:negotiates ex:req-x ; ucm:hasHandshakeFulfillment ucm:FulfillmentNotStarted .",
  set()),
 ("N07 closure reason selected at the top level",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; "
  "ucm:hasReferralDisposition ucm:ReferralAccepted ; ucm:hasClosureReason ucm:ClosedNotConnected .",
  set()),
 # ---- consent (minimal model) ----
 ("C01 directive with no subject",
  "ex:cd-x a ucm:ConsentDirective ; ucm:recordsConsentFrom ex:ci-jamie-grant ; "
  "ucm:validDuring ex:t-jamie-validity-1 ; ucm:permitsRecipient ex:org-clinic .",
  {(V, "ConsentDirective-subject", "cd-x"), (W, "GrantorIsSubjectOrProxyShape", "cd-x")}),
 ("C02 directive version from two interactions",
  "ex:cd-jamie-1 ucm:recordsConsentFrom ex:ci-jamie-amend .",
  {(V, "ConsentDirective-interaction", "cd-jamie-1")}),
 ("C03 recipient as a literal",
  'ex:cd-jamie-1 ucm:permitsRecipient "County clinic" .',
  {(V, "ConsentDirective-recipientKind", "cd-jamie-1")}),
 ("C04 purpose as a literal",
  'ex:cd-jamie-1 ucm:permitsPurpose "care coordination" .',
  {(V, "ConsentDirective-purpose", "cd-jamie-1")}),
 ("C05 directive with no validity period and no recipient",
  "ex:cd-x a ucm:ConsentDirective ; ucm:recordsConsentFrom ex:ci-jamie-grant ; ucm:consentSubject ex:p-jamie-subject .",
  {(W, "ConsentDirective-validity", "cd-x"), (W, "ConsentDirective-recipient", "cd-x")}),
 ("C06 two validity periods on one version",
  "ex:cd-jamie-1 ucm:validDuring ex:t-dana-validity .",
  {(V, "ConsentDirective-validitySingle", "cd-jamie-1")}),
 ("C07 interaction typed as both grant and renewal",
  "ex:ci-jamie-grant ucm:hasConsentInteractionType ucm:ConsentRenewal .",
  {(V, "ConsentInteraction-type", "ci-jamie-grant")}),
 ("C08 local interaction type, unmapped",
  "ex:ci-x a ucm:ConsentInteraction ; ucm:hasConsentInteractionType ex:Reaffirmed ; ucm:occursDuring ex:t-jamie-grant . "
  "ex:Reaffirmed a skos:Concept ; skos:inScheme ex:LocalConsentEvents .",
  {(W, "ConsentInteractionType-anchored", "ci-x")}),
 ("C09 scope concept from another scheme",
  "ex:cd-jamie-1 ucm:hasConsentScope ucm:ConsentGrant .",
  {(W, "ConsentScope-anchored", "cd-jamie-1")}),
 ("C10 grant with no grantor",
  "ex:ci-x a ucm:ConsentInteraction ; ucm:hasConsentInteractionType ucm:ConsentGrant ; ucm:occursDuring ex:t-jamie-grant .",
  {(W, "ConsentGrantorShape", "ci-x")}),
 ("C11 someone else grants without a proxy role",
  "ex:p-x a ucm:Participation ; ucm:participatingEntity ex:dana ; ucm:occursWithin ex:ci-jamie-grant ; "
  "ucm:assumesRole ex:role-consent-grantor .",
  {(W, "GrantorIsSubjectOrProxyShape", "cd-jamie-1")}),
 ("C12 proxy acts for someone the directive does not cover",
  "ex:p-x a ucm:Participation ; ucm:participatingEntity ex:dana ; ucm:occursWithin ex:ci-jamie-grant ; "
  "ucm:assumesRole ex:role-consent-proxy ; ucm:consentOnBehalfOf ex:eli .",
  {(W, "GrantorIsSubjectOrProxyShape", "cd-jamie-1")}),
 ("C13 acts on someone's behalf without a proxy role",
  "ex:p-dana-grantor ucm:consentOnBehalfOf ex:eli .",
  {(W, "OnBehalfOfProxyShape", "p-dana-grantor")}),
 ("C14 interaction revokes a directive but is typed as an amendment",
  "ex:ci-jamie-amend ucm:revokes ex:cd-jamie-1 .",
  {(W, "RevocationShape", "ci-jamie-amend")}),
 ("C15 revocation that names no directive",
  "ex:ci-x a ucm:ConsentInteraction ; ucm:hasConsentInteractionType ucm:ConsentRevocation ; ucm:occursDuring ex:t-jamie-revoke .",
  {(W, "RevocationShape", "ci-x")}),
 ("C16 version chain that loops",  # the loop also makes version 2 superseded before the handshake
  "ex:cd-jamie-1 ucm:supersedes ex:cd-jamie-2 .",
  {(V, "SupersedesAcyclicShape", "cd-jamie-1"), (V, "SupersedesAcyclicShape", "cd-jamie-2"),
   (W, "ConsentEndedBeforeUseShape", "hs-jamie")}),
 ("C17 act before the consent's validity period begins",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:authorizedByConsent ex:cd-jamie-1 ; "
  'ucm:occursDuring ex:t-x . ex:t-x a time:Instant ; time:inXSDDateTimeStamp "2026-11-20T09:00:00-08:00"^^xsd:dateTimeStamp .',
  {(W, "ConsentInForceShape", "req-x")}),
 ("C18 act after the consent's validity period ends",
  "ex:req-x a ucm:CoordinationRequest ; ucm:hasActivityFocus ex:focus-1 ; ucm:authorizedByConsent ex:cd-dana ; "
  'ucm:occursDuring ex:t-x . ex:t-x a time:Instant ; time:inXSDDateTimeStamp "2028-01-10T09:00:00-08:00"^^xsd:dateTimeStamp .',
  {(W, "ConsentInForceShape", "req-x")}),
 ("C19 act after the version it cites was revoked",
  "ex:hs-x a ucm:Handshake ; ucm:negotiates ex:req-jamie ; ucm:authorizedByConsent ex:cd-jamie-2 ; "
  'ucm:occursDuring ex:t-x . ex:t-x a time:Instant ; time:inXSDDateTimeStamp "2027-07-01T09:00:00-07:00"^^xsd:dateTimeStamp .',
  {(W, "ConsentEndedBeforeUseShape", "hs-x")}),
 ("C20 act cites a version that was already superseded",
  "ex:hs-x a ucm:Handshake ; ucm:negotiates ex:req-jamie ; ucm:authorizedByConsent ex:cd-jamie-1 ; "
  "ucm:occursDuring ex:t-jamie-handshake .",
  {(W, "ConsentEndedBeforeUseShape", "hs-x")}),
 ("C21 act about Eli after he turns 18, under consent his parent gave as proxy",
  LONG_CONSENT + ACT_IN_2031.format(person="eli"),
  {(W, "ProxyAuthorityEndedShape", "req-later")}),
 # ---- controls: must stay silent ----
 ("N08 revocation with an adopter's mapped event type leaves earlier acts authorized",
  "ex:ci-x a ucm:ConsentInteraction ; ucm:hasConsentInteractionType hmis:ROIRevoked ; ucm:revokes ex:cd-dana ; "
  'ucm:occursDuring ex:t-x . ex:t-x a time:Instant ; time:inXSDDateTimeStamp "2027-05-01T09:00:00-07:00"^^xsd:dateTimeStamp . '
  "hmis:ROIRevoked a skos:Concept ; skos:inScheme hmis:ROIEvents ; skos:exactMatch ucm:ConsentRevocation .",
  set()),
 ("N09 act about the parent herself after the proxy's authority for her son ends",
  LONG_CONSENT + ACT_IN_2031.format(person="dana"),
  set()),
 ("N10 act about Eli after he turns 18, when he also consented for himself",
  LONG_CONSENT + ACT_IN_2031.format(person="eli") +
  " ex:p-eli-grantor a ucm:Participation ; ucm:participatingEntity ex:eli ; ucm:occursWithin ex:ci-long ; "
  "ucm:assumesRole ex:role-consent-grantor .",
  set()),
]
hdr(f"3. SEEDED DEFECTS AND CONTROLS  ({len(CASES)} cases)")
for label, ttl, exp in CASES:
    got = results(data_graph(ttl)) - base
    ok = got == exp
    failures += not ok
    print(f"   {'PASS' if ok else 'FAIL'}  {label}")
    if not ok:
        print(f"         expected {sorted(exp)}\n         got      {sorted(got)}")

# ------------------------------------------------------------------ 4
hdr("4. INFERENCE  an untyped participant")
UNTYPED = "ex:p-u a ucm:Participation ; ucm:participatingEntity ex:someone ; ucm:occursWithin ex:req-1 ."
for inf in ["none", "rdfs"]:
    got = results(data_graph(UNTYPED), inference=inf) - results(data_graph(), inference=inf)
    print(f"   inference={inf:5}  {sorted(got) or 'no results'}")

# ------------------------------------------------------------------ 5
hdr("5. CLOSURE  ParticipationShape with sh:closed true, same extension data")
CLOSE = "ucmsh:ParticipationShape sh:closed true ; sh:ignoredProperties ( <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> ) ."
closed = results(data_graph(EXTENSION), s=shapes_graph(CLOSE)) - results(data_graph(EXTENSION))
s_closed = shapes_graph(CLOSE)
_, rep, _ = validate(data_graph(EXTENSION), shacl_graph=s_closed, advanced=True)
preds = sorted({str(rep.value(r, SH.resultPath)) for r in rep.subjects(RDF.type, SH.ValidationResult)
                if rep.value(r, SH.sourceConstraintComponent) == SH.ClosedConstraintComponent})
print(f"   new Violations: {len(closed)} focus nodes")
for p in preds:
    tag = "UCM's OWN" if p.startswith("https://www.w3.org/ns/ucm#") else "adopter "
    print(f"     {tag}  {p}")

# ------------------------------------------------------------------ 6
hdr("6. LINT  the shapes file against its own convention")
lint = Graph(); lint.parse(f"{D}/ucm-shapes-lint.ttl", format="turtle")
def lint_results(sg):
    _, rep, _ = validate(sg, shacl_graph=lint, advanced=True)
    return sorted({(name(rep.value(r, SH.sourceShape), lint), name(rep.value(r, SH.focusNode), sg))
                   for r in rep.subjects(RDF.type, SH.ValidationResult)})
clean = lint_results(shapes_graph())
print(f"   current shapes file: {clean or 'clean'}")
failures += bool(clean)
MUTATION = (CLOSE + "\n"
            "ucmsh:NewShape a sh:NodeShape ; sh:targetClass ucm:Person ; "
            "sh:property [ sh:path ucm:affiliatedWith ; sh:minCount 1 ] .\n")
mutated = shapes_graph(MUTATION)
mutated.remove((URIRef("https://www.w3.org/ns/ucm#Participation-entityType"), SH.severity, None))
print("   mutated (closed w/o rationale; untiered new shape; Recommended shape missing severity):")
for r in lint_results(mutated):
    print("     ", r)

hdr("7. META-VALIDATION  SHACL-for-SHACL")
from pyshacl.errors import ReportableRuntimeError
for label, sg in [("ucm-core-shapes.ttl", shapes_graph()), ("ucm-shapes-lint.ttl", lint)]:
    try:
        validate(data_graph(), shacl_graph=sg, advanced=True, meta_shacl=True)
        print(f"   {label}: valid")
    except ReportableRuntimeError as e:
        failures += 1
        print(f"   {label}: FAILED  {str(e).splitlines()[0]}")

hdr(f"SUMMARY  {'ALL PASS' if failures == 0 else f'{failures} FAILURE(S)'}")
sys.exit(1 if failures else 0)
