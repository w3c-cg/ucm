"""FHIR target: mapping overlay validation and the generated adapter"""

import functools
import importlib.util

import pytest
from fhir.resources.R4B.bundle import Bundle
from fhir.resources.R4B.provenance import Provenance

from ucm_codegen.builder import SpecBuilder
from ucm_codegen.fhir_target import FhirCompiler, FhirMapping, FhirMappingError
from ucm_codegen.generator import Generator
from ucm_codegen.utils import load_yaml_safe

from .conftest import EXAMPLE_TTL, FHIR_MAPPING, example_nodes

TIME = "http://www.w3.org/2006/time#"


@functools.lru_cache(maxsize=1)
def time_nodes():
    """The example's time instants and intervals as JSON-LD nodes. The API examples frame only
    typed UCM nodes, so these are added back for dateTime, periods and Provenance.recorded."""
    from pyld import jsonld
    from rdflib import Graph, URIRef
    from rdflib.namespace import RDF
    data = Graph().parse(EXAMPLE_TTL)
    keep = Graph()
    for cls in ("Instant", "ProperInterval"):
        for subject in data.subjects(RDF.type, URIRef(TIME + cls)):
            for triple in data.cbd(subject):
                keep.add(triple)
    expanded = jsonld.from_rdf(keep.serialize(format="nt"), {"format": "application/n-quads"})
    compact = jsonld.compact(expanded, {"time": TIME})
    return compact.get("@graph", [compact] if "@id" in compact else [])


def load_adapter(tmp_path_factory, compilation, profile, name):
    """Compile as the build does: the API profile's scheme bindings type governsAction and the like"""
    mapping = FhirMapping.model_validate(load_yaml_safe(FHIR_MAPPING))
    api = SpecBuilder(compilation.ir, profile)
    source = Generator().generate_fhir_adapter(FhirCompiler(compilation.ir, mapping, api).compile())
    path = tmp_path_factory.mktemp(name) / f"{name}.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def adapter(tmp_path_factory, compilation, profile):
    return load_adapter(tmp_path_factory, compilation, profile, "adapter_shipped")


@pytest.fixture(scope="module")
def regressed_adapter(tmp_path_factory, regressed_compilation, profile):
    return load_adapter(tmp_path_factory, regressed_compilation, profile, "adapter_regressed")


@pytest.fixture(scope="module")
def bundle(adapter, spec):
    bundle, warnings = adapter.to_fhir_bundle(example_nodes(spec) + time_nodes())
    assert warnings == EXPECTED_WARNINGS
    return bundle


# R4 limits the examples run into, each reported rather than written wrongly (none in the example)
EXPECTED_WARNINGS = []


def iri_of(resource):
    """A resource's UCM IRI: its identifier, or the node-iri extension on a type with no identifier (Provenance)"""
    if "identifier" in resource:
        return resource["identifier"][0]["value"]
    return next(x["valueUri"] for x in resource["extension"] if x["url"].endswith("#fhirNode"))


def resources(bundle):
    return {iri_of(e["resource"]).rsplit("/", 1)[-1]: e["resource"] for e in bundle["entry"]}


# ---------- Overlay validation ----------

def mapping_with(resources):
    return FhirMapping.model_validate({"resources": resources})


@pytest.mark.parametrize("resources, message", [
    ({"Client": {"resource": "Patient"}}, "unknown UCM class 'Client'"),
    ({"Person": {"resource": "Human"}}, "'Human' is not a FHIR R4 resource type"),
    ({"Person": {"resource": "Patient", "fields": {"subject": {"property": "hasPatient"}}}},
     "hasPatient has domain ucm:ClinicalEncounter, not applicable to ucm:Person"),
    ({"CoordinationRequest": {"resource": "Task", "fields": {"status": {
        "property": "hasLifecycleState", "transform": "code", "map": {"Open": "requested"}}}}},
     "['Open'] are not concepts of LifecycleState"),
    ({"Person": {"resource": "Patient", "by-role": {"Household": "Practitioner"}}},
     "Household is not a ucm:Role"),
], ids=["class", "resource", "domain", "concept", "role"])
def test_overlay_is_checked_against_the_ir(compilation, resources, message):
    with pytest.raises(FhirMappingError) as error:
        FhirCompiler(compilation.ir, mapping_with(resources)).compile()
    assert any(message in e for e in error.value.errors), error.value.errors


def test_overlay_rejects_unknown_keys():
    with pytest.raises(ValueError):
        FhirMapping.model_validate({"resources": {"Person": {"resource": "Patient", "feilds": {}}}})


# ---------- UCM → FHIR ----------

