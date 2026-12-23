# Keep desktop operations independent of the AI assistant

The desktop app runs the [connection check](../../GLOSSARY.md#connection-check),
storage analysis and file transfers through the existing local engine. Routing
every click through an AI assistant would make routine actions depend on model
availability and response time. Codex or Claude Code can interpret results,
recommend actions and coordinate steps through the same engine, subject to the
same previews, owner approvals and copy verification as manual actions.

## Consequences

The app checks for a phone automatically on launch and when a device connects.
It guides the owner through setup and retries without requiring a terminal or
an AI response. When the phone is awaiting authorization, ask the owner to
unlock it and approve the computer. When no phone is detected, offer checks
for the cable and USB debugging one at a time without claiming a known cause.
