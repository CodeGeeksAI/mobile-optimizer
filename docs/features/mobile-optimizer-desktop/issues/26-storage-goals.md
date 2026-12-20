# 26. Prepare a transfer from a storage goal

**Status:** ready-for-agent

[Specification](../spec.md) · [User stories 38](../spec.md#user-stories) · [Testing decisions](../spec.md#testing-decisions)

## What to build

The owner can ask to free a target amount of space and review a concrete transfer
proposal consistent with their exclusions.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `high`

The task connects goal interpretation to deterministic local arithmetic and the same
verified transfer used by manual controls.

## Acceptance criteria

- [ ] Ask the assistant for eligible criteria and compare candidate totals locally.
      Respect the current selection, explicit exclusions and saved destination. If the
      destination is missing, ask for a new one.
- [ ] Render the resulting selection, estimate, explanation and proposed copy or move.
      Never broaden criteria silently or authorize a transfer through a prompt.
- [ ] Use the six-video example with 20.4 GB toward a 20 GB goal. Excluding 2023 leaves
      7.5 GB. Show a 12.5 GB shortfall and offer refinement. Copy retains originals and
      therefore frees zero phone space.
- [ ] Change one item by hand and verify the final reviewed plan matches exactly.
      Execute through the normal guarded path against a simulated phone and show the
      observed free-space change.

## Blocked by

- [13 Move verified files and measure the result](13-verified-move.md)
- [25 Turn requests into reversible UI edits](25-text-controls.md)