def test_bundle_is_valid_fhir(bundle):
    Bundle.model_validate(bundle)
    assert bundle["type"] == "collection"


def test_resource_types_and_identity(bundle):
    found = resources(bundle)
    assert {k: r["resourceType"] for k, r in found.items()} == {
        "cm-1": "Practitioner",    # assumes CoordinatorRole
        "person-a": "Patient",     # PatientRole / ResidentRole: default
        "org-ecm": "Organization",
        "org-fund": "Organization",
        "hh-001": "Group",
        "enc-1": "Encounter",
        "req-1": "Task",
        "stmt-1": "Observation",   # HousingEligibilityStatement via HousingStatement
        # consent examples: people, organizations, the requests that cite consent
        **{p: "Patient" for p in ("jamie", "dana", "eli")},
        **{o: "Organization" for o in ("org-clinic", "org-housing", "org-shelter")},
        **{r: "Task" for r in ("req-jamie", "req-eli")},
        # one Provenance per consent interaction; directives are not exported as Consent (yet)
        **{i: "Provenance" for i in ("ci-jamie-grant", "ci-jamie-amend", "ci-jamie-revoke", "ci-dana-grant")},
    }
    assert found["req-1"]["meta"]["tag"] == [{"system": "https://www.w3.org/ns/ucm#", "code": "CoordinationRequest"}]


def test_task_from_coordination_request(bundle):
    task = resources(bundle)["req-1"]
    assert task["status"] == "accepted"
    assert task["description"] == "Tenancy preservation"
    entries = {iri_of(e["resource"]): e["fullUrl"] for e in bundle["entry"]}
    assert task["requester"]["reference"] == entries["http://example.org/ucm/cm-1"]
    assert task["owner"]["reference"] == entries["http://example.org/ucm/org-fund"]
    assert "for" not in task  # no subject-role participation in the example


def test_encounter_keeps_the_patient_as_subject(bundle):
    encounter = resources(bundle)["enc-1"]
    assert "subject" in encounter
    assert "participant" not in encounter  # the only participation is PatientRole


def test_observation_follows_the_participation_chain(bundle):
    observation = resources(bundle)["stmt-1"]
    assert observation["code"]["coding"][0]["code"] == "HousingEligibilityStatement"
    assert observation["effectiveDateTime"] == "2026-09-02T10:45:00-07:00"  # read from the value object
    patient_url = next(e["fullUrl"] for e in bundle["entry"]
                       if iri_of(e["resource"]).endswith("person-a"))
    assert observation["subject"]["reference"] == patient_url


def test_namespace_drift_reaches_the_adapter(regressed_adapter, regressed_spec):
    bundle, warnings = regressed_adapter.to_fhir_bundle(example_nodes(regressed_spec))
    assert resources(bundle)["req-1"]["status"] == "draft"  # mapping default
    # the consent vocabularies drift too; outside Consent, only the request's status is affected
    assert [w for w in warnings if " Consent." not in w and " Provenance." not in w] == [
        "http://example.org/ucm/req-1 Task.status: 'ucm:Accepted' has no FHIR code in the mapping"]


def test_output_is_deterministic(adapter, spec, bundle):
    assert adapter.to_fhir_bundle(example_nodes(spec) + time_nodes())[0] == bundle


def test_multi_typed_node_is_mapped(adapter):
    """A node also typed owl:NamedIndividual (a full IRI, not a UCM class term) used to
    crash mapping_for()/_is_a() with TypeError: unhashable type 'list'; mapping and the
    resulting coding should use the real UCM term, not the generic co-type."""
    node = {
        "@id": "http://example.org/ucm/req-multi",
        "@type": ["http://www.w3.org/2002/07/owl#NamedIndividual", "CoordinationRequest"],
    }
    bundle, warnings = adapter.to_fhir_bundle([node])
    assert warnings == []
    tag = bundle["entry"][0]["resource"]["meta"]["tag"][0]["code"]
    assert tag == "CoordinationRequest"


# ---------- FHIR → UCM ----------

def facts(nodes, keys):
    """(subject, key, value) facts, unwrapping lists and compact/value-object aliases"""
    out = set()
    for node in nodes:
        for key, value in node.items():
            if key == "@id":
                continue
            term = next((t for t, aliases in keys.items() if key in aliases), key)
            for v in value if isinstance(value, list) else [value]:
                if isinstance(v, dict):
                    v = v["@value"] if "@value" in v else v.get("@id")
                out.add((node["@id"], term, v))
    return out


