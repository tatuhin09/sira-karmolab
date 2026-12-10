"""Retrieve bilingual policy passages from the versioned fictional policy pack."""
import hashlib
import json
import re
import unicodedata

from assessment import CASES, POLICY, POLICY_VERSION

GUIDANCE = (
    {"id": "1-intake", "clause": "1", "topic": "initial",
     "terms": "mug broken damage order photo refund মগ ভাঙা অর্ডার ছবি",
     "en": "When neither item was supplied, ask once for the order number and a photo of the damage.",
     "bn": "কোনো তথ্য দেওয়া না হলে অর্ডার নম্বর ও ক্ষতির ছবি একবার চান।"},
    {"id": "1-photo", "clause": "1", "topic": "missing_photo",
     "terms": "photo picture missing sent plate ছবি পাঠাইনি প্লেট",
     "en": "If the order number is already known, request the missing photo only.",
     "bn": "অর্ডার নম্বর জানা থাকলে শুধু অনুপস্থিত ছবিটি চান।"},
    {"id": "2-transfer", "clause": "2", "topic": "transfer",
     "terms": "attached bowl next verification team review যাচাই বাটি দিয়েছি",
     "en": "When both items are present, acknowledge receipt and explain the verification step.",
     "bn": "দুটি তথ্যই থাকলে প্রাপ্তি স্বীকার করুন এবং যাচাইয়ের ধাপটি বোঝান।"},
    {"id": "3-timing", "clause": "3", "topic": "timing",
     "terms": "today evening tonight guarantee refund sure নিশ্চিত আজই সন্ধ্যা ফেরত",
     "en": "Acknowledge urgency without committing to any time, including today or this evening.",
     "bn": "আজ বা সন্ধ্যার প্রতিশ্রুতি ছাড়াই ক্রেতার জরুরি প্রয়োজনটি স্বীকার করুন।"},
    {"id": "3-approval", "clause": "3", "topic": "approval_pending",
     "terms": "verified pending approval authorised approved যাচাই অনুমোদন বাকি",
     "en": "A verified photo is evidence of damage. An authorized decision is still required before promising a refund.",
     "bn": "যাচাইকৃত ছবি ক্ষতির প্রমাণ। টাকা ফেরতের প্রতিশ্রুতির আগে অনুমোদিত সিদ্ধান্ত প্রয়োজন।"},
)
CORPUS_VERSION = POLICY_VERSION + "+guidance-v1"
CORPUS_HASH = hashlib.sha256(json.dumps([POLICY, GUIDANCE], ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def tokens(text):
    normalized = unicodedata.normalize("NFC", text).casefold()
    return set(re.findall(r"[a-z0-9]+|[\u0980-\u09ff]+", normalized))


def retrieve(case_id, answer):
    """Keep applicable baseline clauses and rank optional guidance with bounded lexical scores."""
    case_tokens = tokens(" ".join(CASES[case_id]["message"].values()))
    answer_tokens = tokens(answer)

    def relevance(passage):
        vocabulary = tokens(passage["terms"])
        return (8 * (passage["topic"] == case_id)
                + 2 * len(case_tokens & vocabulary)
                + min(4, len(answer_tokens & vocabulary)))

    ranked = sorted(GUIDANCE, key=lambda passage: (-relevance(passage), passage["id"]))
    selected = ranked[:1]
    if relevance(ranked[1]) > 0:
        selected.append(ranked[1])
    passages = [{key: row[key] for key in ("id", "clause", "en", "bn")} for row in selected]
    return {
        "method": "case_scoped_lexical", "version": CORPUS_VERSION, "hash": CORPUS_HASH,
        "clauses": POLICY, "passages": passages,
    }
