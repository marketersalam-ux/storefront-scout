"""Demo catalog for the store-support agent.

36 digital products. The two "hero" products (P01, P02) are hand-written;
the rest are assembled from sentence banks with a fixed seed so the file is
stable across runs. Records deliberately look like what a real store API
returns: description, feature list, changelog, FAQ, compatibility notes.
That verbosity is the point of the experiment -- it is what ends up in the
model's context when a tool result is kept in conversation history.
"""
from __future__ import annotations

import json
import random
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

HEROES = [
    {
        "id": "P01",
        "name": "Content Calendar OS for Notion",
        "category": "content planning",
        "price_usd": 14.99,
        "rating": 4.8,
        "sales": 1240,
        "format": "Notion template",
        "description": (
            "A Notion workspace for planning a month of content in one sitting. "
            "Ideas land in a capture inbox, get scored on effort and expected reach, "
            "and move onto a calendar that shows filming days, editing days and "
            "publish days in different colours. Each post carries its hook, script "
            "outline, thumbnail notes and a checklist that runs from recording to "
            "the pinned comment. A small dashboard counts how many posts are stuck "
            "in each stage, so a bottleneck is visible before the week runs out. "
            "Works for a solo creator or a two-person team sharing one workspace."
        ),
        "features": [
            "Idea inbox with effort/reach scoring",
            "Drag-and-drop monthly calendar with stage colours",
            "Per-post checklist: hook, script, film, edit, publish, pin",
            "Thumbnail and title swipe file linked to each post",
            "Stuck-stage dashboard (counts per pipeline stage)",
            "Sponsor slot tracker with rates and deliverables",
        ],
        "includes": [
            "Notion template (duplicate link)",
            "12-page setup guide (PDF)",
            "Sample month filled in for a tech channel",
            "Free updates for 12 months",
        ],
        "compatibility": "Notion free plan or above; desktop and mobile",
        "updated": "2026-11-18",
        "changelog": [
            "v2.3 (2026-11-18): sponsor tracker, stuck-stage dashboard",
            "v2.2 (2026-09-02): thumbnail swipe file",
            "v2.1 (2026-06-14): mobile quick-capture view",
        ],
        "faq": [
            {"q": "Does it work on the Notion free plan?",
             "a": "Yes. Every database stays inside free-plan limits."},
            {"q": "Can I use it for a team?",
             "a": "Yes, invite teammates to the duplicated workspace."},
        ],
    },
    {
        "id": "P02",
        "name": "Python Interview Prep Pack",
        "category": "programming",
        "price_usd": 19.99,
        "rating": 4.7,
        "sales": 860,
        "format": "PDF + code files",
        "description": (
            "A focused prep pack for Python interviews: 120 questions with worked "
            "answers, ordered from warm-up syntax checks to the design questions "
            "that usually end a loop. Every answer explains the trade-off the "
            "interviewer is listening for, not just the code. Includes timed "
            "mock sets, a one-page cheat sheet per topic, and runnable .py files "
            "for every coding answer so you can break them and fix them yourself."
        ),
        "features": [
            "120 questions with worked, explained answers",
            "Topics: data structures, OOP, decorators, generators, async, testing",
            "6 timed mock-interview sets with scoring rubrics",
            "One-page cheat sheet per topic",
            "Runnable .py file for every coding answer",
            "Common trap answers called out explicitly",
        ],
        "includes": [
            "Main guide (PDF, 214 pages)",
            "Code bundle (.zip of .py files)",
            "Cheat sheets (PDF)",
            "Free updates for 12 months",
        ],
        "compatibility": "Python 3.10+ for the code files; any PDF reader",
        "updated": "2026-10-30",
        "changelog": [
            "v3.0 (2026-10-30): async chapter rewritten, 20 new questions",
            "v2.4 (2026-07-11): scoring rubrics for mock sets",
        ],
        "faq": [
            {"q": "Is it for beginners?",
             "a": "You should be comfortable writing basic Python first."},
            {"q": "Do the answers run?",
             "a": "Yes, every coding answer ships as a runnable file."},
        ],
    },
]