def test_round_trip_invents_nothing(adapter, spec, bundle):
    original = facts(example_nodes(spec) + time_nodes(), adapter.KEYS)
    back = facts(adapter.from_fhir_bundle(bundle), adapter.KEYS)
    assert back <= original, back - original


def test_round_trip_recovers_mapped_facts(adapter, bundle):
    back = facts(adapter.from_fhir_bundle(bundle), adapter.KEYS)
    ex = "http://example.org/ucm/"
    assert {
        (ex + "req-1", "hasLifecycleState", "Accepted"),
        (ex + "p-cm", "occursWithin", ex + "req-1"),
        (ex + "p-cm", "participatingEntity", ex + "cm-1"),
        (ex + "p-fund", "participatingEntity", ex + "org-fund"),
        (ex + "enc-1", "hasPatient", ex + "person-a"),
        (ex + "mem-a", "membershipIn", ex + "hh-001"),
        (ex + "person-a", "hasMembership", ex + "mem-a"),
        (ex + "stmt-1", "statementDate", "2026-09-02T10:45:00-07:00"),
        (ex + "cm-1", "@type", "Person"),
    } <= back


# ---------- Coded states (concept-coding) ----------

UCM_CODES = "https://www.w3.org/ns/ucm#"


def test_task_carries_disposition_and_closure_reason(bundle):
    task = resources(bundle)["req-1"]
    assert task["businessStatus"] == {"coding": [{"system": UCM_CODES, "code": "ReferralAccepted"}]}
    assert task["statusReason"] == {"coding": [{"system": UCM_CODES, "code": "ClosedConnected"}]}


def test_coded_states_round_trip(adapter, bundle):
    back = facts(adapter.from_fhir_bundle(bundle), adapter.KEYS)
    ex = "http://example.org/ucm/"
    assert {
        (ex + "req-1", "hasReferralDisposition", "ReferralAccepted"),
        (ex + "req-1", "hasClosureReason", "ClosedConnected"),
    } <= back


def test_adopter_concepts_keep_their_iri(adapter):
    """A concept outside UCM goes out as text plus its IRI and comes back unchanged"""
    local = "http://example.org/hmis#NoBedsAvailable"
    node = {"@id": "http://example.org/ucm/req-9", "@type": "CoordinationRequest", "hasClosureReason": local}
    bundle, warnings = adapter.to_fhir_bundle([node])
    assert warnings == []
    reason = bundle["entry"][0]["resource"]["statusReason"]
    assert reason["text"] == local
    back = facts(adapter.from_fhir_bundle(bundle), adapter.KEYS)
    assert ("http://example.org/ucm/req-9", "hasClosureReason", local) in back


@pytest.mark.parametrize("field, message", [
    ({"property": "hasActivityFocus", "transform": "concept-coding"},
     "transform concept-coding needs a property bound to a concept scheme"),
    ({"property": "hasClosureReason", "transform": "concept-coding", "map": {"OutOfArea": "x"}},
     "map and default do not apply"),
], ids=["unbound", "map"])
def test_concept_coding_is_checked(compilation, field, message):
    with pytest.raises(FhirMappingError) as error:
        FhirCompiler(compilation.ir, mapping_with({"CoordinationRequest": {"resource": "Task", "fields": {
            "statusReason": field}}})).compile()
    assert any(message in e for e in error.value.errors), error.value.errors



# ---------- Consent ----------

EX = "http://example.org/ucm/"


def url_of(bundle, local):
    return next(e["fullUrl"] for e in bundle["entry"] if iri_of(e["resource"]) == EX + local)


def by_identifier(element):
    return element["identifier"]["value"]


def test_directives_are_not_exported_as_consent(bundle):
    """R4 requires Consent.status; the minimal model derives status as of a time, which the
    adapter cannot compute, so directives travel only as Provenance targets (by identifier)"""
    assert not [e for e in bundle["entry"] if e["resource"]["resourceType"] == "Consent"]


# A test-only Consent mapping: exercises the mapping options (via, multi-hop paths, a code
# in another system, one-way, resource-types) on the minimal model. Not shipped: its
# constant status would be wrong for a revoked or superseded directive.
TEST_CONSENT = {"ConsentDirective": {"resource": "Consent", "constants": {"status": "active"}, "fields": {
    "scope": {"property": "hasConsentScope", "transform": "code", "one-way": True,
              "system": "http://terminology.hl7.org/CodeSystem/consentscope",
              "map": {"CrossProviderConsent": "patient-privacy", "CrossClientConsent": "patient-privacy"}},
    "category": {"property": "hasConsentScope", "transform": "concept-coding", "list": True},
    "patient": {"property": ["consentSubject", "participatingEntity"], "transform": "reference",
                "resource-types": ["Patient"]},
    "dateTime": {"property": ["recordsConsentFrom", "occursDuring", "time:inXSDDateTimeStamp"]},
    "performer": {"via": "recordsConsentFrom", "inverse": "occursWithin", "class": "Participation",
                  "roles": ["ConsentGrantorRole"], "property": "participatingEntity",
                  "transform": "reference", "list": True},
    "provision.period.start": {"property": ["validDuring", "time:hasBeginning", "time:inXSDDateTimeStamp"]},
    "provision.period.end": {"property": ["validDuring", "time:hasEnd", "time:inXSDDateTimeStamp"]},
}}}


