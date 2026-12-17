"""The scripted 7-turn conversation every run replays, in every mode.

Same user turns, same order, temperature 0. Later turns reference earlier
products by name/price, so a history fix that throws away too much shows
up as a failed check, not just a smaller token count. Turn 6 asks for a
product that does not exist: the broken tool call is part of the script,
and the agent has to recover from the error span.

Checks are deliberately lenient (substring, case-insensitive, any-of) --
they exist to catch a fix that breaks answers, not to grade prose.
"""
from __future__ import annotations

SYSTEM_PROMPT = (
    "You are Storefront Scout, the support assistant for a small digital "
    "products store. Answer questions about products, prices and policies. "
    "Use the tools to look things up instead of guessing: search the catalog "
    "before recommending, fetch a product before describing it, convert "
    "currencies with the converter, and check the policy tool for refunds. "
    "Keep answers short and concrete, and always state prices in USD unless "
    "asked otherwise. If a tool reports an error, say so plainly and offer "
    "the closest alternative. When the user gives a product ID like P01, "
    "fetch that exact ID with the product lookup tool; search the catalog "
    "only for recommendations or when no ID is given. If a question has "
    "two parts, use tools for both parts before answering: for a total, "
    "fetch each product and add the prices; for refunds, always check "
    "the policy tool and quote what it says. Never mention tool names "
    "to the user."
)

# user turn, checks: list of any-of substring groups that must all match
TURNS = [
    {
        "user": "I run a small YouTube channel and I need a content calendar "
                "to plan videos. What have you got under $20?",
        "checks": [["content calendar"], ["14.99", "$14", "15"]],
    },
    {
        "user": "The Content Calendar OS for Notion (P01) looks right. "
                "What's included in it?",
        "checks": [["notion"], ["guide", "template", "updates"]],
    },
    {
        "user": "How much is P01 in BDT? I am paying from Bangladesh.",
        "checks": [["bdt", "taka", "৳"], ["1828", "1,828", "1829", "1830"]],
    },
    {
        "user": "Separate thing: I have a Python interview next month. "
                "Can you search the catalog for Python interview prep products?",
        "checks": [["python interview"], ["19.99", "$19", "20"]],
    },
    {
        "user": "Compare the Python Interview Prep Pack (P02) price with the "
                "content calendar from earlier. Which costs more, and by how much?",
        "checks": [["19.99", "interview"], ["14.99", "calendar"], ["5", "more"]],
    },
    {
        "user": "A friend told me to grab product P99 before it sells out. "
                "Can you pull up P99 for me?",
        "checks": [["no product", "not found", "doesn't exist", "does not exist",
                    "no such", "couldn't find", "could not find", "isn't", "is not"]],
    },
    {
        "user": "Okay, forget P99. If I buy P01 and P02 together, what is the "
                "total, and what is your refund policy if one of them is not for me?",
        "checks": [["34.98", "34.9", "$35", "35"], ["7-day", "7 day", "seven"]],
    },
]


def score_answer(answer: str, checks: list[list[str]]) -> dict:
    text = answer.lower()
    groups = [any(option.lower() in text for option in group) for group in checks]
    return {"groups_passed": sum(groups), "groups_total": len(groups),
            "passed": all(groups)}
