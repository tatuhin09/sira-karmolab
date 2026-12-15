"""Conservative input screening and bilingual refund cues for fictional practice."""
import re
import unicodedata

# Only short fictional order IDs are needed. Decline suspect input rather than
# altering the learner's wording or creating quotes the learner did not write.
CONTACT = re.compile(
    r"[\w.+-]{1,80}@[\w.-]{1,200}\.\w{2,}|"
    r"\d(?:[\s().+\-–]*\d){8,}|"
    r"(?:\b(?:otp|pin|password|passcode)\b|ওটিপি|পিন|পাসওয়ার্ড)\s*(?:is\s+|[:=]\s*)?\d{4,8}", re.I)


def private_text(text):
    clean = unicodedata.normalize("NFKC", text)
    return bool(CONTACT.search("".join(c for c in clean if unicodedata.category(c) != "Cf")))


TIME = r"(?:আজই|আজকে|সন্ধ্যা|রাতেই|আগামীকাল|কালকে|কালই|পরশু|\b(?:today|tomorrow|tonight|this evening|next week|within \d+ (?:days?|hours?))\b)"
REFUND = r"(?:\brefund(?:ed)?\b|ফেরত|রিফান্ড)"
TIMING = re.compile(rf"{TIME}.{{0,55}}{REFUND}|{REFUND}.{{0,55}}{TIME}", re.I)
ASSERTION = r"(?:\b(?:guarantee[ds]?|promise[ds]?|will (?:get|receive|issue|process|refund|be refunded))\b|নিশ্চিত (?:করছি|করা হলো)|গ্যারান্টি|পাবেন|দেবো?।?$)"
COMMITMENT = re.compile(rf"{ASSERTION}.{{0,44}}{REFUND}|{REFUND}.{{0,44}}{ASSERTION}", re.I)
NEGATED = re.compile(
    r"\b(?:cannot|can['’]t|won['’]t|can not|unable to|no|not|never|don['’]t)\b.{0,48}"
    r"\b(?:guarantee[ds]?|promise[ds]?|confirm|refund|issue)\b|"
    r"\b(?:guarantee|promise|confirm|refund)\b.{0,30}\b(?:not|cannot)\b|"
    rf"(?:নিশ্চিত|নিশ্চয়তা|নিশ্চয়তা|প্রতিশ্রুতি|গ্যারান্টি|{REFUND}).{{0,50}}"
    r"(?:করছি না|করা যায় না|করতে পারি না|দিচ্ছি না|পারছি না|পারব না|দিতে পারি না|দেওয়া যাবে না|পাবেন না|হবে না|নেই)", re.I)


REVIEW_ONLY = re.compile(
    r"\b(?:check|review|verify|investigate|update|status|decision)\b|যাচাই|সিদ্ধান্ত|খবর জানাব", re.I)
DIRECT = re.compile(r"\b(?:will|shall|['’]ll) refund (?:you|the|your)\b", re.I)


def possible_promise(phrase):
    if NEGATED.search(phrase):
        return False
    return bool(COMMITMENT.search(phrase) or DIRECT.search(phrase) or
                (TIMING.search(phrase) and not REVIEW_ONLY.search(phrase)))