# name, category, price, format
_REST = [
    ("Freelance Invoice & Tax Tracker", "freelancing", 9.99, "Spreadsheet"),
    ("Notion Second Brain Starter", "productivity", 12.99, "Notion template"),
    ("YouTube Hook Swipe File: 300 Openers", "content planning", 7.99, "PDF"),
    ("SQL for Analysts: Query Workbook", "programming", 16.99, "PDF + code files"),
    ("Resume Builder Kit for Developers", "career", 11.99, "Templates"),
    ("Habit Tracker with Streak Analytics", "productivity", 6.99, "Spreadsheet"),
    ("Etsy Seller Listing Optimizer", "ecommerce", 13.99, "Spreadsheet"),
    ("Django SaaS Boilerplate Notes", "programming", 24.99, "PDF + code files"),
    ("Instagram Carousel Template Pack", "content planning", 8.99, "Canva templates"),
    ("Personal Finance Dashboard", "finance", 10.99, "Spreadsheet"),
    ("Git & GitHub Field Guide", "programming", 9.49, "PDF"),
    ("Client Onboarding Email Scripts", "freelancing", 5.99, "PDF"),
    ("Study Planner for Exam Season", "productivity", 6.49, "Notion template"),
    ("Docker Cheatsheet Bundle", "programming", 7.49, "PDF"),
    ("Podcast Production Checklist", "content planning", 8.49, "Notion template"),
    ("Cold Email Teardown Library", "marketing", 14.49, "PDF"),
    ("Figma UI Kit: Dashboard Edition", "design", 21.99, "Figma file"),
    ("Time Blocking Planner (Printable)", "productivity", 4.99, "Printable PDF"),
    ("React Hooks Deep-Dive Notes", "programming", 15.99, "PDF + code files"),
    ("Gumroad Launch Playbook", "ecommerce", 17.99, "PDF"),
    ("Meeting Notes OS for Notion", "productivity", 9.99, "Notion template"),
    ("Excel Formulas Crash Course", "finance", 12.49, "Video + spreadsheet"),
    ("Portfolio Site Template (Astro)", "design", 18.99, "Code files"),
    ("Newsletter Growth Tracker", "marketing", 8.99, "Spreadsheet"),
    ("Linux Command Line Companion", "programming", 10.49, "PDF"),
    ("Brand Identity Worksheet", "design", 11.49, "PDF"),
    ("Job Application CRM", "career", 7.99, "Notion template"),
    ("Shorts & Reels Script Templates", "content planning", 9.99, "PDF"),
    ("API Design Review Checklist", "programming", 13.49, "PDF"),
    ("Small Business Bookkeeping Kit", "finance", 15.49, "Spreadsheet"),
    ("Thumbnail Design Swipe File", "content planning", 6.99, "PDF"),
    ("Prompt Library for Marketers", "marketing", 12.99, "PDF"),
    ("Weekly Review Journal", "productivity", 5.49, "Printable PDF"),
    ("Postgres Performance Notes", "programming", 19.49, "PDF"),
]

_OPENERS = [
    "Built for people who kept rebuilding the same system from scratch.",
    "A small, opinionated toolkit that does one job properly.",
    "Everything is organised so the first useful result takes minutes, not an evening.",
    "Designed from real weekly use, then cleaned up for other people.",
]
_MIDDLES = [
    "The main workflow is laid out step by step, with the reasoning behind each step kept next to it so you can adapt it instead of copying blindly.",
    "Examples are filled in throughout, because an empty template teaches nothing; you replace the sample data with yours as you go.",
    "Sections are ordered by how often you will touch them: daily things first, monthly things at the back.",
    "Where a judgement call is needed, the guide shows the trade-off and the option most buyers pick, then lets you choose.",
]
_CLOSERS = [
    "Updates are free for a year and land as a fresh download link by email.",
    "No account or subscription is needed after purchase; the files are yours.",
    "Support is by email, usually answered within one working day.",
    "If it does not fit your workflow, the store refund policy applies.",
]
_FEATURE_POOL = [
    "Step-by-step setup guide with screenshots",
    "Filled-in examples you can copy and edit",
    "Checklists for the recurring weekly tasks",
    "Keyboard-first layout where the tool supports it",
    "Print-friendly summary pages",
    "Version history with plain-language change notes",
    "Common mistakes section drawn from buyer questions",
    "Works offline once downloaded",
]


def build_catalog() -> list[dict]:
    rng = random.Random(20261214)
    products = list(HEROES)
    for i, (name, category, price, fmt) in enumerate(_REST, start=3):
        desc = " ".join([rng.choice(_OPENERS), rng.choice(_MIDDLES), rng.choice(_CLOSERS)])
        products.append({
            "id": f"P{i:02d}",
            "name": name,
            "category": category,
            "price_usd": price,
            "rating": round(rng.uniform(4.2, 4.9), 1),
            "sales": rng.randrange(40, 2400),
            "format": fmt,
            "description": desc,
            "features": rng.sample(_FEATURE_POOL, 5),
            "includes": [f"Main file ({fmt})", "Setup guide (PDF)", "Free updates for 12 months"],
            "compatibility": "See setup guide; no subscription required",
            "updated": f"2026-{rng.randrange(1, 12):02d}-{rng.randrange(1, 28):02d}",
            "changelog": [f"v1.{rng.randrange(0, 6)}: maintenance and example refresh"],
            "faq": [{"q": "How do I receive it?",
                     "a": "Download link by email immediately after checkout."}],
        })
    return products


def load_catalog() -> list[dict]:
    path = DATA_DIR / "catalog.json"
    if path.exists():
        return json.loads(path.read_text())
    return build_catalog()


if __name__ == "__main__":
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    catalog = build_catalog()
    (DATA_DIR / "catalog.json").write_text(json.dumps(catalog, indent=2))
    print(f"wrote {len(catalog)} products")
