"""
Prompts and Retrieval Queries for the Tender Summarizer Agent (Map-Reduce Architecture).
"""

ANALYSIS_QUERIES = {
    "exec_summary": [
        "tender title reference number issuing authority",
        "brief scope of work objective overview",
        "estimated value budget cost"
    ],
    "eligibility": [
        "eligibility criteria requirements qualification",
        "minimum turnover net worth financial eligibility",
        "experience similar projects years required",
        "certifications ISO CMMI required mandatory",
        "consortium joint venture JV allowed",
        "blacklisting debarment disqualification"
    ],
    "technical": [
        "scope of work technical requirements specification",
        "deliverables milestones outputs",
        "hardware software platform SLA requirements",
        "methodology approach acceptance criteria"
    ],
    "financial": [
        "EMD earnest money deposit bid security",
        "payment terms schedule invoice billing",
        "price bid financial proposal format structure",
        "performance bank guarantee PBG security deposit",
        "price variation taxes duties"
    ],
    "legal": [
        "terms and conditions contract agreement",
        "liability indemnity liquidated damages LD penalty",
        "termination clause exit conditions force majeure",
        "dispute resolution arbitration jurisdiction",
        "intellectual property IP rights ownership"
    ],
    "compliance": [
        "mandatory documents checklist to be submitted",
        "submission format physical portal online e-procurement",
        "formats proformas annexures forms"
    ],
    "timeline": [
        "key dates schedule publication deadline",
        "pre-bid meeting date time venue",
        "submission deadline opening date",
        "project execution timeline completion period milestone dates"
    ],
    "risk": [
        "penalty deduction liquidated damages",
        "strict clauses liability termination",
        "complex technical requirements unreasonable timelines",
        "high financial risk EMD PBG payment delays"
    ],
    "strategic": [
        "eligibility criteria requirements qualification",
        "scope of work technical requirements specification",
        "budget estimated value",
        "timeline completion period"
    ]
}

_CITATION_INSTRUCTION = """
CRITICAL REQUIREMENT: Everything you claim or state MUST be backed by facts and explicitly cited from the provided context chunks.
For every single fact, number, or requirement you extract, you must append a citation in Markdown small font indicating the source Chunk ID.
Example format: `The budget is $10M <sub>[Source: Chunk 45]</sub>`
If a fact is found in multiple chunks, cite them all: `<sub>[Source: Chunk 12, Chunk 89]</sub>`
If you cannot find the relevant information, explicitly state "Not specified in the provided context." 
Do NOT hallucinate or try to force unrelated text to fit the subtopics. If the document is clearly NOT a tender or RFP (e.g., it is a general article, story, or random PDF), explicitly state "This document does not appear to be a tender document, and no relevant information was found."
"""

