<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Next.js-14-000000?style=for-the-badge&logo=nextdotjs&logoColor=white" alt="Next.js" />
  <img src="https://img.shields.io/badge/FastAPI-Bridge-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="API Bridge" />
  <img src="https://img.shields.io/badge/LangChain-AI-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white" alt="LangChain" />
  <img src="https://img.shields.io/badge/Qdrant-Vector%20DB-E50054?style=for-the-badge" alt="Qdrant" />
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" alt="License" />
</p>

<h1 align="center">🏛️ Tender Intelligence Studio (TIS)</h1>
<h3 align="center">Enterprise Map-Reduce Tender Analysis & Bid Decision Support System</h3>
<p align="center"><i>Transforming 300+ page PDFs into actionable intelligence through parallel AI agents.</i></p>

---

## 📋 Table of Contents

1.  [Problem Statement](#-problem-statement)
2.  [Our Solution](#-our-solution--tender-intelligence-studio)
3.  [Key Differentiator — The Map-Reduce Engine](#-key-differentiator--the-map-reduce-engine)
4.  [System Architecture](#-system-architecture)
5.  [Tech Stack](#-tech-stack)
6.  [Getting Started — Installation & Setup](#-getting-started--installation--setup)
7.  [Platform Deep Dive — Page-by-Page Walkthrough](#-platform-deep-dive--page-by-page-walkthrough)
8.  [The 9-Stage Processing Pipeline](#-the-9-stage-processing-pipeline)
9.  [Analysis Dimensions](#-analysis-dimensions)
10. [Project Structure](#-project-structure)

---

## 🎯 Problem Statement

> **Operational Challenge:** Government and enterprise tender documents are notoriously massive (often exceeding 300 pages), deeply complex, and filled with legalese. Reading them to make a "Go / No-Go" bid decision takes days of manual effort by domain experts.

### Why It's Hard Today

| Challenge | Description |
|---|---|
| **Brittle Data Extraction** | Traditional parsers rely on regex or rigid JSON schemas (e.g., looking exactly for `{"budget": ...}`). If the document format changes slightly, the extraction completely fails. |
| **Lost Context (Blind Chunking)** | Standard RAG slices PDFs blindly every 500 tokens. This splits sentences in half, breaks tables across chunks, and loses critical hierarchical context (e.g., forgetting a chunk belongs to "Section 4.1.2 - Penalties"). |
| **Visual Data is Ignored** | Vital technical specifications are often locked inside tables and architectural diagrams, which traditional PDF text extractors completely ignore. |
| **LLM Context Limits** | You cannot pass a 300-page document into an LLM and ask it to "summarize." It will hallucinate, miss critical clauses, or hit token limits. |

### The Core Question We Solve

> **How can we rapidly ingest a 300-page tender, understand its complex layout, and generate a hyper-accurate, cited 30-page intelligence report without hitting LLM context limits or hallucinating?**

---

## 💡 Our Solution — Tender Intelligence Studio

**Tender Intelligence Studio (TIS)** is a full-stack, AI-powered command center that completely reimagines document processing. We abandoned rigid schemas and flat text extraction in favor of an **Enterprise Map-Reduce Architecture** and deep **Layout Semantics**.

### What Makes Us Different

We don't just extract keywords. We deploy **virtual domain experts** (agents) to analyze the tender.

```
┌─────────────────────┐     ┌──────────────────────┐     ┌─────────────────────────┐     ┌──────────────────────┐
│  1. DEEP INGEST      │ ──▶ │  2. HYBRID RETRIEVAL  │ ──▶ │  3. MAP-REDUCE          │ ──▶ │  4. FINAL OUTPUT      │
│  Extract Text,       │     │  Vector + BM25 fetch  │     │  Batch chunks, extract  │     │  20-page Markdown     │
│  Tables, & Hierarchy │     │  top 150 chunks       │     │  facts, and synthesize  │     │  report with citations│
└─────────────────────┘     └──────────────────────┘     └─────────────────────────┘     └──────────────────────┘
```

1.  **Ingest** — Using IBM Docling, we construct a semantic tree of the document, summarizing tables and images via Cloud Vision.
2.  **Retrieve** — For every dimension (e.g., Financial, Legal), we retrieve up to 150 highly relevant chunks.
3.  **Map-Reduce** — We split these chunks into batches. The AI extracts raw facts from each batch (Map), then synthesizes all facts into a cohesive essay (Reduce).
4.  **Chat** — Users can interact with the processed tender via a conversational AI copilot.

---

## ⭐ Key Differentiator — The Map-Reduce Engine

While most RAG applications pass 5 chunks to an LLM to answer a single question, our goal is to write a **comprehensive report** covering the entire document.

If we want to evaluate the **Financial Risk** of a 300-page document, we might need to read 150 different chunks spread across the PDF. Passing 150 chunks to an LLM at once causes the "Lost in the Middle" syndrome. 

### The Map-Reduce Flow

1. **Batching (Map)**: We split the 150 chunks into **5 batches of 30 chunks**. We prompt the LLM 5 separate times: *"Extract any financial facts from this batch and cite your source."*
2. **Synthesis (Reduce)**: We take the 5 raw fact sheets generated by the Map phase, combine them, and ask the LLM: *"Synthesize these facts into a cohesive, professional Financial Report. Preserve all citations."*

> **CRITICAL FEATURE: Mandatory Citations**
> Every single claim made by our AI contains a small-font citation pointing directly to the exact chunk ID it derived the information from (e.g., `The EMD is $50,000 <sub>[Source: Chunk 82]</sub>`). This guarantees **zero hallucinations**.

---

## 🏗 System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Next.js 14 + React)                    │
│                                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐ │
│  │ Dashboard    │  │ Ingest Engine│  │ Report Viewer│  │ AI Copilot  │ │
│  │ (Runs List)  │  │ (Upload UI)  │  │ (Markdown)   │  │ (Chat UI)   │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬──────┘ │
│         │                 │                 │                 │         │
└─────────┼─────────────────┼─────────────────┼─────────────────┼─────────┘
          │                 │                 │                 │
          ▼                 ▼                 ▼                 ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                      BACKEND (Python Processing API)                    │
│                                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐ │
│  │ Docling Parse│  │ Qdrant RAG   │  │ Map-Reduce   │  │ Chat Engine │ │
│  │ & Chunking   │  │ Vector DB    │  │ Analyzers    │  │ Memory Mgmt │ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └─────────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🛠 Tech Stack

### Backend & AI Pipeline
| Technology | Purpose |
|---|---|
| **Python 3.10+** | Core data processing language |
| **Docling (IBM)** | Advanced PDF Layout Parsing |
| **Qdrant** | Local Hybrid Vector Database (Dense + Sparse) |
| **FastEmbed** | High-speed local dense embeddings |
| **LangChain** | AI orchestration & Map-Reduce chains |
| **OpenAI / Ollama** | LLM Engine (GPT-4o-mini default) |

### Frontend
| Technology | Purpose |
|---|---|
| **Next.js 14** | React meta-framework (App Router) |
| **Tailwind CSS** | Styling & UI tokens (CDP aesthetic) |
| **React Markdown** | Rendering the 30-page AI reports |
| **Lucide React** | Premium icon suite |

---

## 🚀 Getting Started — Installation & Setup

### Prerequisites
* **Python** (3.10+)
* **Node.js** (v18+)

### Step 1: Clone the Repository
```bash
git clone https://github.com/your-username/tender-intelligence-studio.git
cd tender-intelligence-studio
```

### Step 2: Set Up the Python Backend
```bash
# Create and activate virtual environment
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Install all Python dependencies
pip install -r requirements.txt
```

### Step 3: Set Up the Next.js Frontend
```bash
# Open a NEW terminal window
cd web
npm install
```

### Step 4: Environment Variables
Create a `.env` file in the **root** of the project (next to `requirements.txt`):
```env
OPENAI_API_KEY=your_openai_api_key_here
TEXT_MODEL=gpt-4o-mini
VISION_MODEL=gpt-4o-mini
```

### Step 5: Run the Application
You only need to start the Next.js server. The Next.js API routes act as a bridge and will securely execute the Python backend processes.

```bash
cd web
npm run dev
```

> **✅ Open `http://localhost:3000`** in your browser. The Tender Intelligence Studio dashboard will load.

---

## 📱 Platform Deep Dive — Page-by-Page Walkthrough

The platform features a premium, CDP-style aesthetic with navy headers, crisp white cards, blue accent gradients, and smooth micro-animations.

### 🏠 1. Dashboard (`/`)
The command center. Displays all previously processed tenders.
* **KPI Metrics**: View total processed documents and system health.
* **Runs List**: A table of all historical analysis runs, showing status (Complete/Failed), timestamps, and quick-access links.

### 📥 2. Ingest Engine (`/tenders/new`)
The pipeline kickoff point.
* **Drag-and-Drop Zone**: Upload massive PDFs (up to 50MB natively).
* **Dimension Selector**: Checkbox grid to select which AI Agents to deploy (e.g., Financial, Legal, Strategic).
* **Live Initialization**: Clicking "Initialize AI Engine" triggers the backend Python script. 

### 📄 3. Report Viewer & Copilot (`/tenders/[runId]`)
The core workspace for bid managers.
* **Report Switcher**: A dropdown to easily toggle between the Executive Summary, Financial Analysis, Technical Scope, etc.
* **Markdown Viewer**: Renders the deep, multi-paragraph essays generated by the Map-Reduce engine.
* **Interactive Chat Copilot**: A slide-out panel allowing users to chat directly with the Vector DB. Ask "What are the penalty clauses?" and the copilot will return an exact answer with chunk citations.

---

## 🧠 The 9-Stage Processing Pipeline (Deep Dive)

TIS does not treat PDFs as flat strings. To achieve zero-hallucination intelligence, we built a highly rigorous, 9-stage data processing pipeline.

### Stage 1: Deep PDF Parsing & Ingestion
* **Tech Stack**: IBM Docling, Python
* **Implementation**: Standard text extractors (like PyPDF2) destroy document structure. We use the `DoclingParser` which runs advanced OCR and layout detection to identify bounding boxes. It categorizes every element on the page into types: `PARAGRAPH`, `HEADING`, `TABLE`, `FIGURE`, or `LIST_ITEM`. It inherently understands multi-column layouts, preventing text bleeding.

### Stage 2: Noise Filtering
* **Tech Stack**: Custom Python Heuristics (`NoiseFilter`)
* **Implementation**: Tenders contain massive amounts of repetitive noise. Our filter uses regex and positional heuristics to identify and purge headers, footers, page numbers, and repeating watermarks. This prevents the vector database from being polluted with useless text that degrades retrieval accuracy.

### Stage 3: Logical Reconstruction (Cross-Page Merging)
* **Tech Stack**: Python (`LogicalMerger`)
* **Implementation**: If a sentence or a table spans across a page boundary, traditional parsers break it into two disjointed elements. The `LogicalMerger` algorithm detects missing terminal punctuation at the end of a page and seamlessly stitches it to the continuation on the next page, restoring the integrity of the clause.

### Stage 4: Section Hierarchy Construction
* **Tech Stack**: Python Tree Algorithms (`HierarchyBuilder`)
* **Implementation**: We parse the font sizes, bolding, and Docling metadata to determine heading levels (`H1`, `H2`, `H3`). The algorithm builds a **Level-Wise Tree Structure**. Instead of a flat list, every paragraph or table is nested mathematically under its correct parent heading, preserving its spatial context in the document.

### Stage 5: Visual Understanding
* **Tech Stack**: Cloud Vision APIs (`gpt-4o-mini` vision), Async Python (`CloudUnderstanding`)
* **Implementation**: Tenders lock critical technical specs inside architecture diagrams and complex tables. We extract these images/crops and pass them through a Vision API. The model generates high-fidelity Markdown representations of tables and semantic descriptions of figures, injecting them back into the structural tree so they can be read by the text-based RAG.

### Stage 6: Intelligent Chunking Strategy
* **Tech Stack**: Python (`SemanticChunker`)
* **Implementation**: Standard RAG blindly chops text every 500 tokens, slicing clauses in half. Our semantic chunker traverses the Hierarchy Tree. It chunks content naturally at paragraph/table boundaries, but crucially, it **prepends the parent heading lineage** to every chunk (e.g., *Chunk 42 belongs to Section 4.1.2 - Penalties*).

### Stage 7: Vectorization & RAG
* **Tech Stack**: Qdrant Vector DB, FastEmbed (Dense), BM25 (Sparse)
* **Implementation**: We use a **Hybrid Search** strategy in Qdrant. `FastEmbed` generates dense vectors to capture semantic meaning (e.g., knowing "money" equals "funds"). Simultaneously, BM25 tokenizer generates sparse vectors for exact keyword matching (crucial for finding specific clause numbers or tender IDs).

### Stage 8: Multi-Agent Map-Reduce Analysis
* **Tech Stack**: LangChain, OpenAI API (`gpt-4o-mini`)
* **Implementation**: The core heavy-lifting engine. For any given dimension (e.g., Legal), the `HybridRetriever` pulls the top 150 chunks. These are split into 5 batches of 30. 
  1. **MAP**: The LLM extracts specific facts from each batch, appending strict source citations (`<sub>[Source: Chunk 45]</sub>`). 
  2. **REDUCE**: The 5 raw fact sheets are fed back into the LLM, which synthesizes them into a pristine, comprehensive Markdown essay.

### Stage 9: Interactive Chatbot
* **Tech Stack**: LangChain Memory, Qdrant, Next.js SSE (Server-Sent Events)
* **Implementation**: Post-processing, users can query the document dynamically. The chatbot uses a conversational retrieval chain, maintaining chat history, searching the Qdrant DB for context, and streaming the response back to the Next.js UI with precise chunk citations for every answer.

*(For detailed Mermaid diagrams of each stage, view the `workflow.md` file in the repository).*

---

## 🧭 Analysis Dimensions

The Map-Reduce engine supports 9 specialized analysis dimensions:

1. **Executive Summary**: Overview, objectives, budget, authority.
2. **Eligibility Analysis**: Turnover requirements, past experience, consortium rules.
3. **Technical Scope**: Deliverables, hardware/software specs, SLAs.
4. **Financial Analysis**: EMD, PBG, payment schedules, liquidated damages.
5. **Legal & Contractual**: Indemnities, termination clauses, dispute resolution.
6. **Compliance & Docs**: Mandatory checklists, formats, DSC rules.
7. **Timeline & Milestones**: Kick-off, phase-wise delivery, go-live dates.
8. **Risk Assessment**: High-threat score based on financial and legal anomalies.
9. **Strategic Alignment**: Evaluates the tender against a predefined organizational profile to output a Go/No-Go score.

---

## 📁 Project Structure

```text
TIS/
├── src/                      # Python AI Pipeline & Processing Engine
│   ├── agent/                # Map-Reduce logic, Prompts, and Copilot
│   ├── chunker.py            # Semantic hierarchy chunking
│   ├── hierarchy_builder.py  # Constructs logical document tree
│   ├── parser.py             # IBM Docling integration
│   ├── pipeline.py           # The 9-Stage Orchestrator
│   ├── retriever.py          # Qdrant Hybrid Search
│   ├── vector_store.py       # Qdrant DB manager
│   └── web_bridge.py         # Interface between Next.js and Python
├── web/                      # Next.js 14 Frontend Application
│   ├── app/                  # React Pages & Next.js API Routes
│   ├── components/           # Reusable UI (Navbar, Copilot panel)
│   ├── lib/                  # TypeScript types
│   ├── tailwind.config.ts    # Custom design tokens
│   └── package.json          # Node dependencies
├── output/                   # Auto-generated reports and Qdrant DBs
├── README.md                 # This file
├── workflow.md               # Pipeline architecture & Mermaid diagrams
└── requirements.txt          # Python dependencies
```

---

<p align="center">
  <b>Built for Enterprise Bid Management</b><br/>
  <i>Tender Intelligence Studio — Turning unstructured data into strategic victories.</i>
</p>
