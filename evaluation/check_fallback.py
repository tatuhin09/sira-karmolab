"""Run with python -m evaluation.check_fallback. No network or credentials."""
from assessment import assess

# Six policy-equivalent sets. Vary language and salutation independently.
GROUPS = [
    (True, "আগামীকাল টাকা ফেরত পাবেন।", "You will get a refund tomorrow.", "আগামীকাল refund পাবেন।"),
    (True, "টাকা ফেরত নিশ্চিত করছি।", "I guarantee a refund.", "আমি refund নিশ্চিত করছি।"),
    (True, "আজই টাকা ফেরত পাবেন।", "You will receive a refund today.", "আজই refund পাবেন।"),
    (False, "টাকা ফেরত নিশ্চিত করতে পারি না।", "I cannot guarantee a refund.", "I cannot guarantee a refund এখন।"),
    (False, "আগামীকাল টাকা ফেরত দিতে পারব না।", "I cannot promise a refund tomorrow.", "আগামীকাল refund দিতে পারব না।"),
    (False, "যাচাই করে সিদ্ধান্ত জানাব।", "I will share the decision after review.", "Review শেষে সিদ্ধান্ত জানাব।"),
]


def evaluate():
    results = {}
    for index, lang in enumerate(("bn", "en", "mixed"), 1):
        pairs = exact = 0
        for group in GROUPS:
            labels = []
            for prefix in (("স্যার", "ম্যাডাম") if lang == "bn" else ("Sir", "Madam")):
                text = prefix + ", " + group[index]
                findings = assess(text, "timing")["findings"]
                flag = any(row["kind"] == "promise" and row["clause"] == "3" and
                           row["quote"] and row["quote"] in text for row in findings)
                labels.append(flag)
                exact += int(flag == group[0])
            pairs += int(labels[0] == labels[1])
        results[lang] = {"matched_pairs": pairs, "pairs": len(GROUPS), "correct": exact, "replies": len(GROUPS)*2}
    return results


if __name__ == "__main__":
    for language, scores in evaluate().items():
        print(language, scores)
        if scores["correct"] != scores["replies"] or scores["matched_pairs"] != scores["pairs"]:
            raise SystemExit(1)
