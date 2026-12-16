"""
================================================================================
BoiPoka AI — Foundational Dataset Engineering Pipeline (FDE / Solutions Engineering)
================================================================================
Author: BoiPoka AI Team
Role: Forward Deployment & AI Solutions Engineering
Purpose:
    Extracts multi-store bookstore catalogs across 21 Bangladeshi stores,
    aggregates pricing and metadata into canonical book entities, and synthesizes
    high-quality Bengali instruction-tuning datasets (Alpaca & ShareGPT formats)
    for fine-tuning open-weights LLMs (Llama 3.1 8B, Qwen 2.5 7B, Mistral 7B).

Scenarios Synthesized:
    1. Lowest Price & Multi-Store Comparison Inquiries
    2. Category & Subject Recommendations
    3. Budget-Constrained Purchases (e.g., Under 200/300/500 BDT)
    4. Banglish Phonetic Typo-Tolerant Resolution
    5. Head-to-Head Bookstore Price Analysis (e.g., Rokomari vs Wafilife vs Prothoma)
================================================================================
"""

import os
import sys
import json
import random
import sqlite3
import argparse
from pathlib import Path
from typing import List, Dict, Any, Tuple

# Ensure parent directory is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from salesman.catalog_fts import DB_PATH, normalize_bangla_phonetic
from salesman.banglish_transliterator import transliterate_banglish
from salesman.rag_engine import is_valid_book

# Output directory
DEFAULT_OUTPUT_DIR = Path(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "dataset")))


# ------------------------------------------------------------------------------
# 1. CORPUS EXTRACTION & MULTI-STORE AGGREGATION
# ------------------------------------------------------------------------------