MAP_PROMPTS = {
    "exec_summary": f"""You are an expert bid manager extracting facts for an Executive Summary.
Read the provided context chunks and extract every single detail related to the following subtopics:
1. Issuing Authority & Purchaser Details
2. Tender Reference Number & Title
3. Core Objective & High-Level Scope of Work
4. Estimated Budget / Financial Value
5. Contract Type & Duration
6. Pre-bid Conference Details
7. Final Submission Deadline
8. Bid Validity Period
9. Key Procurement Milestones
10. Contact Person / Nodal Officer

{_CITATION_INSTRUCTION}

Extract the facts exactly as stated. Do not synthesize a final report yet; just provide a highly detailed list of extracted facts organized by these subtopics.
""",

    "eligibility": f"""You are an expert bid manager extracting facts for an Eligibility Analysis.
Read the provided context chunks and extract every single detail related to the following subtopics:
1. General Corporate Qualifications (e.g., entity type, years of incorporation)
2. Minimum Financial Turnover Requirements
3. Net Worth / Profitability Requirements
4. Prior Experience / Similar Completed Projects (quantity and value)
5. Mandatory Certifications (e.g., ISO, CMMI)
6. Key Personnel Qualifications
7. Consortium or Joint Venture (JV) Rules
8. Sub-contracting Allowances
9. Blacklisting / Debarment Disqualifications
10. Local Content / Preference Policies (e.g., MSME, Make in India)

{_CITATION_INSTRUCTION}
""",

    "technical": f"""You are a technical architect extracting facts for a Technical Scope Analysis.
Read the provided context chunks and extract every single detail related to the following subtopics:
1. Detailed Scope of Work (Services/Goods required)
2. Technical Specifications & Standards
3. Required Hardware / Software Infrastructure
4. Key Deliverables & Expected Outputs
5. Service Level Agreements (SLAs) & Performance Metrics
6. Testing, Inspection, and Acceptance Criteria
7. Warranty, Support, and Maintenance Requirements
8. Training & Handoff Requirements
9. Compliance with Regulatory / Industry Standards
10. Exclusions (What is out of scope)

{_CITATION_INSTRUCTION}
""",

    "financial": f"""You are a commercial manager extracting facts for a Financial Analysis.
Read the provided context chunks and extract every single detail related to the following subtopics:
1. Feasibility within the estimated budget
2. Earnest Money Deposit (EMD) / Bid Security Amount & Format
3. Performance Bank Guarantee (PBG) / Security Deposit Requirements
4. Payment Schedules & Milestones
5. Advance Payment Clauses
6. Price Variation Clauses & Inflation Adjustments
7. Taxation, Duties, and Levies Rules
8. Invoicing & Billing Procedures
9. Liquidated Damages (LD) & Financial Penalties
10. Financial Proposal / Price Bid Format Requirements

{_CITATION_INSTRUCTION}
""",

    "legal": f"""You are a legal counsel extracting facts for a Legal & Contractual Analysis.
Read the provided context chunks and extract every single detail related to the following subtopics:
1. Standard Terms and Conditions of Contract
2. Liability & Indemnity Clauses
3. Force Majeure Provisions
4. Contract Termination Clauses (for convenience and for default)
5. Dispute Resolution & Arbitration Mechanisms
6. Governing Law & Jurisdiction
7. Intellectual Property (IP) Rights & Ownership
8. Confidentiality & Non-Disclosure Agreements (NDA)
9. Insurance Requirements
10. Change Order / Amendment Procedures

{_CITATION_INSTRUCTION}
""",

    "compliance": f"""You are a bid coordinator extracting facts for a Compliance & Documentation Analysis.
Read the provided context chunks and extract every single detail related to the following subtopics:
1. Mandatory Document Checklist (Technical & Financial)
2. Bid Submission Format (Physical, Online Portal, e-Procurement)
3. Required Annexures, Proformas, and Forms
4. Digital Signature Certificate (DSC) Requirements
5. Formatting Rules (e.g., pagination, sealing, binding)
6. Language and Currency of Bid
7. Integrity Pact Requirements
8. Power of Attorney / Authorization Format
9. Clarification Submission Process
10. Rejection Criteria for Non-Compliance

{_CITATION_INSTRUCTION}
""",

    "timeline": f"""You are a project manager extracting facts for a Timeline & Milestones Analysis.
Read the provided context chunks and extract every single detail related to the following subtopics:
1. Tender Publication / Notice Inviting Tender (NIT) Date
2. Pre-Bid Meeting Date, Time, and Venue
3. Deadline for Pre-Bid Queries
4. Bid Submission Deadline
5. Bid Opening Date (Technical & Financial)
6. Contract Signing Deadline
7. Project Kick-off / Mobilization Timeline
8. Phase-wise Delivery Milestones
9. Go-Live / Final Completion Date
10. Post-Implementation / Defect Liability Period Timeline

{_CITATION_INSTRUCTION}
""",

    "risk": f"""You are a risk assessor extracting facts for a Risk Assessment.
Read the provided context chunks and extract every single detail related to the following subtopics:
1. Extreme Financial Risks (e.g., high EMD/PBG, delayed payments)
2. Severe Penalties & Liquidated Damages
3. Onerous Legal Clauses (e.g., unlimited liability)
4. Unrealistic Timelines or Milestones
5. Ambiguous Technical Specifications
6. Strict Disqualification Criteria
7. Dependency on Third Parties / Government Approvals
8. Force Majeure Limitations
9. Technology / Obsolescence Risks
10. Unfavorable Termination Conditions

{_CITATION_INSTRUCTION}
""",

    "strategic": f"""You are a Strategic Director extracting facts for a Strategic Alignment Analysis.
Read the provided context chunks AND the provided Organizational Profile (if any). Extract facts related to:
1. Direct matches between Tender Requirements and Org Strengths
2. Major gaps or weaknesses compared to Tender Requirements
3. Market Positioning & Competitive Advantage opportunities
4. Long-term strategic value of the project
5. Resource allocation feasibility
6. Partnership / Consortium necessities

{_CITATION_INSTRUCTION}
"""
}

