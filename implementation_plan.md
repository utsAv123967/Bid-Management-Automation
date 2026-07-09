# Long-Form Tender Analysis Report (Enterprise Map-Reduce)

The goal is to shift from extracting 5-6 hardcoded JSON fields to generating a massive 20-30 page comprehensive analysis report using an **Enterprise-grade Map-Reduce** architecture. The generated report will be strictly structured around predefined subtopics and all claims must be backed by citations.

## Dynamic Chunk Sizing for 300-Page Documents
A standard 300-page tender contains roughly 1,500 chunks (~120,000 tokens). To ensure no detail is missed across such a massive document:
- We will retrieve **up to 150 chunks** per dimension (representing 10% of the entire document focused specifically on that topic).
- 150 chunks equals roughly 60,000 to 80,000 tokens. `gpt-4o-mini` has a 128,000 token context window, so it can easily ingest this.
- To prevent the LLM from hallucinating or summarizing too heavily, we will split these 150 chunks into **5 batches of 30 chunks** during the Map phase.

## Proposed Changes

### 1. Predefined Subtopics (`src/agent/prompts.py`)
Instead of a generic prompt, we will define 10-15 explicit subtopics for each of the 9 dimensions. For example, for **Financial Analysis**, the prompt will instruct the AI to explicitly cover:
1. Feasibility within the estimated budget
2. Earnest Money Deposit (EMD) & Performance Bank Guarantees (PBG) requirements
3. Payment schedules & milestones
4. Price variation clauses & taxation
5. Liquidated damages & financial penalties
*(This will be expanded into detailed prompts for all 9 dimensions).*

### 2. Mandatory Citations & Fact-Backing
Every single claim made by the LLM must be backed by facts and references.
* We will modify the **Context Assembly** in `retriever.py` to ensure every chunk passed to the LLM includes its `chunk_id` or `clause`.
* We will instruct the LLM to cite its sources using Markdown small font (e.g., `<sub>[Source: Clause 4.2]</sub>` or `<sub>[Source: Chunk 45]</sub>`).

### 3. Map-Reduce Pipeline (`src/agent/summarizer.py`)
1. **Retrieve (150 Chunks):** For a dimension (e.g., Financial), retrieve up to `150` chunks from the DB.
2. **Batch & Map:** Split the 150 chunks into 5 batches of 30 chunks. Ask the LLM to extract facts matching the 10-15 subtopics from each batch, *preserving all citations*.
3. **Reduce:** Send the 5 raw, cited fact sheets back to the LLM to write the final, comprehensive Markdown section structured perfectly by the subtopics.
4. **Output:** Return pure Markdown strings (no JSON schemas).

### 4. Remove Rigid Schemas (`src/agent/schemas.py`)
**[DELETE]** We will remove or bypass the rigid Pydantic schemas (e.g., `FinancialAnalysis`) so the LLM is free to write long-form essays instead of 5 bullet points.

### 5. `src/agent/compiler.py`
Update the compiler to stitch together the 9 raw Markdown outputs into the final `tender_analysis_report.md`.

## Verification Plan
- Run `python main.py c.pdf --summarize-only` using the new Enterprise Map-Reduce architecture.
- Verify that the output report covers the specific subtopics.
- Verify that claims contain small font citations (e.g., `<sub>[Source: ...]</sub>`).