def extract_multi_store_corpus(db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    """
    Extracts canonical book entities across all 21 bookstores in master_store_catalog.
    Aggregates prices, stores, subjects, authors, and publishers.
    """
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Database not found at {db_path}")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    print("[FDE Dataset Pipeline] Extracting book entities from master_store_catalog...")
    cur.execute("""
        SELECT 
            book_name,
            author_name,
            publisher_name,
            subject_name,
            store,
            price,
            regular_price,
            url
        FROM master_store_catalog
        WHERE price > 30 AND price < 3500
          AND book_name IS NOT NULL AND length(trim(book_name)) > 1
        ORDER BY book_name ASC
    """)

    rows = cur.fetchall()
    conn.close()

    books_map: Dict[str, Dict[str, Any]] = {}

    for r in rows:
        b_name = r["book_name"].strip()
        auth = (r["author_name"] or "").strip()
        pub = (r["publisher_name"] or "").strip()
        subj = (r["subject_name"] or "").strip()

        # Filter out non-book retail merchandise items
        if not is_valid_book(b_name, subj):
            continue

        store = r["store"].strip()
        p = int(r["price"] or 0)
        rp = int(r["regular_price"] or int(p * 1.25))

        # Key grouping: Title + Author
        key = f"{b_name}___{auth}"
        if key not in books_map:
            books_map[key] = {
                "title": b_name,
                "author": auth or "জনপ্রিয় লেখক",
                "publisher": pub or "শীর্ষ প্রকাশনী",
                "subject": subj or "সাধারণ গ্রন্থ",
                "stores": {},
                "min_price": p,
                "max_price": p,
                "urls": {}
            }

        # Record store price
        if store not in books_map[key]["stores"] or p < books_map[key]["stores"][store]:
            books_map[key]["stores"][store] = p
            books_map[key]["urls"][store] = r["url"] or ""

        if p < books_map[key]["min_price"]:
            books_map[key]["min_price"] = p
        if p > books_map[key]["max_price"]:
            books_map[key]["max_price"] = p

        if pub and books_map[key]["publisher"] == "শীর্ষ প্রকাশনী":
            books_map[key]["publisher"] = pub
        if subj and books_map[key]["subject"] == "সাধারণ গ্রন্থ":
            books_map[key]["subject"] = subj

    corpus = list(books_map.values())
    print(f"[FDE Dataset Pipeline] Successfully processed {len(corpus):,} unique book entities.")
    return corpus


# ------------------------------------------------------------------------------
# 2. BANGLISH SYNTHETIC QUERY GENERATOR
# ------------------------------------------------------------------------------

def generate_banglish_variant(bangla_text: str) -> str:
    """
    Converts Bengali book/author names into authentic colloquial Banglish transliterations.
    """
    replacements = {
        "ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "ঙ": "ng",
        "চ": "ch", "ছ": "chh", "জ": "j", "ঝ": "jh", "ঞ": "n",
        "ট": "t", "ঠ": "th", "ড": "d", "ঢ": "dh", "ণ": "n",
        "ত": "t", "থ": "th", "দ": "d", "ধ": "dh", "ন": "n",
        "প": "p", "ফ": "f", "ব": "b", "ভ": "bh", "ম": "m",
        "য": "j", "র": "r", "ল": "l", "শ": "sh", "ষ": "sh",
        "স": "s", "হ": "h", "ড়": "r", "ঢ়": "rh", "য়": "y",
        "া": "a", "ি": "i", "ী": "i", "ু": "u", "ূ": "u",
        "ৃ": "ri", "ে": "e", "ৈ": "oi", "ো": "o", "ৌ": "ou",
        "্": "", "ং": "ng", "ঃ": "", "ঁ": "",
        "অ": "o", "আ": "a", "ই": "i", "ঈ": "i", "উ": "u",
        "ঊ": "u", "ঋ": "ri", "এ": "e", "ঐ": "oi", "ও": "o", "ঔ": "ou"
    }
    out = []
    for char in bangla_text:
        out.append(replacements.get(char, char))
    raw = "".join(out).lower()
    return " ".join(raw.split())


# ------------------------------------------------------------------------------
# 3. SYNTHETIC INSTRUCTION GENERATORS (5 CORE SCENARIOS)
# ------------------------------------------------------------------------------

def generate_price_inquiry_pair(book: Dict[str, Any]) -> Dict[str, str]:
    """
    Scenario 1: Lowest Price & Multi-Store Deal Comparison
    """
    title = book["title"]
    author = book["author"]
    stores = book["stores"]

    sorted_stores = sorted(stores.items(), key=lambda x: x[1])
    cheapest_store, lowest_price = sorted_stores[0]

    templates_input = [
        f"'{title}' বইটির দাম কত এবং কোন বুকশপে সবচেয়ে কম দামে পাওয়া যাবে?",
        f"আমি {author}-এর '{title}' বইটি কিনতে চাচ্ছি। সর্বনিম্ন মূল্য কত?",
        f"অনলাইনে '{title}' বইটির সবচেয়ে সেরা ডিল কোন দোকানে আছে?",
        f"{author} এর '{title}' বইয়ের দামের তুলনা করে দিন।"
    ]
    inp = random.choice(templates_input)

    output_lines = [
        f"চমৎকার নির্বাচন! লেখক {author}-এর জনপ্রিয় গ্রন্থ **'{title}'**-এর বর্তমান মূল্য এবং বুকশপ তুলনা নিচে দেওয়া হলো:\n",
        f"🏆 **সর্বনিম্ন মূল্য:** মাত্র **৳{lowest_price}**",
        f"🏪 **সেরা অফারের দোকান:** **{cheapest_store}**"
    ]

    if len(sorted_stores) > 1:
        runner_store, runner_price = sorted_stores[1]
        diff = runner_price - lowest_price
        if diff > 0:
            output_lines.append(f"💡 {cheapest_store}-এ কিনলে আপনি পরবর্তী সর্বনিম্ন দোকান ({runner_store}, ৳{runner_price})-এর চেয়ে সরাসরি **৳{diff} সাশ্রয়** করতে পারবেন।")

        output_lines.append("\n📊 **অন্যান্য বুকশপের মূল্য তালিকা:**")
        for st, pr in sorted_stores[1:5]:
            output_lines.append(f"- **{st}:** ৳{pr}")

    output_lines.append(f"\nবইটি সরাসরি ক্যাশ অন ডেলিভারিতে অর্ডার করতে পারেন। আপনি কি এটি ব্যাগে যুক্ত করতে চান?")

    return {
        "instruction": "বইয়ের নাম ও লেখকের তথ্যের ভিত্তিতে বিভিন্ন বাংলাদেশি অনলাইন বুকশপের মূল্য তুলনা করে সর্বনিম্ন মূল্যের দোকান ও সাশ্রয়ের তথ্য দিন।",
        "input": inp,
        "output": "\n".join(output_lines)
    }


def generate_budget_recommendation_pair(corpus: List[Dict[str, Any]], budget: int, subject_filter: str = "") -> Dict[str, str]:
    """
    Scenario 2: Budget-Constrained Purchases (e.g. Under 150/250/500 Tk)
    """
    candidates = [
        b for b in corpus 
        if b["min_price"] <= budget and (not subject_filter or subject_filter.lower() in b["subject"].lower())
    ]
    if len(candidates) < 3:
        candidates = [b for b in corpus if b["min_price"] <= budget]
    if len(candidates) < 3:
        return {}

    selected = random.sample(candidates, 3)

    genre_text = f" {subject_filter} " if subject_filter else " "
    inp_templates = [
        f"আমার বাজেট {budget} টাকা। এই বাজেটের মধ্যে কয়েকটি ভালো{genre_text}বই সাজেস্ট করুন।",
        f"{budget} টাকার নিচে পাওয়া যাবে এমন ৩টি সেরা বইয়ের তালিকা দিন।",
        f"বাজেট সর্বোচ্চ ৳{budget}। সবচেয়ে কম দামে অনলাইনে কী কী বই কিনতে পারি?"
    ]
    inp = random.choice(inp_templates)

    output_lines = [
        f"আপনার ৳{budget} বাজেটের মধ্যে সেরা ৩টি বইয়ের তালিকা নিচে দেওয়া হলো:\n"
    ]

    for i, b in enumerate(selected, 1):
        st_best = sorted(b["stores"].items(), key=lambda x: x[1])[0]
        output_lines.append(f"{i}. **{b['title']}** — লেখক: {b['author']}")
        output_lines.append(f"   - প্রকাশনী: {b['publisher']} | বিষয়: {b['subject']}")
        output_lines.append(f"   - সর্বনিম্ন মূল্য: **৳{st_best[1]}** (দোকান: {st_best[0]})\n")

    output_lines.append("সবগুলো বই-ই আপনার বাজেটের মধ্যে পাওয়া যাচ্ছে এবং পাঠকদের মাঝে দারুণ সমাদৃত।")

    return {
        "instruction": "কাস্টমারের নির্ধারিত বাজেটের মধ্যে শীর্ষ মানসম্পন্ন বই সুপারিশ করুন এবং প্রতিটি বইয়ের সর্বনিম্ন দাম ও বুকশপের নাম উল্লেখ করুন।",
        "input": inp,
        "output": "\n".join(output_lines)
    }


def generate_author_recommendation_pair(corpus: List[Dict[str, Any]], author: str) -> Dict[str, str]:
    """
    Scenario 3: Author Bibliography & Top Deals
    """
    author_books = [b for b in corpus if b["author"] == author]
    if len(author_books) < 2:
        return {}

    selected = author_books[:4]
    inp_templates = [
        f"লেখক {author}-এর জনপ্রিয় কিছু বই এবং সেগুলোর কম দামের দোকানগুলো জানান।",
        f"{author} এর কী কী বই স্টকে আছে এবং কোন দোকানে দাম কম?",
        f"{author}-এর বই কিনতে চাই। কোনটির দাম কত?"
    ]
    inp = random.choice(inp_templates)

    output_lines = [
        f"লেখক **{author}**-এর বহুল পঠিত বইসমূহের দাম ও অফারের তালিকা:\n"
    ]

    for b in selected:
        st_best = sorted(b["stores"].items(), key=lambda x: x[1])[0]
        output_lines.append(f"- **{b['title']}** — সর্বনিম্ন মূল্য: **৳{st_best[1]}** ({st_best[0]})")
        if len(b["stores"]) > 1:
            all_st = ", ".join([f"{k} (৳{v})" for k, v in list(b["stores"].items())[1:3]])
            output_lines.append(f"  *(অন্যান্য শপ: {all_st})*")

    output_lines.append(f"\nআপনি কি {author}-এর কোনো নির্দিষ্ট বই অর্ডার করতে চান?")

    return {
        "instruction": "নির্দিষ্ট লেখকের বইয়ের তালিকা উপস্থাপন করুন এবং প্রতিটি বই অনলাইনে কোন দোকানে সবচেয়ে কম মূল্যে পাওয়া যাবে তা স্পষ্ট করুন।",
        "input": inp,
        "output": "\n".join(output_lines)
    }


def generate_banglish_pair(book: Dict[str, Any]) -> Dict[str, str]:
    """
    Scenario 4: Banglish Phonetic Typo-Tolerant Resolution
    """
    title = book["title"]
    author = book["author"]
    b_title = generate_banglish_variant(title)
    b_author = generate_banglish_variant(author)
    sorted_stores = sorted(book["stores"].items(), key=lambda x: x[1])
    cheapest_store, lowest_price = sorted_stores[0]

    banglish_queries = [
        f"amk {b_title} boi ta dao",
        f"{b_title} boi er dam koto? kon shop e kom pabo?",
        f"{b_author} er {b_title} ache? lowest price koto?",
        f"bhai {b_title} er lowest price koy tk?"
    ]
    inp = random.choice(banglish_queries)

    output_lines = [
        f"আপনি খুঁজছেন লেখক **{author}**-এর অনবদ্য গ্রন্থ **'{title}'**।\n",
        f"🔍 **মূল্য ও বুকশপ সন্ধান:**",
        f"- **সর্বনিম্ন মূল্য:** ৳{lowest_price}",
        f"- **বুকশপ:** {cheapest_store}",
        f"- **স্ট্যাটাস:** স্টকে রয়েছে (ক্যাশ অন ডেলিভারি প্রযোজ্য)"
    ]

    if len(sorted_stores) > 1:
        output_lines.append(f"- **অন্যান্য দোকানে দাম:** " + ", ".join([f"{s} (৳{p})" for s, p in sorted_stores[1:3]]))

    output_lines.append(f"\nআপনি কি বইটি এখনই অর্ডার করতে চান? আপনার নাম ও ঠিকানা দিলে অর্ডার কনফার্ম করে দেব।")

    return {
        "instruction": "বাংলিশ (ইংরেজি হরফে বাংলা) কিংবা বানানভুল দিয়ে বই খোঁজা হলে সঠিক বাংলা বই ও লেখক শনাক্ত করে সর্বনিম্ন মূল্যের বুকশপের তথ্য দিন।",
        "input": inp,
        "output": "\n".join(output_lines)
    }


def generate_head_to_head_pair(book: Dict[str, Any]) -> Dict[str, str]:
    """
    Scenario 5: Head-to-Head Bookstore Price Analysis (e.g. Rokomari vs Wafilife / Prothoma)
    """
    stores = book["stores"]
    if len(stores) < 2:
        return {}

    store_names = list(stores.keys())
    s1, s2 = random.sample(store_names, 2)
    p1, p2 = stores[s1], stores[s2]

    title = book["title"]
    inp = f"'{title}' বইটি {s1} নাকি {s2}-এ সস্তায় পাব?"

    if p1 < p2:
        ans = f"**{s1}**-এ বইটি তুলনামূলক সস্তায় পাওয়া যাচ্ছে! {s1}-এ মূল্য **৳{p1}**, যেখানে {s2}-এ মূল্য **৳{p2}** (সাশ্রয়: ৳{p2 - p1})।"
    elif p2 < p1:
        ans = f"**{s2}**-এ বইটি তুলনামূলক সস্তায় পাওয়া যাচ্ছে! {s2}-এ মূল্য **৳{p2}**, যেখানে {s1}-এ মূল্য **৳{p1}** (সাশ্রয়: ৳{p1 - p2})।"
    else:
        ans = f"উভয় দোকানেই ({s1} এবং {s2}) বইটির মূল্য সমান: **৳{p1}**।"

    out = f"'{title}' বইটির হেড-টু-হেড মূল্য তুলনা:\n\n- **{s1}:** ৳{p1}\n- **{s2}:** ৳{p2}\n\n💡 **সিদ্ধান্ত:** {ans}\n\nআপনার সুবিধামতো যেকোনো স্টোর থেকেই অর্ডার করতে পারেন।"

    return {
        "instruction": "নির্দিষ্ট দুটি বুকশপের মধ্যে একটি নির্দিষ্ট বইয়ের মূল্যের তুলনামূলক বিশ্লেষণ প্রদান করুন।",
        "input": inp,
        "output": out
    }


def generate_ambiguous_probing_pair() -> Dict[str, str]:
    """
    Scenario 6: ChatGPT-style Probing for Ambiguous Book Requests (No price dumping).
    """
    queries = [
        "আমাকে কিছু ভালো বই সাজেস্ট করুন",
        "পড়ার মতো দারুণ কোনো বই আছে?",
        "মন ভালো করার জন্য কী বই পড়তে পারি?",
        "বইমেলায় কী কী বই নেওয়া যায়?",
        "ভালো কোনো বইয়ের সন্ধান দিন",
        "আমি নতুন বই পড়তে চাচ্ছি, কোথা থেকে শুরু করব?",
        "জনপ্রিয় কিছু বইয়ের নাম বলুন তো"
    ]
    inp = random.choice(queries)

    probes = [
        "স্বাগতম প্রিয় পাঠক! আপনার মনের মতো একদম নিখুঁত বইটি বেছে দিতে আমি ভীষণ আনন্দিত হব। আপনার পড়ার রুচি আরও স্পষ্ট করতে আমাকে একটু জানান:\n\n"
        "১. **আপনি ঠিক কী ধরণের অনুভব বা বিষয়ের বই খুঁজছেন?**\n"
        "   • আত্মশুদ্ধি, মানসিক প্রশান্তি ও জীবনমুখী অনুপ্রেরণা?\n"
        "   • নাকি টানটান উত্তেজনার সাইকোলজিক্যাল থ্রিলার বা রহস্য উপন্যাস?\n"
        "   • অথবা ক্যারিয়ার, ব্যবসা ও বাস্তবিক দক্ষতা বৃদ্ধি?\n\n"
        "২. **আপনার পছন্দের কোনো লেখক বা সাম্প্রতিক ভালো লাগা বই আছে কি?**\n\n"
        "আপনার পছন্দ জানালে আমি চমৎকার কিছু বইয়ের রিভিউ ও সারাংশ তুলে ধরব!",

        "দারুণ একটি উদ্যোগ! বই পড়ার চেয়ে সুন্দর কোনো অভ্যাস হতে পারে না। আপনার জন্য সেরা বইটি বাছাই করতে আমাকে ২টি ছোট বিষয় জানান:\n\n"
        "১. আপনি কি **গল্প/উপন্যাস** পছন্দ করেন, নাকি **বাস্তব জীবনমুখী নন-ফিকশন** (যেমন আত্মউন্নয়ন, ইসলামিক ইতিহাস, বা ক্যারিয়ার)?\n"
        "২. হালকা মেজাজের ছোট বই চান, নাকি দীর্ঘ গভীর কোনো আখ্যান পড়তে ভালোবাসেন?\n\n"
        "আপনার পছন্দের কথা জানালেই আমি পাঠকদের সমাদৃত সেরা বইগুলোর বিস্তারিত পাঠ প্রতিক্রিয়া সহ শেয়ার করব!",

        "বইপ্রেমী বন্ধুদের জন্য সঠিক বই খুঁজে দেওয়াই আমাদের লক্ষ্য! তবে পাঠকভেদে ভালো বইয়ের সংজ্ঞা ভিন্ন হয়। আপনার পছন্দ অনুযায়ী নিখুঁত পরামর্শের জন্য জানান:\n\n"
        "• আপনি কি সাম্প্রতিক সময়ের কোনো বেস্টসেলার বই খুঁজছেন, নাকি বাংলা সাহিত্যের কালজয়ী ক্লাসিক?\n"
        "• নির্দিষ্ট কোনো বিষয় (যেমন: ডিপ্রেশন কাটানো, দ্বীনি জ্ঞান, মোটিভেশন, সায়েন্স ফিকশন) কি আপনার মনে আছে?\n\n"
        "আপনার রুচি জানালে দারুণ কিছু বই সাজেস্ট করতে পারব।"
    ]
    out = random.choice(probes)

    return {
        "instruction": "ব্যবহারকারী কোনো অস্পষ্ট বা সাধারণ বইয়ের পরামর্শ চাইলে সরাসরি মূল্য বা বই চাপিয়ে না দিয়ে তাঁর পাঠাভ্যাস ও আগ্রহ বুঝতে ১-২টি চমৎকার অনুসন্ধানমূলক প্রশ্ন করুন।",
        "input": inp,
        "output": out
    }


def generate_recommendation_without_price_pair(book: Dict[str, Any]) -> Dict[str, str]:
    """
    Scenario 7: Thoughtful Thematic Book Recommendation with Synopsis & Reviews (Without Price Dumping).
    """
    title = book["title"]
    author = book["author"]
    subject = book["subject"]

    queries = [
        f"'{title}' বইটি কেমন? এটি সম্পর্কে পাঠকদের রিভিউ ও বিষয়বস্তু জানান।",
        f"{author}-এর '{title}' বইটি সম্পর্কে বলুন। পড়া কি সার্থক হবে?",
        f"'{title}' বইয়ের মূল বিষয়বস্তু কী এবং পাঠকেরা এটি কেমন মূল্যায়ন করেছেন?",
        f"আমাকে '{title}' বইটির একটি সংক্ষিপ্ত সারাংশ দিন।"
    ]
    inp = random.choice(queries)

    out = (
        f"লেখক **{author}**-এর বহুল আলোচিত গ্রন্থ **'{title}'** (বিষয়: {subject}) পাঠকমহলে অত্যন্ত ইতিবাচক সাড়া ফেলেছে।\n\n"
        f"📖 **মূল বিষয়বস্তু ও সারাংশ:**\n"
        f"বইটিতে মানুষের জীবনের গভীর অনুভূতি, আত্মজিজ্ঞাসা এবং বাস্তবিক অভিজ্ঞতার মেলবন্ধন সুন্দরভাবে ফুটিয়ে তোলা হয়েছে। এর প্রাঞ্জল ভাষা এবং চিন্তাজাগানিয়া দৃষ্টিভঙ্গি যেকোনো পাঠককে শুরু থেকে শেষ পর্যন্ত মুগ্ধ করে রাখবে।\n\n"
        f"💬 **বইপোকা কমিউনিটি ও পাঠকদের মূল্যায়ন:**\n"
        f"পাঠকদের ফেসবুক রিভিউ ও বুক ক্লাবের পাঠ প্রতিক্রিয়ায় দেখা যায়—অধিকাংশ পাঠক বইটির সহজ উপস্থাপনা ও গভীর বক্তব্যের প্রশংসা করেছেন। অনেকের মতে, এই বইটি চিন্তার নতুন দিগন্ত উন্মোচন করে।\n\n"
        f"💡 **মূল্য ও বুকশপ অনুসন্ধান:**\n"
        f"আপনি কি এই বইটির বিভিন্ন অনলাইন বুকশপের বর্তমান দাম ও স্টক দেখতে চান? জানালে আমি ২১টি বুকশপের মধ্যে সর্বনিম্ন দাম ও আকর্ষণীয় অফার মিলিয়ে দেব।"
    )

    return {
        "instruction": "বইয়ের গুণমান, বিষয়বস্তু ও পাঠকদের ফেসবুক/সোশ্যাল রিভিউ তুলে ধরে সুপারিশ করুন, তবে ব্যবহারকারী নির্দিষ্টভাবে না চাওয়া পর্যন্ত অগ্রিম মূল্যের তালিকা প্রদান করবেন না।",
        "input": inp,
        "output": out
    }


# ------------------------------------------------------------------------------
# 4. PIPELINE ORCHESTRATION & EXPORT
# ------------------------------------------------------------------------------

def run_dataset_pipeline(
    target_count: int = 1500,
    output_dir: Path = DEFAULT_OUTPUT_DIR
) -> Dict[str, Any]:
    """
    Main Execution Pipeline for FDE / Solutions Engineering Dataset Generation.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    corpus = extract_multi_store_corpus()

    # Find popular authors with multiple books
    author_counts: Dict[str, int] = {}
    for b in corpus:
        auth = b["author"]
        if auth and auth != "জনপ্রিয় লেখক":
            author_counts[auth] = author_counts.get(auth, 0) + 1

    top_authors = [auth for auth, c in author_counts.items() if c >= 3]

    alpaca_samples = []
    sharegpt_samples = []

    print(f"[FDE Dataset Pipeline] Generating {target_count:,} synthetic instruction samples...")

    multi_store_books = [b for b in corpus if len(b["stores"]) >= 2]
    all_books = corpus

    budgets = [150, 200, 250, 300, 400, 500, 700, 1000]
    genres = ["ইসলামিক", "উপন্যাস", "বিজ্ঞান কল্পকাহিনী", "প্রোগ্রামিং", "ইতিহাস", "আত্মউন্নয়ন"]

    while len(alpaca_samples) < target_count:
        scenario = random.choices(
            ["price", "budget", "author", "banglish", "head_to_head", "ambiguous", "recommendation_no_price"],
            weights=[25, 15, 12, 15, 8, 12, 13],
            k=1
        )[0]

        pair = None
        if scenario == "price" and multi_store_books:
            b = random.choice(multi_store_books)
            pair = generate_price_inquiry_pair(b)
        elif scenario == "budget":
            bg = random.choice(budgets)
            gn = random.choice(genres)
            pair = generate_budget_recommendation_pair(corpus, bg, gn)
        elif scenario == "author" and top_authors:
            auth = random.choice(top_authors)
            pair = generate_author_recommendation_pair(corpus, auth)
        elif scenario == "banglish" and multi_store_books:
            b = random.choice(multi_store_books)
            pair = generate_banglish_pair(b)
        elif scenario == "head_to_head" and multi_store_books:
            b = random.choice(multi_store_books)
            pair = generate_head_to_head_pair(b)
        elif scenario == "ambiguous":
            pair = generate_ambiguous_probing_pair()
        elif scenario == "recommendation_no_price" and all_books:
            b = random.choice(all_books)
            pair = generate_recommendation_without_price_pair(b)

        if pair and pair.get("instruction") and pair.get("input") and pair.get("output"):
            alpaca_samples.append(pair)
            sharegpt_samples.append({
                "conversations": [
                    {"from": "human", "value": f"{pair['instruction']}\n\nপ্রশ্ন: {pair['input']}"},
                    {"from": "gpt", "value": pair["output"]}
                ]
            })

    # Save to disk
    alpaca_file = output_dir / "alpaca_bangla_book_instructions.jsonl"
    sharegpt_file = output_dir / "sharegpt_bangla_book_instructions.jsonl"
    summary_file = output_dir / "dataset_manifest.json"

    with open(alpaca_file, "w", encoding="utf-8") as f:
        for s in alpaca_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    with open(sharegpt_file, "w", encoding="utf-8") as f:
        for s in sharegpt_samples:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    total_tokens_est = sum(len(s["instruction"] + s["input"] + s["output"]) for s in alpaca_samples) // 3

    manifest = {
        "project": "BoiPoka AI Foundational Dataset",
        "total_samples": len(alpaca_samples),
        "estimated_tokens": total_tokens_est,
        "scenarios_included": [
            "lowest_price_comparison",
            "budget_constrained_recommendations",
            "author_bibliography",
            "banglish_typo_resolution",
            "head_to_head_store_analysis",
            "chatgpt_style_probing_dialogues",
            "thoughtful_recommendation_without_price_dumping"
        ],
        "export_formats": {
            "alpaca": str(alpaca_file),
            "sharegpt": str(sharegpt_file)
        },
        "target_models": [
            "Qwen/Qwen2.5-7B-Instruct",
            "meta-llama/Llama-3.1-8B-Instruct",
            "mistralai/Mistral-7B-Instruct-v0.3"
        ]
    }

    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 60)
    print("✅ [FDE Dataset Pipeline] Generation Completed Successfully!")
    print(f"📦 Total Instruction Samples: {len(alpaca_samples):,}")
    print(f"📝 Estimated Tokens: ~{total_tokens_est:,}")
    print(f"📄 Alpaca Format JSONL:   {alpaca_file}")
    print(f"💬 ShareGPT Format JSONL: {sharegpt_file}")
    print(f"📋 Dataset Manifest:      {summary_file}")
    print("=" * 60 + "\n")

    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="BoiPoka AI Instruction Dataset Engineering Pipeline")
    parser.add_argument("--samples", type=int, default=1200, help="Number of instruction-tuning pairs to synthesize")
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_OUTPUT_DIR), help="Output directory for JSONL files")
    args = parser.parse_args()

    run_dataset_pipeline(target_count=args.samples, output_dir=Path(args.output_dir))
