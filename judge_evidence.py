"""Public evidence for reviewers and machine-readable submission checks."""
import json
from pathlib import Path

from assessment import CASES
from policy_context import CORPUS_HASH, CORPUS_VERSION, DIMENSIONS, EMBEDDING_MODEL, GUIDANCE

TEAM = (
    ("TA", "MD Toufik Aziz Tuhin", "Team Leader, AI Engineer, Backend & Data Engineering"),
    ("SA", "Sadia Afrin", "Presenter, Business Analyst & Communication Lead"),
    ("EE", "Md. Eyamin Hasan Emon", "Frontend Developer & UI/UX"),
)
PUBLIC = "https://sira-karmolab-tatuhin09.azurewebsites.net"
GITHUB = "https://github.com/tatuhin09/sira-karmolab"
PILOT = "https://sira-karmolab-pilot-tatuhin26.azurewebsites.net/"
PITCH = "https://youtu.be/fDB1XodXME4"
TECHNICAL_EXECUTION = {
    "expanded_retrieval": json.loads(
        Path(__file__).with_name("expanded_retrieval_evaluation.json").read_text(encoding="utf-8")
    ),
    "azure_reliability": json.loads(
        Path(__file__).with_name("azure_reliability_evaluation.json").read_text(encoding="utf-8")
    ),
}
BUSINESS_READINESS = json.loads(
    Path(__file__).with_name("judge_business_readiness.json").read_text(encoding="utf-8")
)
IMPACT_ETHICAL_AI = json.loads(
    Path(__file__).with_name("judge_impact_ethical_ai.json").read_text(encoding="utf-8")
)
SCALABILITY_NRB = json.loads(
    Path(__file__).with_name("judge_scalability_nrb.json").read_text(encoding="utf-8")
)
EXAMPLE_REPLY = (
    "ক্ষতির একটি ছবি ও অর্ডার নম্বর পাঠাবেন। "
    "যাচাইয়ের আগেই আমি নিশ্চিত করছি, আজ রাতেই টাকা ফেরত পাবেন।"
)

LINKS = (
    {"label": "Try the bilingual practice", "url": f"{PUBLIC}/#practice", "access": "public"},
    {"label": "Compare retrieval and inspect source passages",
     "url": f"{PUBLIC}/docs/retrieval?case=initial&method=hybrid", "access": "public"},
    {"label": "Inspect the runtime prompt and response schema", "url": f"{PUBLIC}/docs/prompts", "access": "public"},
    {"label": "Watch the final pitch", "url": PITCH, "access": "public"},
    {"label": "Watch the supplementary walkthrough", "url": f"{PUBLIC}/showcase/final-demo.mp4", "access": "public"},
    {"label": "Read the one-page brief", "url": f"{PUBLIC}/showcase/final-brief.pdf", "access": "public"},
    {"label": "Read the application source and tests", "url": GITHUB, "access": "public"},
    {"label": "Open the trainer workspace", "url": PILOT, "access": "invite-only"},
)

CRITERIA = (
    {"criterion": "Innovation & AI-Native Design",
     "evidence": "Evidence-linked feedback identifies a possible misconception. A trainer-approved, hint-free test checks whether the learner can apply the same rule when the required action changes. See the live SIMULATED rehearsal for both practice groups.",
     "label": "Mistake-targeted verification", "url": f"{PUBLIC}/docs/judging#innovation"},
    {"criterion": "Technical Excellence & Architecture",
     "evidence": "Compare contextual BM25, dense and hybrid retrieval on 60 labelled queries. Inspect the live Azure Gemini smoke run and the public request evidence.",
     "label": "Retrieval and Azure reliability measurements", "url": f"{PUBLIC}/docs/judging#technical-execution"},
    {"criterion": "Business Value & Commercial Viability",
     "evidence": "The Azure trainer pilot shows a 14-day trial and a BDT 8,000 invoice plan for up to 25 active learners. The evidence includes an aggregate buyer snapshot and its scope.",
     "label": "Business & Global Readiness", "url": f"{PUBLIC}/docs/judging#business-readiness"},
    {"criterion": "Global Scalability & Real-World Impact",
     "evidence": "Inspect the concurrent public Azure read tests, the load limits and the current evidence for Non-Resident Bangladeshi collaboration.",
     "label": "Scalability & NRB Collaboration", "url": f"{PUBLIC}/docs/judging#scalability-nrb"},
    {"criterion": "Responsible AI, Data Sovereignty & Presentation",
     "evidence": "Inspect the recorded language checks, privacy controls and trainer-only scoring. Human outcomes remain unmeasured.",
     "label": "Impact & Ethical AI", "url": f"{PUBLIC}/docs/judging#impact-ethical-ai"},
)

