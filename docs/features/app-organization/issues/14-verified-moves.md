# 14. Verify each simulated launcher change

**Status:** ready-for-agent

[Specification](../spec.md) · [Requirements](../spec.md#approval-and-recovery) · [Delivery rules](../spec.md#delivery-rules) · [Acceptance scenarios](../spec.md#acceptance-scenarios)

**User stories:** 20–23, 26

## What to build

Demonstrate controlled application to a simulated launcher with progress and a trustworthy Activity result.

## Implementation recommendation

- **Model:** `gpt-6.3-astra`
- **Thinking:** `xhigh`

A successful gesture can have the wrong visible effect. Execution must stop before another action.

## Acceptance criteria

- [ ] Use the study findings to model supported and unsupported cases. Limit execution to a simulator and keep all live input paths disabled, including when study evidence is missing.
- [ ] Record the attempt before the first move. Allow only local operations from the reviewed plan. Verify the selected view and expected result of each move, folder creation and rename before advancing.
- [ ] On a call, disconnect, owner input, unexpected screen or inconclusive result, issue no further action. Show completed, pending and uncertain steps separately.
- [ ] Simulate a claimed successful gesture with the wrong destination, a rejected operation and a complete run. Check Activity, the untouched other view and refusal of arbitrary commands.

## Blocked by

- [02 Assess Samsung One UI Home safely](02-one-ui-study.md)
- [13 Review one exact arrangement](13-plan-review.md)
