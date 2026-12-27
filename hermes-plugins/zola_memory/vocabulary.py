"""Phase 11 vocabularies. One source. No claim table is created here.

Today's consolidator still writes the six kinds it writes now. ``org`` and
``other`` stay legal on the existing entities table. The thirteen canonical
kinds are what a later track's lookup will accept.
"""

from __future__ import annotations

from typing import Tuple

# Design §4, stored spellings. pet, object, and account are the confirmed forms.
CANONICAL_KINDS: Tuple[str, ...] = (
    "self",
    "principal",
    "person",
    "vehicle",
    "organisation",
    "place",
    "event",
    "project",
    "device",
    "pet",
    "object",
    "account",
    "topic",
)

# Accepted on today's entities table only. Not renamed in T0.
# v4 rewrites org to organisation. other stays on rows already stored.
LEGACY_ENTITY_KINDS: Tuple[str, ...] = ("org", "other")

ANCHOR_SELF_ID = "self"
ANCHOR_PRINCIPAL_ID = "principal"
ANCHOR_IDS: Tuple[str, ...] = (ANCHOR_SELF_ID, ANCHOR_PRINCIPAL_ID)

# Lookup attached to the existing entities table.
ENTITY_TABLE_KINDS: Tuple[str, ...] = CANONICAL_KINDS + LEGACY_ENTITY_KINDS

# Kinds the consolidator offered before T1. The live enum is the 11
# non-anchor canonical kinds. These six stay as the record of that older set.
CONSOLIDATOR_KINDS: Tuple[str, ...] = (
    "person",
    "project",
    "vehicle",
    "place",
    "org",
    "other",
)

# Proposed for T1/T2. Not attached to a table until that track imports entities.
FUTURE_ENTITY_KINDS: Tuple[str, ...] = CANONICAL_KINDS

# Design §5 stored predicates, including why_it_matters. Not a table in T0.
STORED_PREDICATES: Tuple[str, ...] = (
    "parent_of",
    "partner_of",
    "friend_of",
    "knows",
    "neighbour_of",
    "works_for",
    "reports_to",
    "colleague_of",
    "client_of",
    "member_of",
    "lives_at",
    "household_member_of",
    "owns",
    "uses",
    "leases",
    "located_at",
    "works_at",
    "frequents",
    "involved_in",
    "leads",
    "blocked_by",
    "attends",
    "organises",
    "held_at",
    # P11-T2: event time. Conditions stay in CONDITIONS so that list stays disjoint.
    "occurs_at",
    "about",
    "cares_for",
    "pet_of",
    "provides_service_to",
    "device_of",
    "paired_with",
    "endpoint_of",
    "why_it_matters",
)

# Derived tokens use the _of form, plus the two vehicle phrases the speaker kept.
DERIVED_TOKENS: Tuple[str, ...] = (
    "child_of",
    "sibling_of",
    "half_sibling_of",
    "grandparent_of",
    "grandchild_of",
    "aunt_or_uncle_of",
    "cousin_of",
    "in_law_of",
    "step_relation_of",
    "friend_of_friend_of",
    "coworker_of",
    "co_resident_of",
    "co_attendee_of",
    "family_vehicle",
    "other_owned_vehicle",
)

# Condition names seeded now. Not stored predicates.
# P11-T2: the claim lookup unions this tuple with STORED_PREDICATES. It is not appended here.
CONDITIONS: Tuple[str, ...] = ("running_state", "in_shop")

# P11-T2: closed claim vocabularies. Sensitivity matches the entity column and design §13.
CLAIM_KINDS: Tuple[str, ...] = (
    "event",
    "statement",
    "condition",
    "relationship",
    "attribute",
    "plan",
    "preference",
    "commitment",
    "inference",
    "request",
    "intention",
    "attempt",
    "confirmed",
    "downstream",
)
CLAIM_CHANNELS: Tuple[str, ...] = (
    "conversation",
    "text",
    "email",
    "calendar",
    "contacts",
    "notification",
    "zola_inference",
    "tool_result",
    "web",
)
INDEPENDENCE_EVIDENCE: Tuple[str, ...] = (
    "firsthand",
    "unshared_detail",
    "before_contact",
)
SENSITIVITY_VALUES: Tuple[str, ...] = ("ordinary", "personal", "sensitive")
RECORD_STATES: Tuple[str, ...] = ("active", "superseded", "retracted", "forgotten")
BATCH_KINDS: Tuple[str, ...] = ("write", "undo")
LINK_KINDS: Tuple[str, ...] = (
    "supersedes",
    "retracts",
    "disputes",
    "supports",
    "derived_from",
)
SUPPORT_ROLES: Tuple[str, ...] = ("evidence", "confirmation", "echo")
L1_TEXT_LIMIT = 300
SOURCE_REF_LIMIT = 128
