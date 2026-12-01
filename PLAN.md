# DataPulse build plan

**Goal.** Deliver a Windows-first CSV profiling and validation app with a Streamlit dashboard and Kenny, a local Ollama assistant using `qwen3:4b`.

| Checkpoint | Acceptance criteria |
| --- | --- |
| 1. Setup and intake | Reject malformed CSV structure, preserve original field values, and read the demo through local Spark on a supported Java runtime. |
| 2. Profiling and validation | Verify seven affected records and ten rule failures in the eight-row demo. Validate dates, emails, decimals, missing cells, and duplicates. |
| 3. Dashboard and export | Verify upload, demo loading, rule controls, filtered previews, and exported rule counts in Streamlit. Follow DESIGN_SYSTEM.md. |
| 4. Kenny integration | Verify a live structured response from `qwen3:4b` and the fallback path. Validate recommendations against known rule IDs. |
| 5. End-to-end verification | Run the documented Windows setup and demo and confirm dashboard and report agreement. |

The dashboard configures rules and calls the Python pipeline. Spark produces column profiles, rule summaries, and bounded record previews. Kenny receives aggregate findings only. Spark metrics render directly from validation results, and deterministic advice remains available whenever Ollama cannot supply a valid response.
