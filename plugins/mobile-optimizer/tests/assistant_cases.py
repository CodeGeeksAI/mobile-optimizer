"""Opt-in pytest inventory. Run with -p assistant_cases --collect-only.

A single pytest function counts once unless the parameters below distinguish
different requests, outcomes or failure conditions. Keep the first node ID
for each case, including when both providers or command routes exercise it.
"""

import json

import pytest

SUITES = {
    "assistant_budget",
    "assistant_phrases",
    "capabilities",
    "combined",
    "conversations",
    "disclosure",
    "file_dates",
    "investigation",
    "offline_language",
    "operator",
    "proposals",
    "provider_validation",
    "selection",
}

# Prefer the effective constraint or action over the surface wording. For
# adversarial inputs and compound questions the input itself is the test.
DISTINCT = {
    "refuse_private_or_unverifiable_templates": ("pattern", "meaning"),
    "halt_before_further_changes": ("reason",),
    "only_the_reviewed_fields_reach_the_provider": ("literal",),
    "no_consent_can_forward_forbidden_data": ("secret",),
    "disconnected_or_saved_report_never_runs_checks": ("question",),
    "composed_local_criteria": ("action", "fields"),
    "no_implicit_destination_or_approval": ("operation", "alias", "fields"),
    "ambiguous_or_unsupported_conditions_remain_unresolved": ("question",),
    "missing_rank_count_is_not_guessed": ("order",),
    "archive_space_disconnect_and_recovery": ("resume",),
    "literal_stays_local": ("expected", "exact"),
    "ranked_refinements_stay_local": ("frozen",),
    "no_frozen_reference_without_a_view": ("question",),
    "formats_replace_photo_view_locally": ("extensions",),
    "unsupported_keeps_view_private": ("question",),
    "untrusted_or_malformed_proposals": ("reply",),
    "local_media_scopes": ("category", "source"),
    "automatic_media_review": ("question",),
    "typed_clarification_is_local_and_preserves_filters": ("action",),
    "corrected_bounds_require_an_explicit_reply": ("fields",),
    "total_is_a_local_read_only_follow_up": ("expected",),
    "failed_dispatch_stays_on_requested_account": ("reason",),
    "no_bulk_edit_from_an_incomplete_scan": ("status",),
}


def pytest_collection_modifyitems(config, items):
    representatives = {}
    excluded = []
    for item in items:
        suite = item.path.stem.removeprefix("test_")
        # Skip the isolated budget counter check. The investigation suite
        # exercises consultation limits through a complete CLI request.
        if (
            suite not in SUITES
            or item.originalname
            == "test_a_scan_is_one_consultation_and_a_new_budget_is_explicit"
        ):
            excluded.append(item)
            continue
        name = item.originalname.removeprefix("test_")
        fields = DISTINCT.get(name, ())
        values = json.dumps(
            [item.callspec.params[key] for key in fields], sort_keys=True
        ).casefold()
        key = suite, name, values
        if key in representatives:
            excluded.append(item)
        else:
            representatives[key] = item
    if len(representatives) < 200:
        raise pytest.UsageError(f"Only {len(representatives)} assistant scenarios")
    config.hook.pytest_deselected(items=excluded)
    items[:] = representatives.values()
