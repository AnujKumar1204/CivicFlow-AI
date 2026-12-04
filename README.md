
<div align="center">

# CivicFlow AI

### AI-Powered Campus Complaint Intelligence & Autonomous Workforce Allocation

**From student complaints to intelligent campus resolution.**

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=flat-square&logo=pytorch&logoColor=white)
![DistilBERT](https://img.shields.io/badge/NLP-DistilBERT-FFD21E?style=flat-square)
![LangGraph](https://img.shields.io/badge/Agentic_AI-LangGraph-16803C?style=flat-square)
![OR-Tools](https://img.shields.io/badge/Optimization-OR--Tools-4285F4?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-61DAFB?style=flat-square&logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)

[Overview](#overview) • [Demo](#project-demo) • [Screenshots](#project-screenshots) • [Architecture](#architecture) • [AI Engineering](#ai-engineering) • [Installation](#quick-start)

</div>

---

## Overview

CivicFlow AI is an intelligent campus complaint management and workforce allocation system that integrates Machine Learning, Natural Language Processing, Agentic AI, geospatial intelligence and mathematical optimization.

Unlike traditional complaint management platforms that rely on manual classification and task assignment, CivicFlow AI understands natural-language complaints, detects duplicate incidents, dynamically determines priorities and automatically assigns maintenance tasks to eligible workers.

The objective is to reduce administrative effort, prevent duplicate maintenance tasks and improve campus resource utilization.

## Project Demo

<div align="center">

[![Watch Project Demo](https://img.shields.io/badge/Watch_Project_Demo-FF0000?style=for-the-badge&logo=youtube&logoColor=white)](YOUR_DEMO_VIDEO_LINK)



</div>

<!-- Replace YOUR_DEMO_VIDEO_LINK with your actual video URL. -->

## Project Screenshots


## Project Screenshots

<table>
  <tr>
    <td align="center" width="50%">
      <b>Admin Dashboard</b><br><br>
      <img src="./Demo/Screenshot%202026-12-04%20172045.png" alt="Admin Dashboard" width="100%">
    </td>
    <td align="center" width="50%">
      <b>Student Complaint Dashboard</b><br><br>
      <img src="./Demo/Screenshot%202026-12-04%20172131.png" alt="Student Dashboard" width="100%">
    </td>
  </tr>
  <tr>
    <td align="center" width="50%">
      <b>AI Student Complaint Analysis</b><br><br>
      <img src="./Demo/Screenshot%202026-12-04%20172144.png" alt="AI Complaint Analysis" width="100%">
    </td>
    <td align="center" width="50%">
      <b>Staff Dashboard</b><br><br>
      <img src="./Demo/Screenshot%202026-12-04%20172154.png" alt="Staff Dashboard" width="100%">
    </td>
  </tr>
</table>


---

## Core Features

| Feature | Description |
|---|---|
| Intelligent Classification | Fine-tuned DistilBERT classifies complaints into 12 categories. |
| Semantic Duplicate Detection | Identifies similar complaints using embeddings and geographical information. |
| Dynamic Prioritization | Determines incident priority using report-volume ranking and urgency rules. |
| Workforce Optimization | Assigns eligible workers using constraint-based mathematical optimization. |
| Agentic AI Workflow | Coordinates the complaint-resolution pipeline using LangGraph. |
| GPS & Geospatial Intelligence | Supports location-based incident detection and workforce allocation. |
| Role-Based Dashboards | Dedicated interfaces for students, staff and administrators. |
| Automated Monitoring | Retries unassigned tasks and escalates overdue incidents. |
| Resolution Verification | Staff upload completion evidence for administrator verification. |







## System Architecture

```text
             Student Complaint
                     │
                     ▼
          DistilBERT Classification
                     │
                     ▼
         Semantic Duplicate Detection
            ┌────────┼────────┐
            ▼        ▼        ▼
         Existing   New    Admin Review
         Incident Incident     │
            │        │         │
            └────────┼─────────┘
                     ▼
            Priority Calculation
                     │
                     ▼
              Task Generation
                     │
                     ▼
        OR-Tools Workforce Optimization
                     │
                     ▼
             Worker Assignment
                     │
                     ▼
             Task Completion
                     │
                     ▼
            Admin Verification
                     │
                     ▼
             Incident Resolved
```

The entire pipeline is orchestrated using **LangGraph**,
powered by **FastAPI** and **PostgreSQL/PostGIS**.



## AI Engineering

### 1. Complaint Classification — DistilBERT

A fine-tuned `distilbert-base-uncased` model automatically classifies student complaints into **12 campus service categories**.

**Inference pipeline:**

- Combine complaint title and description.
- Tokenize the text with a maximum sequence length of 128 tokens.
- Perform model inference using PyTorch.
- Apply softmax to obtain class probabilities.
- Return the predicted category, confidence and alternative predictions.
- Map the category to the responsible department and required skills.

**Why DistilBERT?**

DistilBERT provides contextual language understanding with lower computational requirements than BERT-base, making it suitable for efficient local inference.

### 2. Semantic Duplicate Detection — Sentence Transformers

The system uses `all-MiniLM-L6-v2` to convert complaint descriptions and addresses into **384-dimensional embeddings**.

Cosine similarity measures semantic similarity, while the Haversine formula calculates geographical distance.

| Parameter | Threshold |
|---|---:|
| Minimum text similarity | 0.60 |
| Duplicate text similarity | 0.75 |
| Address similarity | 0.65 |
| Geographical distance | 30 metres |

A complaint is considered a confirmed duplicate when:

- The complaint categories match.
- Text similarity is at least 0.75.
- Address similarity is at least 0.65 **or** geographical distance is within 30 metres.

Uncertain matches are routed for administrator review.

**Why Sentence Transformers?**

Unlike keyword matching, semantic embeddings identify complaints describing the same problem using different words. Geographical information helps distinguish similar problems occurring at different locations.

### 3. Dynamic Incident Prioritization

The priority algorithm ranks active incidents according to their report counts using relative percentiles.

| Percentile | Priority |
|---|---|
| ≥ 0.67 | High |
| ≥ 0.33 | Medium |
| Below 0.33 | Low |

The integrated priority service combines report-volume ranking with urgency rules and respects administrator overrides.

This provides an interpretable prioritization mechanism that responds to reporting activity while accounting for explicit urgency indicators.

### 4. Workforce Optimization — Google OR-Tools

Workforce allocation is formulated as a constraint-based optimization problem using the **CP-SAT solver**.

The optimizer considers:

- Incident priority.
- Worker availability and eligibility.
- Required maintenance skills.
- Existing workload and capacity.
- Geographical distance.
- Penalties for leaving tasks unassigned.

The ML team's original distance-based assignment cost is:

```text
Assignment Cost = Distance × Priority Weight
```

The integrated optimizer combines this distance term with staff eligibility and allocation constraints.

**Why OR-Tools?**

Workforce allocation requires discrete decisions under multiple constraints. CP-SAT provides a mathematical approach to finding feasible, optimized assignments instead of relying on manually defined worker-selection rules alone.

### 5. Agentic AI — LangGraph

LangGraph orchestrates the complete complaint-resolution lifecycle through a stateful graph containing specialized processing nodes.

| Node | Responsibility |
|---|---|
| Classification | Predict complaint category and confidence. |
| Duplicate Detection | Identify existing or new incidents. |
| Priority Prediction | Determine incident priority. |
| Task Generation | Create the maintenance task. |
| Workforce Optimization | Select eligible workers. |
| Notifications | Communicate assignment and status updates. |

The workflow supports conditional routing, database integration, automatic reassignment, background monitoring and decision tracing.

**Why LangGraph?**

LangGraph provides structured state management and conditional execution, making complex multi-stage workflows easier to control, extend and debug.

The system uses trained NLP models and predefined Python actions rather than depending on external generative LLM APIs.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Machine Learning | PyTorch, Hugging Face Transformers, DistilBERT |
| Semantic Intelligence | Sentence Transformers, MiniLM, Cosine Similarity |
| Mathematical Optimization | Google OR-Tools, CP-SAT |
| Agentic AI | LangGraph |
| Backend | FastAPI, SQLAlchemy, Alembic |
| Frontend | React, Vite, Recharts |
| Geospatial Processing | PostGIS, Leaflet, OpenStreetMap |
| Database | PostgreSQL |
| Authentication | JWT |
| Infrastructure | Docker Compose |

## Project Structure

```text
civicflow-integrated/
│
├── backend/
│   ├── app/
│   │   ├── ml/                  # Classification, duplicate detection, priority
│   │   │   ├── classifier.py
│   │   │   ├── classifier_model/
│   │   │   ├── duplicate.py
│   │   │   ├── priority.py
│   │   │   └── categories.py
│   │   │
│   │   ├── agent/
│   │   │   └── workflow.py      # LangGraph orchestration
│   │   │
│   │   ├── services/            # Workforce and incident management
│   │   ├── api/routes/          # REST API endpoints
│   │   └── models/              # Database models
│   │
│   ├── migrations/
│   ├── tests/
│   ├── seed_demo.py
│   └── requirements.txt
│
├── frontend/                    # React dashboards
├── ml/                          # Evaluation scripts
├── ml_original/                 # Original ML implementation
├── demo/                        # Project screenshots
├── docker-compose.yml
├── setup.bat
├── setup.sh
├── start.bat
├── start.sh
└── README.md
```

## Quick Start

### Prerequisites

| Requirement | Version |
|---|---|
| Python | 3.11–3.13 |
| Node.js | 22.13+ on 22.x LTS, or 24.x LTS |
| Docker Desktop | Recent version |
| Git | Recent version |

### 1. Clone the repository

```bash
git clone YOUR_REPOSITORY_URL
cd civicflow-integrated
```

Ensure the trained classifier weights and tokenizer files are available in `backend/app/ml/classifier_model/`.

### 2. Start Docker Desktop

Docker runs the PostgreSQL and PostGIS database environment.

### 3. Install dependencies

**Windows**

```powershell
.\setup.bat
```

**Linux / macOS**

```bash
chmod +x setup.sh start.sh
./setup.sh
```

The setup script installs dependencies, configures environment variables, applies database migrations and loads demonstration data.

### 4. Run the project

**Windows**

```powershell
.\start.bat
```

**Linux / macOS**

```bash
./start.sh
```

| Service | URL |
|---|---|
| Frontend | http://localhost:5173 |
| Backend API | http://127.0.0.1:8000 |
| API Documentation | http://127.0.0.1:8000/docs |

### Demo Accounts

| Role | Email | Password |
|---|---|---|
| Student | student@civicflow.edu | Student@123 |
| Staff | housekeeping1@civicflow.edu | Staff@12345 |
| Admin | admin@civicflow.edu | Admin@12345 |

These credentials are intended for local demonstration only.

## Testing & Evaluation

The repository includes evaluation scripts for duplicate detection and priority calculation, along with end-to-end workflow testing.

Evaluation focuses on:

- Classification accuracy, precision, recall and F1-score.
- Semantic duplicate detection.
- Workforce assignment feasibility.
- Complaint-to-resolution workflow correctness.

Run the end-to-end test with the demo database running:

```powershell
cd backend
.\venv\Scripts\python.exe tests\test_end_to_end.py
```

Verified numerical model-performance benchmarks are not currently published.

## Future Improvements

- Fairness-aware workforce allocation using completed task counts.
- Multilingual complaint classification.
- Computer vision-based complaint image analysis.
- Embedding caching for faster duplicate detection.
- Predictive maintenance and incident forecasting.
- Deployment and security hardening.

## Security

Before public deployment, replace demo credentials and JWT secrets. Do not commit private environment files or sensitive complaint evidence.

Large trained model files should be distributed using Git LFS or separate model hosting.

## License

License to be specified by the project authors.

---

<div align="center">

### CivicFlow AI

**Intelligent Complaints. Optimized Workforce. Smarter Campus.**

</div>