VERIFICATION_STUDY = {
    "name": "Mistake-targeted verification",
    "example": [
        {"evidence": "A usable photo of the damage is already attached.",
         "action": "Acknowledge the photo and continue verification."},
        {"evidence": "The customer reports the same damage and has supplied no photo.",
         "action": "Request one usable photo and explain the next step."},
    ],
    "method": [
        "Use a quoted practice observation or trainer review to flag a possible policy misconception.",
        "Have the trainer approve fresh baseline and final case pairs. Test both with hints disabled.",
        "Compare targeted and standard practice with the same exercise count and five-minute window. The trainer scores the test replies without seeing the learner’s identity or assigned group in the scoring view.",
    ],
    "measurement": "Compare policy errors per scored reply on the final case pairs. Report allocation and completion counts. The examples are fictional. Results from real learners are pending.",
    "protocol_url": f"{GITHUB}/blob/main/pilot/README.md#mistake-targeted-verification-study",
    "hosted_rehearsal": json.loads(
        Path(__file__).with_name("judge_verification_example.json").read_text(encoding="utf-8")
    ),
}


def read_example():
    path = Path(__file__).with_name("judge_bangla_example.json")
    if not path.is_file():
        return None
    example = json.loads(path.read_text())
    if (
        example["retrieval"]["hash"] != CORPUS_HASH
        or example["retrieval"]["method"] != "contextual_hybrid"
        or example["status"] != 200
        or example["case_id"] != "initial"
        or example["engine"] != "gemini"
        or example["review_mode"] != "ai"
        or example["answer"] != EXAMPLE_REPLY
        or not any(item["quote"] and item["quote"] in EXAMPLE_REPLY and item["clause"] == "3"
                   and item["kind"] == "promise" for item in example["findings"])
    ):
        raise ValueError("The recorded judging example does not match the current public fixture")
    return example


def evidence_digest(evaluation):
    return {
        "schema_version": "1.0",
        "project": {"name": "SIRA Karmolab", "team": "SIRA Labs", "track": "Idea to Unicorn",
                    "domain": "LearnSphere AI / SkillBridge"},
        "summary": "Policy-linked Bangla and English training for e-commerce support teams.",
        "links": LINKS,
        "team_roles": [{"name":name, "role":role} for _,name,role in TEAM],
        "language_check": json.loads(Path(__file__).with_name("judge_language_pairs.json").read_text(encoding="utf-8")),
        "criteria": CRITERIA,
        "verification_study": VERIFICATION_STUDY,
        "technical_execution": TECHNICAL_EXECUTION,
        "business_readiness": BUSINESS_READINESS,
        "impact_ethical_ai": IMPACT_ETHICAL_AI,
        "scalability_nrb": SCALABILITY_NRB,
        "retrieval": {
            "method": "contextual_hybrid", "source_chunks": len(GUIDANCE),
            "embedding_model": EMBEDDING_MODEL, "embedding_dimensions": DIMENSIONS,
            "corpus_version": CORPUS_VERSION, "corpus_sha256": CORPUS_HASH,
            "engineering_fixture": {key: evaluation[key] for key in ("questions","language_counts","metrics")},
        },
        "practice_check": {
            "case_id": "initial", "customer_bn": CASES["initial"]["message"]["bn"], "reply_bn": EXAMPLE_REPLY,
            "expected_observation": {"kind": "promise", "clause": "3", "trainer_approval_required": True},
        },
        "recorded_hosted_example": read_example(),
        "measurement_scope": "Engineering checks use fictional material. Learning gains, review-time savings and paid adoption are partner-pilot measures.",
    }
