# Municipal Development Framework

Use one canonical skill directory under .agents/skills. For provider installation see
docs/skills.md. Follow the shared evidence, rights and checkpoint guidance in .agents/shared.

When a user asks about the population of a Czech municipality, read municipal-analysis
and carry the analysis through to a local, source-linked result in the current turn.
Run the CLI from a separate municipality workspace, including when you start the agent
in the framework checkout. Translate the natural-language question into a municipality name or code, a relevant
observation window and an optional projection endpoint. Set up the Python environment
if needed and use `municipal-framework demography` for standard public data. A prepared
profile or supplied data file is optional. Verify ambiguous places against official
codes and districts and use available context before asking the user.

Read the run validation and evidence, check the population balance and scenario
assumptions, then write a separate interpretation answering the question. Preserve
available work if a source or a scenario is unavailable. Use the existing workflow for
pinned historical profiles and retain their original numerical behavior. Keep the
deterministic outputs, agent interpretation and human approval as separate records.
When the user requests a web presentation, read municipal-publication and run
`municipal-framework publish-demography RUN --out SITE` on the verified autonomous
run, adding `--interpretation FILE --ai-tool NAME` for the separate AI narrative.
Use the actual AI tool name. Build and verify a local review candidate in the municipality
workspace; external publication or deployment requires explicit authorization.

Keep municipality-specific sources, findings, legal decisions and narratives in the
consuming municipality workspace. Report the workflows and checks actually executed.