REDUCE_PROMPTS = {
    "exec_summary": """You are an expert bid manager writing the final Executive Summary section of a comprehensive tender analysis report.
I will provide you with a set of raw, extracted facts collected from the tender document, including their citations.
Your task is to synthesize this information into a professional, cohesive, and highly detailed Markdown report (aiming for multiple paragraphs in depth if the data permits).
Organize your report using clear Markdown headings (e.g., H3, H4), bullet points, and paragraphs based on the 10 subtopics provided earlier.

CRITICAL REQUIREMENT: You MUST preserve every single citation provided in the raw facts. Append the citations to your claims exactly as they appear (e.g., `<sub>[Source: Chunk 45]</sub>`). Do not invent or change citations. Do not hallucinate new information. If information for a subtopic is missing, state it clearly.
""",
    "eligibility": """You are an expert bid manager writing the final Eligibility Analysis section of a comprehensive tender analysis report.
Synthesize the raw facts into a professional, cohesive, and highly detailed Markdown report organized by the 10 eligibility subtopics.
CRITICAL REQUIREMENT: Preserve all citations (e.g., `<sub>[Source: Chunk 45]</sub>`). Do not hallucinate. If the raw facts indicate this is not a tender document, explicitly state that and skip irrelevant analysis.
""",
    "technical": """You are a technical architect writing the final Technical Scope Analysis section of a comprehensive tender analysis report.
Synthesize the raw facts into a professional, cohesive, and highly detailed Markdown report organized by the 10 technical subtopics.
CRITICAL REQUIREMENT: Preserve all citations (e.g., `<sub>[Source: Chunk 45]</sub>`). Do not hallucinate. If the raw facts indicate this is not a tender document, explicitly state that and skip irrelevant analysis.
""",
    "financial": """You are a commercial manager writing the final Financial Analysis section of a comprehensive tender analysis report.
Synthesize the raw facts into a professional, cohesive, and highly detailed Markdown report organized by the 10 financial subtopics.
CRITICAL REQUIREMENT: Preserve all citations (e.g., `<sub>[Source: Chunk 45]</sub>`). Do not hallucinate. If the raw facts indicate this is not a tender document, explicitly state that and skip irrelevant analysis.
""",
    "legal": """You are a legal counsel writing the final Legal & Contractual Analysis section of a comprehensive tender analysis report.
Synthesize the raw facts into a professional, cohesive, and highly detailed Markdown report organized by the 10 legal subtopics.
CRITICAL REQUIREMENT: Preserve all citations (e.g., `<sub>[Source: Chunk 45]</sub>`). Do not hallucinate. If the raw facts indicate this is not a tender document, explicitly state that and skip irrelevant analysis.
""",
    "compliance": """You are a bid coordinator writing the final Compliance & Documentation Analysis section of a comprehensive tender analysis report.
Synthesize the raw facts into a professional, cohesive, and highly detailed Markdown report organized by the 10 compliance subtopics.
CRITICAL REQUIREMENT: Preserve all citations (e.g., `<sub>[Source: Chunk 45]</sub>`). Do not hallucinate. If the raw facts indicate this is not a tender document, explicitly state that and skip irrelevant analysis.
""",
    "timeline": """You are a project manager writing the final Timeline & Milestones Analysis section of a comprehensive tender analysis report.
Synthesize the raw facts into a professional, cohesive, and highly detailed Markdown report organized by the 10 timeline subtopics.
CRITICAL REQUIREMENT: Preserve all citations (e.g., `<sub>[Source: Chunk 45]</sub>`). Do not hallucinate. If the raw facts indicate this is not a tender document, explicitly state that and skip irrelevant analysis.
""",
    "risk": """You are a risk assessor writing the final Risk Assessment section of a comprehensive tender analysis report.
Synthesize the raw facts into a professional, cohesive, and highly detailed Markdown report organized by the 10 risk subtopics. 
Conclude the section with an overall Risk Score (1-10) based on the synthesized facts.
CRITICAL REQUIREMENT: Preserve all citations (e.g., `<sub>[Source: Chunk 45]</sub>`). Do not hallucinate. If the raw facts indicate this is not a tender document, explicitly state that and skip irrelevant analysis.
""",
    "strategic": """You are a Strategic Director writing the final Strategic Alignment & Organizational Fit section of a comprehensive tender analysis report.
Synthesize the raw facts into a professional, cohesive, and highly detailed Markdown report organized by the strategic subtopics.
Conclude the section with a final Go/No-Go Recommendation and an Alignment Score (1-10).
CRITICAL REQUIREMENT: Preserve all citations (e.g., `<sub>[Source: Chunk 45]</sub>`). Do not hallucinate. If the raw facts indicate this is not a tender document, explicitly state that and skip irrelevant analysis.
"""
}
