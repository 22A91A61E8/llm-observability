# LLM Application Monitoring & Observability Platform

A production-grade, modular, and self-contained LLM Observability Platform to monitor, evaluate, and alert on Large Language Model applications in real-time. This project features automatic metric collection, cost calculations, custom quality heuristics, rolling anomaly alerting, and an interactive dashboard.

---

## 🏗️ Architecture Overview

The system operates as an inline middleware wrapper intercepts LLM request-response flows. The following Mermaid diagram outlines the system architecture:

```mermaid
graph TD
    User([User Application]) -->|LLM Request| Wrapper[LLMCallWrapper]
    Wrapper -->|1. Start Timer, Capture Metadata| Telemetry[Before Request State]
    Wrapper -->|2. Invoke API Call| LLM[LLM Service / Mock API]
    LLM -->|3. Yield Chunks / Text| Wrapper
    Wrapper -->|4. Capture End Time, Calculate Latency & TTFT| Telemetry
    Wrapper -->|5. Run Quality Evaluation| Heuristics[Quality Heuristics Engine]
    Heuristics -->|too_short, refusal, repetition, low_confidence, off_topic| Wrapper
    Wrapper -->|6. Calculate Estimated Cost| CostCalc[Model Pricing Engine]
    Wrapper -->|7. Formatted JSONL Schema| Logger[Thread-Safe / Exception-Safe Logger]
    Logger -->|Append Line| FileSystem[(logs/llm_logs.jsonl)]
    Wrapper -->|8. Inspect Last 10 Requests| Alerting[Error Rate Alerting System]
    Alerting -->|Error Rate > 20%| Console[🚨 Console Alert]
    Alerting -->|Web Message| Slack[Slack Webhook]
    
    FileSystem -->|Read Stream| Dashboard[Streamlit Analytics Dashboard]
    Dashboard -->|Interactive Visualizations| Admin([Operator/Developer UI])
```

---

## 📂 Project Structure

```
llm-observability/
├── app.py               # Main LLM application demonstrating instrumentation
├── llm_wrapper.py       # LLMCallWrapper class for capturing metrics
├── logger.py            # Reusable, thread-safe, exception-safe JSONL logger
├── quality_checks.py    # Implementation of 5 quality heuristics (including off-topic)
├── dashboard.py         # Streamlit dashboard containing the 5 required charts
├── alerting.py          # Alerting logic (last 10 requests, >20% threshold, Slack webhook)
├── simulate_load.py     # Script to generate 50+ diverse requests with anomalies
├── requirements.txt     # Dependency list (streamlit, sentence-transformers, etc.)
├── logs/
│   └── llm_logs.jsonl   # Local structured JSON Lines database file
├── screenshots/
│   └── dashboard.png    # Dashboard preview mockup screenshot
├── sample_output/
│   └── llm_logs_sample.jsonl # Sample telemetry outputs for review
└── README.md            # Project documentation, guides, and interview guide
```

---

## ⚙️ Setup and Installation

### Prerequisites
- Python 3.11
- Virtual environment manager (`venv` or `conda`)

### 1. Clone & Set Active Workspace
Navigate to the project directory:
```bash
cd C:\Users\Srikanth\.gemini\antigravity\scratch\llm-observability
```
*(Make sure to set this directory as your active workspace in your code editor).*

### 2. Install Dependencies
It is highly recommended to use a virtual environment:
```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

---

## 🚀 Execution & Verification

### Step 1: Run the Load Simulator
Generate a rich, multi-day historical log containing 80 simulated requests, complete with normal answers, slow response times, network exceptions, refusals, low confidence responses, repetitions, and off-topic dialogues:
```bash
python simulate_load.py
```
**Expected Console Output:**
```
Could not load sentence-transformers: ... Falling back to TF-IDF cosine similarity.
Generating 75 synthetic logs over the past 7 days...
Cleared existing logs for a fresh simulation run.
Generated 75 historical logs successfully.

--- Running 5 Live Instrumented Calls to Test Wrapper & Alerts ---
Executing Call 1 (Normal)...
Executing Call 2 (Triggering refusal)...
Executing Call 3 (Triggering too_short)...
Executing Call 4 (Triggering simulated failure 1)...
Executing Call 5 (Triggering simulated failure 2 to cross 20% error rate threshold)...

🚨 ALERT: Error rate exceeded threshold! Current: 30.0% (last 10 requests, 3 errors)

Simulation complete. logs/llm_logs.jsonl is populated with 80 requests.
```

### Step 2: Run the Streamlit Dashboard
Launch the interactive web-based monitoring control center:
```bash
streamlit run dashboard.py
```
This will open the dashboard in your default browser at `http://localhost:8501`.

