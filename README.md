# DataPulse

DataPulse profiles and validates CSV files locally with PySpark. The Streamlit dashboard shows which rules failed, lets you inspect affected rows, and exports a validation report. Kenny uses Ollama's `qwen3:4b` to prioritize fixes and gives the CSV a short roast.

## Windows setup

Use Python 3.12 and OpenJDK 21. Set `JAVA_HOME` to your JDK directory before starting Spark.

```powershell
$env:JAVA_HOME = 'C:\path\to\jdk-21'
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m streamlit run app.py
```

Open [DataPulse on localhost](http://127.0.0.1:8501).

## Enable Kenny

Start [Ollama for Windows](https://docs.ollama.com/windows), then download the local model in PowerShell.

```powershell
ollama pull qwen3:4b
```

DataPulse defaults to `http://127.0.0.1:11434` and `qwen3:4b`. Use `OLLAMA_HOST` for a different loopback endpoint and `OLLAMA_MODEL` for a different local model. Use Ollama's local-only mode by setting `OLLAMA_NO_CLOUD=1` before starting the server.

Kenny receives aggregate rule counts, rates, and generated IDs. Ollama returns a focus rule and ordered action IDs. DataPulse checks those against the current validation results, then renders a reviewed roast and action text with counts directly from Spark. If Ollama is unavailable or returns an invalid plan, Kenny uses local templates. The application requires no API key.

## Try the demo

1. Choose **Use the demo CSV**, keep the default rules, and select **Run validation**.
2. Verify that the dashboard reports **8 rows checked, 7 affected rows, and 10 rule failures**.
3. Filter by `email` to see the single invalid address. Select **Download validation report** for the rule counts, eligible rows, and failure rates.
4. Select **Generate Kenny's summary** for the roast and prioritized fixes.

The fixture in [data/demo.csv](data/demo.csv) includes two full-row duplicate records, four duplicate-key records, and one failure each for required name, email, date, and decimal. A record can fail more than one rule.

Uploads must have UTF-8 text, a unique name for each column, and consistent field counts. The upload limit is 20 MB. DataPulse holds the parsed file in the active session and displays up to 100 records at a time for a selected filter.

## Verify

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:DATAPULSE_TEST_OLLAMA = '1'
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The second run also exercises the live Ollama response in the dashboard. Start Ollama and pull the model before running it.

See [the build plan](PLAN.md) for checkpoint acceptance criteria and [the design system](DESIGN_SYSTEM.md) for dashboard conventions.