@pytest.fixture(scope="module")
def consent_adapter(tmp_path_factory, compilation, profile):
    shipped = load_yaml_safe(FHIR_MAPPING)
    mapping = FhirMapping.model_validate({**shipped, "resources": {**shipped["resources"], **TEST_CONSENT}})
    api = SpecBuilder(compilation.ir, profile)
    source = Generator().generate_fhir_adapter(FhirCompiler(compilation.ir, mapping, api).compile())
    path = tmp_path_factory.mktemp("consent") / "adapter_consent.py"
    path.write_text(source, encoding="utf-8")
    spec = importlib.util.spec_from_file_location("adapter_consent", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_mapping_options_on_a_consent_directive(consent_adapter, spec):
    bundle, warnings = consent_adapter.to_fhir_bundle(example_nodes(spec) + time_nodes())
    # a cross-client directive has two subjects; R4 Consent.patient holds one
    assert warnings == [f"{EX}cd-dana Consent.patient: FHIR allows one value here; kept the first of 2"]
    Bundle.model_validate(bundle)
    consent = resources(bundle)["cd-jamie-1"]
    assert consent["scope"]["coding"][0] == {
        "system": "http://terminology.hl7.org/CodeSystem/consentscope", "code": "patient-privacy"}
    assert consent["category"] == [{"coding": [{"system": UCM_CODES, "code": "CrossProviderConsent"}]}]
    assert consent["patient"]["reference"] == url_of(bundle, "jamie")              # two hops
    assert consent["dateTime"] == "2026-12-01T10:00:00-08:00"                      # three hops
    assert [p["reference"] for p in consent["performer"]] == [url_of(bundle, "jamie")]  # via
    assert consent["provision"]["period"] == {"start": "2026-12-01T10:00:00-08:00", "end": "2027-12-01T00:00:00-08:00"}
    back = facts(consent_adapter.from_fhir_bundle(bundle), consent_adapter.KEYS)
    assert {
        (EX + "cd-jamie-1", "hasConsentScope", "CrossProviderConsent"),
        (EX + "cd-jamie-1", "consentSubject", EX + "p-jamie-subject"),
        (EX + "p-jamie-subject", "participatingEntity", EX + "jamie"),
    } <= back


@pytest.mark.parametrize("field, message", [
    ({"via": "recordsConsentFrom", "property": "participatingEntity"}, "via needs inverse"),
    ({"property": "hasConsentScope", "transform": "code", "coding": True}, "coding applies only to transform concept-coding"),
    ({"property": "hasConsentScope", "transform": "concept-coding", "system": "http://x"}, "system applies only to transform code"),
    ({"property": "consentSubject", "transform": "reference", "resource-types": ["Human"]}, "'Human' is not a FHIR R4 resource type"),
], ids=["via", "coding", "system", "resource-types"])
def test_consent_options_are_checked(compilation, profile, field, message):
    with pytest.raises(FhirMappingError) as error:
        FhirCompiler(compilation.ir, mapping_with({"ConsentDirective": {"resource": "Consent", "fields": {
            "x": field}}}), SpecBuilder(compilation.ir, profile)).compile()
    assert any(message in e for e in error.value.errors), error.value.errors


# ---------- Provenance for the consent interaction ----------

def test_provenance_from_interaction(bundle):
    prov = resources(bundle)["ci-jamie-grant"]
    assert prov["resourceType"] == "Provenance"
    assert [by_identifier(t) for t in prov["target"]] == [EX + "cd-jamie-1"]
    assert prov["recorded"] == "2026-12-01T10:00:00-08:00"
    assert prov["activity"] == {"coding": [{"system": UCM_CODES, "code": "ConsentGrant"}]}
    # the grantor is an agent; the subject is not an agent of the act
    assert [a["who"]["reference"] for a in prov["agent"]] == [url_of(bundle, "jamie")]
    assert prov["agent"][0]["role"][0]["coding"][0]["code"] == "ConsentGrantorRole"


def test_provenance_of_an_amendment_and_a_revocation(bundle):
    amend = resources(bundle)["ci-jamie-amend"]
    assert [by_identifier(t) for t in amend["target"]] == [EX + "cd-jamie-2"]   # the version it produced
    assert amend["activity"]["coding"][0]["code"] == "ConsentAmendment"
    revoke = resources(bundle)["ci-jamie-revoke"]
    assert [by_identifier(t) for t in revoke["target"]] == [EX + "cd-jamie-2"]  # the version it ended
    assert revoke["activity"]["coding"][0]["code"] == "ConsentRevocation"
    assert [a["who"]["reference"] for a in revoke["agent"]] == [url_of(bundle, "jamie")]


def test_provenance_names_the_proxy_principal(bundle):
    prov = resources(bundle)["ci-dana-grant"]
    proxy = next(a for a in prov["agent"] if "ConsentProxyRole" in [c["coding"][0]["code"] for c in a["role"]])
    assert proxy["who"]["reference"] == url_of(bundle, "dana")
    assert proxy["onBehalfOf"]["reference"] == url_of(bundle, "eli")


def test_provenance_needs_a_time(adapter):
    """Provenance.recorded is required in R4; an interaction with no time instant warns, one with it does not"""
    nodes = [
        {"@id": EX + "cd-t", "@type": "ConsentDirective", "recordsConsentFrom": [EX + "ci-t"]},
        {"@id": EX + "ci-t", "@type": "ConsentInteraction", "hasConsentInteractionType": "ConsentGrant",
         "occursDuring": [EX + "t-signed"]},
        {"@id": EX + "p-t", "@type": "Participation", "occursWithin": [EX + "ci-t"],
         "participatingEntity": [EX + "pat"], "assumesRole": [EX + "r-g"]},
        {"@id": EX + "r-g", "@type": "ConsentGrantorRole"},
        {"@id": EX + "pat", "@type": "Person"},
    ]
    _, warnings = adapter.to_fhir_bundle(nodes)
    assert f"{EX}ci-t Provenance.recorded: FHIR R4 requires a value here and UCM has none" in warnings
    nodes.append({"@id": EX + "t-signed", "time:inXSDDateTimeStamp": {"@value": "2026-10-05T10:00:00-05:00"}})
    bundle, warnings = adapter.to_fhir_bundle(nodes)
    assert not [w for w in warnings if "Provenance" in w]
    prov = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Provenance")
    assert prov["recorded"] == "2026-10-05T10:00:00-05:00"
    Provenance.model_validate(prov)


def test_provenance_round_trip(adapter):
    nodes = [
        {"@id": EX + "cd-t", "@type": "ConsentDirective", "recordsConsentFrom": [EX + "ci-t"]},
        {"@id": EX + "ci-t", "@type": "ConsentInteraction", "hasConsentInteractionType": "ConsentGrant",
         "occursDuring": [EX + "t-1"]},
        {"@id": EX + "ci-r", "@type": "ConsentInteraction", "hasConsentInteractionType": "ConsentRevocation",
         "revokes": [EX + "cd-t"], "occursDuring": [EX + "t-2"]},
        {"@id": EX + "t-1", "time:inXSDDateTimeStamp": {"@value": "2026-10-05T10:00:00-05:00"}},
        {"@id": EX + "t-2", "time:inXSDDateTimeStamp": {"@value": "2026-11-05T10:00:00-05:00"}},
        {"@id": EX + "p-t", "@type": "Participation", "occursWithin": [EX + "ci-t"],
         "participatingEntity": [EX + "pat"], "assumesRole": [EX + "r-g"]},
        {"@id": EX + "r-g", "@type": "ConsentGrantorRole"},
        {"@id": EX + "pat", "@type": "Person"},
    ]
    bundle, warnings = adapter.to_fhir_bundle(nodes)
    assert [w for w in warnings if "Provenance" in w] == [
        f"{EX}ci-r Provenance.agent: FHIR R4 requires a value here and UCM has none"]
    back = facts(adapter.from_fhir_bundle(bundle), adapter.KEYS)
    assert {
        (EX + "cd-t", "recordsConsentFrom", EX + "ci-t"),
        (EX + "ci-r", "revokes", EX + "cd-t"),
        (EX + "ci-t", "hasConsentInteractionType", "ConsentGrant"),
        (EX + "ci-r", "hasConsentInteractionType", "ConsentRevocation"),
        (EX + "p-t", "occursWithin", EX + "ci-t"),
        (EX + "p-t", "participatingEntity", EX + "pat"),
    } <= back
