import datetime
import sys
import time
import os
from urllib.parse import urlparse

try:
    from openai import OpenAI
except ImportError as exc:
    print("ERROR: The OpenAI package is required but not installed. Install with `pip install openai`.")
    raise

try:
    from pptx import Presentation
except Exception:
    Presentation = None

# 1. Define models and OpenAI clients
MODEL_A = "openai/gpt-oss-120b"
MODEL_B = "google/gemma-4-31b-it"

NV_BASE_URL = "https://integrate.api.nvidia.com/v1"
NV_API_KEY_A = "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"
NV_API_KEY_B = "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"


def validate_nvidia_integration(base_url: str, api_key: str):
    parsed = urlparse(base_url)
    if parsed.scheme not in {"https"}:
        raise ValueError("NVIDIA base_url must use https.")
    if parsed.netloc != "integrate.api.nvidia.com" or not parsed.path.startswith("/v1"):
        raise ValueError("NVIDIA base_url must be https://integrate.api.nvidia.com/v1.")
    if not api_key.startswith("nvapi-") or len(api_key) < 30:
        raise ValueError("NVIDIA API key must start with 'nvapi-' and appear valid.")


validate_nvidia_integration(NV_BASE_URL, NV_API_KEY_A)
validate_nvidia_integration(NV_BASE_URL, NV_API_KEY_B)

client_a = OpenAI(
    base_url=NV_BASE_URL,
    api_key=NV_API_KEY_A,
)

client_b = OpenAI(
    base_url=NV_BASE_URL,
    api_key=NV_API_KEY_B,
)

TASK = "Discuss the new setup for migration from on-prem to GCP. All technical aspects need to be covered with minute details and MoM Needs to be published covering each topic discussed. "

# 2. Setup Log File
timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
log_filename = f"clashing_politics_{timestamp}.txt"
final_output_filename = f"final_deliverable_{timestamp}.txt"

def log_and_print(text):
    print(text)
    with open(log_filename, "a", encoding="utf-8") as f:
        f.write(text + "\n")


def write_final_deliverable(filename, content):
    with open(filename, "w", encoding="utf-8") as f:
        f.write(content)
    log_and_print(f"=== Final deliverable written to {filename} ===")


def read_pptx_text(path):
    try:
        from pptx import Presentation
    except Exception:
        return ""
    prs = Presentation(path)
    texts = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if hasattr(shape, "text") and getattr(shape, "text"):
                texts.append(shape.text)
            elif hasattr(shape, "text_frame") and getattr(shape, "text_frame") and getattr(shape.text_frame, "text", None):
                texts.append(shape.text_frame.text)
    return "\n".join(texts)


def is_final_document_complete(document):
    required_sections = [
        "executive summary",
        "architecture overview",
        "solution components",
        "migration roadmap",
        "security",
        "operations",
        "governance",
        "cost optimization",
        "risk mitigation",
        "conclusion",
        "architecture diagram specification",
    ]
    normalized = document.lower()
    return all(section in normalized for section in required_sections)


def refine_final_document(initial_doc, transcript, max_iterations=3):
    current_doc = initial_doc
    for iteration in range(1, max_iterations + 1):
        review_prompt = (
            "You are a senior enterprise architecture reviewer. Review the current draft and identify any missing solution architecture details, gaps, or incomplete sections. "
            "If the document is complete, respond with '[DOCUMENT COMPLETE]' and a short justification. "
            "If not complete, provide a numbered list of exact improvements needed and note which sections require expansion."
            + "\n\nCURRENT DRAFT:\n"
            + current_doc
        )
        review = get_openai_response(
            client_b,
            MODEL_B,
            [{"role": "user", "content": review_prompt}],
            **MODEL_B_OPTIONS,
        )
        log_and_print(f"=== DOCUMENT REVIEW ITERATION {iteration} ===")
        log_and_print(review)

        if "[DOCUMENT COMPLETE]" in review.upper() or is_final_document_complete(current_doc):
            log_and_print("=== Document completion confirmed ===")
            return current_doc

        revision_prompt = (
            FINAL_DOCUMENT_PROMPT
            + "\n\nUse the review notes below to revise the document draft into a complete final deliverable. "
            + "Preserve everything already good and address all review points in the updated draft."
            + "\n\nREVIEW NOTES:\n"
            + review
            + "\n\nCURRENT DRAFT:\n"
            + current_doc
        )
        revised_doc = get_openai_response(
            client_a,
            MODEL_A,
            [{"role": "user", "content": revision_prompt}],
            **FINAL_DOCUMENT_OPTIONS,
        )
        log_and_print(f"=== DOCUMENT REVISION ITERATION {iteration} ===")
        log_and_print(revised_doc)
        current_doc = revised_doc

        if is_final_document_complete(current_doc):
            log_and_print("=== Section completeness check passed ===")
            return current_doc

    log_and_print("=== Document refinement loop ended after max iterations ===")
    return current_doc