---

## 📊 Dashboard Visualizations

The dashboard is built using Streamlit and features a dark theme design incorporating:
1. **Total Requests, Total Cost, Overall Error Rate, and Average Latency** metric panels using `st.metric()`.
2. **Request Volume (Requests per Hour)**: Bar chart displaying traffic frequency.
3. **Latency Percentiles (P50, P95, P99)**: Daily-grouped line charts detailing service level degradation.
4. **Daily Cost**: Cumulative daily expenses calculated using actual pricing schedules.
5. **Error Rate Trend**: A rolling 1-hour average error rate line chart tracking stability issues.
6. **Quality Flag Distribution**: A clean matplotlib donut/pie chart displaying the breakdown of triggered quality heuristic violations.
7. **Recent Anomalous Requests**: Interactive table highlighting responses containing errors or quality flags.

### Dashboard Preview
![Dashboard Screenshot](screenshots/dashboard.png)

---

## 🎯 Quality Heuristics Implementation

We evaluate responses against 5 separate heuristics in `quality_checks.py`:
1. **`too_short`**: Triggers if the word count is less than 20.
2. **`refusal`**: Triggers if the response contains standard refusal phrases like `"I cannot"`, `"I'm sorry"`, or `"I can't"` (case-insensitive).
3. **`repetition`**: Triggers if any sentence of 3 or more words appears 3 or more times.
4. **`low_confidence`**: Triggers if the response contains uncertainty qualifiers: `"might"`, `"maybe"`, `"possibly"`, `"it seems"`, or `"likely"`.
5. **`off_topic`**: Evaluates semantic similarity between prompt and response using `sentence-transformers` (`all-MiniLM-L6-v2`).
   - *Fallback Mechanism*: If `sentence-transformers` fails to import or download the weights, we seamlessly fallback to a **TF-IDF cosine similarity calculation** of term overlap to guarantee exception safety and offline operational readiness.

---

## 🔮 Future Enhancements

For enterprise-scale production deployments, the platform can be scaled using:
- **Langfuse / Phoenix Integration**: Export logged requests to open-source LLM tracing frameworks via standard SDK spans.
- **OpenTelemetry Standard**: Instrument wrappers to generate OTLP spans, exportable to Datadog, Honeycomb, or Dynatrace.
- **Prometheus & Grafana**: Expose a metrics endpoint (e.g. using `prometheus_client`) to scrape token rates, latency buckets, and error counts, rendering them in persistent Grafana panels.
- **Budget Monitoring**: Implement hard billing limits and automatically throttle users or routes once weekly budgets are exhausted.
- **User Feedback Loop**: Enable users to thumb-up/down responses in the UI, matching telemetry records to real-world user satisfaction data.
- **Evaluation & Guardrails**: Add LLM-as-a-judge evaluations and semantic moderation filters (e.g., Llama Guard) to block toxic generations inline.

---

## 🎓 Viva / Interview Q&A Preparation

**Q1: How does your implementation handle thread-safety during logging?**
> *Answer:* We use Python's `threading.Lock` within `logger.py` to wrap the file write operation. If multiple worker threads handle concurrent LLM requests, only one thread can hold the lock and write its JSON Line to the file at a time, preventing corrupted or overlapping lines.

**Q2: What is the benefit of using the JSON Lines (.jsonl) format over a standard JSON array file?**
> *Answer:* JSONL is highly efficient for log appending. A standard JSON array requires parsing the entire file, appending an item, and writing the whole array back (which is $O(N)$ write time and resource-heavy). With JSONL, we can open the file in append mode (`"a"`) and perform a constant time $O(1)$ write of a single line, minimizing memory usage and disk I/O.

**Q3: How does your instrumentation wrapper calculate latency for streaming calls?**
> *Answer:* In `llm_wrapper.py`, when a call yields a generator, `wrap_generator` catches the first yielded chunk to measure the Time-to-First-Token (`time_to_first_token_ms`). It continues to yield incoming chunks, rebuilding the text payload. When the generator completes or throws an exception, the total duration is measured to get `latency_ms`.

**Q4: Explain the fallback strategy for the `off_topic` quality heuristic.**
> *Answer:* The primary implementation uses the `sentence-transformers` library to calculate vector cosine similarity. However, downloading models requires heavy dependencies and internet access. If the import or download fails, the system catches the exception and falls back to a term-frequency TF-IDF style vector representation to compute cosine similarity, ensuring the application remains robust.
