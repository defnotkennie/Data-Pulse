# DataPulse

DataPulse profiles and validates CSV files locally with PySpark. The project uses Streamlit for the dashboard and Ollama's `qwen3:4b` for Kenny's optional remediation summaries.

## Windows setup

Use Python 3.12 and OpenJDK 21. In PowerShell, set `JAVA_HOME` to the JDK directory before starting Spark.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The bundled CSV in `data/demo.csv` contains eight synthetic records. It includes leading zeros, duplicate rows and keys, a missing name, and invalid email, date, and decimal values.

See [the build plan](PLAN.md) for checkpoint acceptance criteria and [the design system](DESIGN_SYSTEM.md) for dashboard conventions.