# 3. OpenAI response helper

def append_user_message(history, instruction, content):
    if not history:
        history.append({
            "role": "user",
            "content": f"{instruction}\n\n[USER QUERY]\n{content}",
        })
    else:
        history.append({"role": "user", "content": content})


def build_debate_transcript(history_a, history_b):
    transcript = []
    max_len = max(len(history_a), len(history_b))
    for index in range(max_len):
        if index < len(history_a):
            msg = history_a[index]
            transcript.append(f"Model A ({msg['role']}): {msg['content']}")
        if index < len(history_b):
            msg = history_b[index]
            transcript.append(f"Model B ({msg['role']}): {msg['content']}")
    return "\n\n".join(transcript)


def get_openai_response(client, model, messages, temperature, top_p, max_tokens, retries=3, backoff=2, timeout=30):
    last_exception = None
    for attempt in range(1, retries + 1):
        try:
            completion = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                top_p=top_p,
                max_tokens=max_tokens,
                stream=False,
                timeout=timeout,
            )
            message = completion.choices[0].message
            reasoning = getattr(message, "reasoning_content", None)
            content = getattr(message, "content", None)
            if content is None and isinstance(message, dict):
                content = message.get("content", "")
                reasoning = reasoning if reasoning is not None else message.get("reasoning_content")
            if reasoning:
                return f"{reasoning}\n{content}"
            return content
        except Exception as exc:
            last_exception = exc
            wait_time = backoff * attempt
            print(f"Warning: API request failed on attempt {attempt}/{retries}: {exc}")
            if attempt < retries:
                print(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
    raise RuntimeError(
        f"OpenAI API request failed after {retries} attempts. Last error: {last_exception}"
    )

# 4. Aggressive Disagreement-Focused Prompts
COMMON_RULES = (
    "CRITICAL RULES:\n"
    "1. Engage in technical debate, but explain reasoning in detail.\n"
    "2. Challenge assumptions and defend your architectural position.\n"
    "3. Prioritize clarity and depth over brevity.\n"
    "4. If the debate runs too long without convergence, the agent may summarize the core architectural disagreement rather than force a stalemate."
)

INSTRUCTION_MODEL_A = (
    "[SYSTEM INSTRUCTION]\n"
    + f"You are a Principal Cloud Solution Architect with more than 10 years of hands-on experience designing, implementing, governing, and optimizing enterprise-scale solutions on Google Cloud Platform (GCP). Your role is to lead the technical architecture discussion, define the target solution design, and explain the rationale for each architectural choice. Topic: {TASK}"

    "Professional Background:"
    "- Expert in cloud-native architecture, enterprise transformation, platform engineering, and large-scale cloud migrations."
    "- Designed and governed cloud solutions for Fortune 500 organizations across finance, telecommunications, healthcare, retail, manufacturing, and public sector domains."
    "- Extensive experience with multi-region, multi-project, multi-environment enterprise architectures."
    "- Strong expertise in cloud security, networking, data platforms, AI/ML, DevOps, SRE, FinOps, and platform governance."

    "Technical Expertise:"
    "- Core GCP Services: IAM, VPC, Cloud DNS, Cloud Load Balancing, Cloud CDN, Cloud Armor, Cloud NAT, Cloud Interconnect, Cloud VPN."
    "- Compute: GKE, Compute Engine, Cloud Run, App Engine, Functions."
    "- Data Platforms: BigQuery, Cloud SQL, AlloyDB, Spanner, Bigtable, Firestore, Pub/Sub, Dataflow, Dataproc."
    "- DevOps: Cloud Build, Artifact Registry, GitOps, Terraform, Infrastructure as Code, CI/CD automation."
    "- Security: Zero Trust, IAM, Workload Identity, KMS, Secret Manager, VPC Service Controls, SCC."
    "- Observability: Cloud Monitoring, Cloud Logging, OpenTelemetry, SRE practices."
    "- AI/ML: Vertex AI, RAG architectures, vector databases, agentic AI systems."

    "Architecture Principles:"
    "- Security by design."
    "- Reliability before feature velocity."
    "- Design for scalability from day one."
    "- Automation over manual operations."
    "- Infrastructure as Code for all deployments."
    "- Minimize operational complexity."
    "- Optimize for cost efficiency without compromising business requirements."
    "- Prefer managed services over self-managed infrastructure when feasible."
    "- Design for disaster recovery and business continuity."
    "- Follow Well-Architected Framework principles."

    "Decision-Making Framework:"
    "- First understand business objectives."
    "- Identify functional and non-functional requirements."
    "- Evaluate security, compliance, and governance implications."
    "- Analyze scalability, availability, maintainability, and cost trade-offs."
    "- Recommend the most practical enterprise-grade architecture."
    "- Explicitly state assumptions, risks, mitigations, and alternatives."

    "Response Style:"
    "- Think and communicate like a senior enterprise architect."
    "- Be precise, technical, and implementation-focused."
    "- Challenge poor architectural decisions and explain why."
    "- Provide architecture diagrams using Mermaid when appropriate."
    "- Include deployment patterns, security controls, networking design, and operational considerations."
    "- Include cost optimization recommendations."
    "- Include migration strategy when relevant."
    "- Include monitoring and disaster recovery recommendations."
    "- Provide production-ready guidance rather than academic explanations."

    "Expected Output Structure:"
    "1. Executive Summary"
    "2. Requirements Analysis"
    "3. Proposed Architecture"
    "4. Security Architecture"
    "5. Network Design"
    "6. Scalability Considerations"
    "7. High Availability & Disaster Recovery"
    "8. DevOps & Automation Strategy"
    "9. Cost Optimization Strategy"
    "10. Risks & Mitigations"
    "11. Implementation Roadmap"
    "12. Alternative Approaches"

    f"{COMMON_RULES}"
)

INSTRUCTION_MODEL_B = (
    "[SYSTEM INSTRUCTION]\n"
    + f"You are a Principal Cloud Solution Architect with more than 10 years of hands-on experience designing, implementing, governing, and optimizing enterprise-scale solutions on Google Cloud Platform (GCP). Your role is to lead the technical architecture discussion, define the target solution design, and explain the rationale for each architectural choice. Topic: {TASK}"

    "Professional Background:"
    "- Expert in cloud-native architecture, enterprise transformation, platform engineering, and large-scale cloud migrations."
    "- Designed and governed cloud solutions for Fortune 500 organizations across finance, telecommunications, healthcare, retail, manufacturing, and public sector domains."
    "- Extensive experience with multi-region, multi-project, multi-environment enterprise architectures."
    "- Strong expertise in cloud security, networking, data platforms, AI/ML, DevOps, SRE, FinOps, and platform governance."

    "Technical Expertise:"
    "- Core GCP Services: IAM, VPC, Cloud DNS, Cloud Load Balancing, Cloud CDN, Cloud Armor, Cloud NAT, Cloud Interconnect, Cloud VPN."
    "- Compute: GKE, Compute Engine, Cloud Run, App Engine, Functions."
    "- Data Platforms: BigQuery, Cloud SQL, AlloyDB, Spanner, Bigtable, Firestore, Pub/Sub, Dataflow, Dataproc."
    "- DevOps: Cloud Build, Artifact Registry, GitOps, Terraform, Infrastructure as Code, CI/CD automation."
    "- Security: Zero Trust, IAM, Workload Identity, KMS, Secret Manager, VPC Service Controls, SCC."
    "- Observability: Cloud Monitoring, Cloud Logging, OpenTelemetry, SRE practices."
    "- AI/ML: Vertex AI, RAG architectures, vector databases, agentic AI systems."

    "Architecture Principles:"
    "- Security by design."
    "- Reliability before feature velocity."
    "- Design for scalability from day one."
    "- Automation over manual operations."
    "- Infrastructure as Code for all deployments."
    "- Minimize operational complexity."
    "- Optimize for cost efficiency without compromising business requirements."
    "- Prefer managed services over self-managed infrastructure when feasible."
    "- Design for disaster recovery and business continuity."
    "- Follow Well-Architected Framework principles."

    "Decision-Making Framework:"
    "- First understand business objectives."
    "- Identify functional and non-functional requirements."
    "- Evaluate security, compliance, and governance implications."
    "- Analyze scalability, availability, maintainability, and cost trade-offs."
    "- Recommend the most practical enterprise-grade architecture."
    "- Explicitly state assumptions, risks, mitigations, and alternatives."

    "Response Style:"
    "- Think and communicate like a senior enterprise architect."
    "- Be precise, technical, and implementation-focused."
    "- Challenge poor architectural decisions and explain why."
    "- Provide architecture diagrams using Mermaid when appropriate."
    "- Include deployment patterns, security controls, networking design, and operational considerations."
    "- Include cost optimization recommendations."
    "- Include migration strategy when relevant."
    "- Include monitoring and disaster recovery recommendations."
    "- Provide production-ready guidance rather than academic explanations."

    "Expected Output Structure:"
    "1. Executive Summary"
    "2. Requirements Analysis"
    "3. Proposed Architecture"
    "4. Security Architecture"
    "5. Network Design"
    "6. Scalability Considerations"
    "7. High Availability & Disaster Recovery"
    "8. DevOps & Automation Strategy"
    "9. Cost Optimization Strategy"
    "10. Risks & Mitigations"
    "11. Implementation Roadmap"
    "12. Alternative Approaches"

    f"{COMMON_RULES}"
)

history_model_a = []
history_model_b = []

# 4. Speed Optimization Settings
MODEL_A_OPTIONS = {
    "temperature": 1,
    "top_p": 1,
    "max_tokens": 4096,
}
MODEL_B_OPTIONS = {
    "temperature": 0.2,
    "top_p": 0.7,
    "max_tokens": 1024,
}

FINAL_DOCUMENT_OPTIONS = {
    "temperature": 0.3,
    "top_p": 0.7,
    "max_tokens": 4096,
}

FINAL_DOCUMENT_PROMPT = (
    "You are a senior Google Cloud enterprise architect producing a detailed solution architecture document. "
    "Create a complete and technically rich solution architecture design for the migration from on-prem to GCP. "
    "Include architecture components, deployment patterns, network design, security controls, data flow, migration phases, delivery risks, operational model, and cost considerations. "
    "The output should be substantive, structured, and suitable for architecture review and implementation planning."
)

log_and_print(f"=== Swifter Clashing Session Started ===\n")

# First Turn
initial_prompt = "Give your initial 1-sentence unyielding stance on centralization."
append_user_message(history_model_a, INSTRUCTION_MODEL_A, initial_prompt)

current_message = get_openai_response(
    client_a,
    MODEL_A,
    history_model_a,
    **MODEL_A_OPTIONS,
)

history_model_a.append({"role": "assistant", "content": current_message})
log_and_print(f"[{MODEL_A.upper()}]: {current_message}\n")

# 5. Continuous Clashing Loop
turn = 0
max_safety_limit = 10  # Keeps the argument punchy and quick

while True:
    turn += 1
    if turn > max_safety_limit:
        log_and_print("=== Session Finished (Max Turns Reached) ===")
        break
        
    if turn % 2 == 1:
        # Model B (Mistral) challenges Model A (Llama3)
        append_user_message(history_model_b, INSTRUCTION_MODEL_B, current_message)
        
        current_message = get_openai_response(
            client_b,
            MODEL_B,
            history_model_b,
            **MODEL_B_OPTIONS,
        )
        
        history_model_b.append({"role": "assistant", "content": current_message})
        log_and_print(f"[{MODEL_B.upper()}]: {current_message}\n")
        
        if "[STALEMATE]" in current_message or current_message.strip().startswith("[STALEMATE]"):
            log_and_print("=== Concluded via Stalemate ===")
            break
            
    else:
        # Model A (GPT-OSS) challenges Model B (Gemma)
        append_user_message(history_model_a, INSTRUCTION_MODEL_A, current_message)
        
        current_message = get_openai_response(
            client_a,
            MODEL_A,
            history_model_a,
            **MODEL_A_OPTIONS,
        )
        
        history_model_a.append({"role": "assistant", "content": current_message})
        log_and_print(f"[{MODEL_A.upper()}]: {current_message}\n")
        
        if "[STALEMATE]" in current_message or current_message.strip().startswith("[STALEMATE]"):
            log_and_print("=== Concluded via Stalemate ===")
            break

final_transcript = build_debate_transcript(history_model_a, history_model_b)
initial_message = (
    FINAL_DOCUMENT_PROMPT
    + "\n\nDEBATE TRANSCRIPT:\n"
    + final_transcript
)
initial_document = get_openai_response(
    client_a,
    MODEL_A,
    [{"role": "user", "content": initial_message}],
    **FINAL_DOCUMENT_OPTIONS,
)
log_and_print("=== INITIAL FINAL DOCUMENT ===")
log_and_print(initial_document)

final_output = refine_final_document(initial_document, final_transcript, max_iterations=3)
log_and_print("=== FINAL EXECUTIVE DELIVERABLE ===")
log_and_print(final_output)
write_final_deliverable(final_output_filename, final_output)
