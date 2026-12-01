# DataPulse contributor instructions

- Define a verifiable goal and a short plan before each checkpoint. Follow the sequence in PLAN.md and consult DESIGN_SYSTEM.md before changing the dashboard.
- Use Spark as the source for all quality metrics. Keep rule evaluation independent of Streamlit and Ollama.
- Preserve original CSV text. Keep uploads and affected records local. Use synthetic data in the repository and avoid logging uploaded fields.
- Give Kenny only aggregate counts, rates, rule types, and generated IDs. Treat model output as untrusted. Validate focus and action IDs against the current failed rules, render the approved copy as plain text, and fall back to local templates on failure.
- Keep Kenny's humor brief and directed at the CSV. Display measured results from Spark independently of the generated advice.
- Verify each checkpoint against its acceptance criteria before committing and pushing it. Record clearly when a required verification cannot run.
