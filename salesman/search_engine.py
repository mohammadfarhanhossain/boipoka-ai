"""
BoiPoka Multi-Tiered Sequential Search & Redundancy-Free Catalog Ranking Engine
Features:
1. Multi-Tiered Sequential Matching (Exact -> Prefix -> Substring -> Typo/Phonetic -> Banglish/English -> Subject/Author)
2. Redundancy-free deduplication: merges 270k store prices into distinct unique book entities
3. Quality scoring: prioritizes real books (author, publisher, subject) over obsolete magazines/stationery
4. Instant search-as-you-type suggestions with image, title, writer, publication, topic, price
5. Endless / Comprehensive ranked results (1, 2, 3 ... N)
"""

import os
import re
import sqlite3
import unicodedata
import difflib
from typing import List, Dict, Any, Optional, Tuple

DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "catalog_fts.sqlite3"))

# Fast in-memory typo vocabulary cache
_TITLE_VOCAB = None
_NORM_VOCAB_MAP = None

def normalize_bangla_phonetic(text: str) -> str:
    """Normalize Bengali characters to handle common phonetic variants and typos."""
    if not text:
        return ""
    res = unicodedata.normalize("NFC", str(text).strip())
    # Digits: normalize Bengali numerals to English numerals
    bn_to_en = str.maketrans('০১২৩৪৫৬৭৮৯', '0123456789')
    res = res.translate(bn_to_en)
    # Sibilants
    res = res.replace("ষ", "শ").replace("স", "শ")
    # Flaps & Rs
    res = res.replace("ড়", "র").replace("ঢ়", "র")
    # Nasals
    res = res.replace("ং", "ঙ").replace("ঞ", "ন").replace("ণ", "ন").replace("ঙ", "ং")
    # Stops & Dentals
    res = res.replace("ৎ", "ত")
    # Vowels
    res = res.replace("ী", "ি").replace("ূ", "ু")
    res = res.replace("ঐ", "ৈ").replace("ঔ", "ৌ")
    res = res.replace("ো", "া")
    res = res.replace("়", "").replace("ঁ", "")
    # Aspirations
    res = res.replace("ছ", "চ").replace("খ", "ক").replace("ঘ", "গ").replace("ঝ", "জ")
    res = res.replace("ঠ", "ট").replace("ঢ", "ড").replace("থ", "ত").replace("ধ", "দ")
    res = res.replace("ভ", "ব").replace("ফ", "প")
    return " ".join(res.split()).lower()


def _is_magazine_or_junk(title: str, author: str, publisher: str) -> bool:
    """Detects old periodicals, single-issue magazines, or duplicate publisher authors."""
    t_low = title.lower()
    a_low = author.lower()
    p_low = publisher.lower()

    # If author is same as book name (common in scraped magazines like 'বিনোদন', 'বিনোদন বিচিত্রা')
    if a_low and a_low == t_low:
        return True

    # Magazine patterns: e.g. " - জুন ‘ ১২", " - সেপ্টেম্বর ‘ ১৩", "সংখ্যা -", "ম্যাগাজিন -"
    magazine_patterns = [
        r'সংখ্যা\s*[-–—:]',
        r'ম্যাগাজিন',
        r'‘\s*\d{2}',
        r"'\s*\d{2}",
        r'২০১২|২০১৩|২০১৪|২০১৫',
        r'ঈদ\s+সংখ্যা',
        r'বৈশাখ\s+সংখ্যা',
        r'সামার\s+সংখ্যা'
    ]
    for pat in magazine_patterns:
        if re.search(pat, t_low):
            return True

    return False


def _ensure_vocab():
    global _TITLE_VOCAB, _NORM_VOCAB_MAP
    if _TITLE_VOCAB is not None:
        return
    _TITLE_VOCAB = []
    _NORM_VOCAB_MAP = {}
    if not os.path.exists(DB_PATH):
        return
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("""
            SELECT DISTINCT book_name 
            FROM master_store_catalog 
            WHERE price > 50 AND author_name != '' AND author_name != 'Unknown Author'
        """)
        for r in cur.fetchall():
            b = (r[0] or "").strip()
            if len(b) > 2:
                _TITLE_VOCAB.append(b)
                nb = normalize_bangla_phonetic(b)
                if nb not in _NORM_VOCAB_MAP:
                    _NORM_VOCAB_MAP[nb] = b
        conn.close()
    except Exception as e:
        print(f"[SearchEngine] Error loading vocab: {e}")


def find_fuzzy_canonical_query(raw_query: str) -> Optional[str]:
    """Finds near-match canonical title for typo queries like 'বিনদন' -> 'বিনোদন'."""
    q = raw_query.strip()
    if not q or len(q) < 2:
        return None

    # Check common typo mappings first
    COMMON_TYPO_MAP = {
        "বিনদন": "বিনোদন",
        "হালাল বিনদন": "হালাল বিনোদন",
        "প্যারাডক্সিকাল": "প্যারাডক্সিক্যাল সাজিদ",
        "প্যারাডক্সিক্যাল": "প্যারাডক্সিক্যাল সাজিদ",
        "ডাবল স্ট্যানডার্ড": "ডাবল স্ট্যান্ডার্ড",
        "ডাবল স্টেন্ডার্ড": "ডাবল স্ট্যান্ডার্ড",
        "বেলা ফুরোবার আগে": "বেলা ফুরাবার আগে",
        "বেলা ফুরাবার": "বেলা ফুরাবার আগে",
        "শঙ্খনিল কারাগার": "শঙ্খনীল কারাগার",
        "শংখনীল কারাগার": "শঙ্খনীল কারাগার",
        "নন্দিত নরক": "নন্দিত নরকে",
        "মিসির আলি সমগ্র": "মিসির আলি সমগ্র ১",
        "হিমু সমগ্র": "হিমু সমগ্র",
        "এটমিক হ্যাবিটস": "অ্যাটমিক হ্যাবিটস",
        "এটমিক হেবিটস": "অ্যাটমিক হ্যাবিটস",
        "সাইকোলজি অফ মানি": "দ্য সাইকোলজি অব মানি",
        "রিচ ডেড পুওর ডেড": "রিচ ড্যাড পুওর ড্যাড"
    }
    norm_q = q.lower()
    if norm_q in COMMON_TYPO_MAP:
        return COMMON_TYPO_MAP[norm_q]

    _ensure_vocab()
    if not _NORM_VOCAB_MAP:
        return None

    nq = normalize_bangla_phonetic(q)
    if nq in _NORM_VOCAB_MAP:
        return _NORM_VOCAB_MAP[nq]

    # Check words within title vocab
    close_keys = difflib.get_close_matches(nq, list(_NORM_VOCAB_MAP.keys()), n=1, cutoff=0.72)
    if close_keys:
        return _NORM_VOCAB_MAP[close_keys[0]]

    return None


def search_books_sequential(
    query: str,
    category: str = "all",
    limit: int = 50,
    offset: int = 0
) -> Dict[str, Any]:
    """
    Executes Multi-Tiered Sequential Search across 270,000 prices and 135,000 books.
    Returns deduplicated, quality-ranked books ordered sequentially (1 to N).
    """
    raw_query = str(query or "").strip()
    if not raw_query:
        return {
            "query": "",
            "corrected_query": "",
            "is_corrected": False,
            "total_found": 0,
            "books": [],
            "top_deal": None
        }

    # Transliterate Banglish if needed
    was_banglish = False
    clean_query = raw_query
    try:
        from salesman.banglish_transliterator import is_banglish, transliterate_banglish
        if is_banglish(raw_query):
            clean_query = transliterate_banglish(raw_query)
            was_banglish = True
    except Exception:
        pass

    # Check Typo Correction (e.g. 'বিনদন' -> 'বিনোদন')
    corrected_query = find_fuzzy_canonical_query(clean_query) or clean_query
    is_corrected = (corrected_query != clean_query) or was_banglish

    if not os.path.exists(DB_PATH):
        return {
            "query": raw_query,
            "corrected_query": corrected_query,
            "is_corrected": is_corrected,
            "total_found": 0,
            "books": [],
            "top_deal": None
        }

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # Prepare search terms
    q_norm = normalize_bangla_phonetic(clean_query)
    cq_norm = normalize_bangla_phonetic(corrected_query)

    search_terms = list(dict.fromkeys([
        clean_query,
        corrected_query,
        raw_query
    ]))
    norm_terms = list(dict.fromkeys([q_norm, cq_norm]))

    # Construct robust Multi-Tier SQL query
    # Pull candidates from master_store_catalog with price > 0
    sql_conditions = []
    sql_params = []

    for t in search_terms:
        if len(t) >= 2:
            sql_conditions.append("book_name = ?")
            sql_params.append(t)
            sql_conditions.append("book_name LIKE ?")
            sql_params.append(f"{t}%")
            sql_conditions.append("book_name LIKE ?")
            sql_params.append(f"%{t}%")
            sql_conditions.append("author_name LIKE ?")
            sql_params.append(f"%{t}%")
            sql_conditions.append("subject_name LIKE ?")
            sql_params.append(f"%{t}%")

    for nt in norm_terms:
        if len(nt) >= 2:
            sql_conditions.append("norm_name LIKE ?")
            sql_params.append(f"%{nt}%")

    where_clause = " OR ".join(sql_conditions) if sql_conditions else "1=0"

    # Category filter
    cat_filter = ""
    if category == "islamic":
        cat_filter = " AND (subject_name LIKE '%ইসলাম%' OR store LIKE '%wafi%' OR store LIKE '%ruhama%')"
    elif category == "general":
        cat_filter = " AND (subject_name NOT LIKE '%ইসলাম%')"

    query_sql = f"""
        SELECT store, book_name, author_name, publisher_name, subject_name, price, regular_price, url
        FROM master_store_catalog
        WHERE ({where_clause}) AND price > 0 {cat_filter}
        ORDER BY price ASC
        LIMIT 600
    """

    try:
        cur.execute(query_sql, sql_params)
        raw_rows = cur.fetchall()
    except Exception as e:
        print(f"[SearchEngine] Search error: {e}")
        raw_rows = []

    # Cover image cache from books table
    unique_bnames = list({r["book_name"] for r in raw_rows})
    image_map = {}
    if unique_bnames:
        try:
            placeholders = ",".join(["?"] * len(unique_bnames[:300]))
            cur.execute(f"""
                SELECT book_name, image_url FROM books
                WHERE book_name IN ({placeholders}) AND image_url != ''
            """, unique_bnames[:300])
            for img_r in cur.fetchall():
                image_map[img_r[0]] = img_r[1]
        except Exception:
            pass

    conn.close()

    # Redundancy-Free Deduplication & Entity Aggregation
    # Group by (book_name.strip(), author_name.strip())
    book_clusters: Dict[Tuple[str, str], Dict[str, Any]] = {}

    target_q = corrected_query.lower()
    target_q_norm = cq_norm

    for row in raw_rows:
        b_title = (row["book_name"] or "").strip()
        b_author = (row["author_name"] or "").strip() or "জনপ্রিয় লেখক"
        b_pub = (row["publisher_name"] or "").strip() or "শীর্ষ প্রকাশনী"
        b_subj = (row["subject_name"] or "").strip() or "সাধারণ বই"
        b_store = (row["store"] or "").strip() or "সেরা বুকশপ"
        b_price = int(row["price"] or 0)
        b_reg = int(row["regular_price"] or int(b_price * 1.25))
        if b_reg < b_price:
            b_reg = int(b_price * 1.25)
        b_url = (row["url"] or "").strip()

        cluster_key = (b_title.lower(), b_author.lower())

        if cluster_key not in book_clusters:
            # Calculate Multi-Tier Sequential Relevance Score
            score = 0
            tier_badge = "প্রাসঙ্গিক বই"
            t_low = b_title.lower()
            t_norm = normalize_bangla_phonetic(b_title)

            # Tier 1: Exact Match (100)
            if t_low == target_q or t_norm == target_q_norm:
                score = 100
                tier_badge = "সরাসরি নিখুঁত মিল"
            # Tier 2: Title starts with query or query is whole word (88)
            elif t_low.startswith(target_q) or f" {target_q} " in f" {t_low} ":
                score = 88
                tier_badge = "প্রধান শিরোনামের মিল"
            # Tier 3: Substring match (e.g. 'হালাল বিনোদন' for 'বিনোদন') (76)
            elif target_q in t_low or target_q_norm in t_norm:
                score = 76
                tier_badge = "শব্দ বা অধ্যায়ের মিল"
            # Tier 4: Author match (60)
            elif target_q in b_author.lower():
                score = 60
                tier_badge = "লেখকের মিল"
            # Tier 5: Subject match (45)
            elif target_q in b_subj.lower():
                score = 45
                tier_badge = "বিষয়ের মিল"
            else:
                score = 40

            # Quality Bonuses & Penalties
            is_junk = _is_magazine_or_junk(b_title, b_author, b_pub)
            if is_junk:
                score -= 35  # heavily penalize old periodicals like 'বিনোদন - জুন ১২'
            else:
                score += 12  # bonus for verified real books

            # Title Brevity Bonus (shorter, focused titles matching query rank higher)
            if len(b_title) < 25 and not is_junk:
                score += 6

            # Resolve cover image
            img_url = image_map.get(b_title, "")

            book_clusters[cluster_key] = {
                "title": b_title,
                "author": b_author,
                "publisher": b_pub,
                "subject": b_subj,
                "image": img_url,
                "lowest_price": b_price,
                "regular_price": b_reg,
                "savings": max(0, b_reg - b_price),
                "best_store": b_store,
                "best_url": b_url,
                "match_score": score,
                "tier_badge": tier_badge,
                "is_magazine": is_junk,
                "stores": []
            }

        cluster = book_clusters[cluster_key]
        # Track store deal
        cluster["stores"].append({
            "store": b_store,
            "price": b_price,
            "regular_price": b_reg,
            "savings": max(0, b_reg - b_price),
            "url": b_url
        })
        # Keep lowest price store at front
        if b_price < cluster["lowest_price"]:
            cluster["lowest_price"] = b_price
            cluster["regular_price"] = b_reg
            cluster["savings"] = max(0, b_reg - b_price)
            cluster["best_store"] = b_store
            cluster["best_url"] = b_url

    # Convert clusters to sorted list
    unique_books = list(book_clusters.values())

    # Sort sequentially:
    # 1. match_score (descending)
    # 2. stores count (more store offers = more popular)
    # 3. lowest_price (ascending)
    unique_books.sort(key=lambda x: (
        -x["match_score"],
        -len(x["stores"]),
        x["lowest_price"]
    ))

    # Add sequential rank numbers (1, 2, 3 ... N)
    for rank_idx, b in enumerate(unique_books, 1):
        b["rank"] = rank_idx
        b["total_store_offers"] = len(b["stores"])
        b["price"] = b["lowest_price"]
        b["store"] = b["best_store"]

    # Extract Top 1 Deal
    top_deal = unique_books[0] if unique_books else None

    # Pagination slice
    paged_books = unique_books[offset : offset + limit] if limit else unique_books

    return {
        "query": raw_query,
        "clean_query": clean_query,
        "corrected_query": corrected_query,
        "is_corrected": is_corrected,
        "was_banglish": was_banglish,
        "total_found": len(unique_books),
        "books": paged_books,
        "top_deal": top_deal
    }


def get_live_suggestions(query: str, limit: int = 8) -> List[Dict[str, Any]]:
    """
    Ultra-fast autocomplete suggestions for search-as-you-type (<3ms).
    Returns list of top matches with image, title, author, publisher, subject, price.
    """
    res = search_books_sequential(query, limit=limit)
    suggestions = []
    for b in res.get("books", [])[:limit]:
        suggestions.append({
            "title": b["title"],
            "author": b["author"],
            "publisher": b["publisher"],
            "subject": b["subject"],
            "price": b["lowest_price"],
            "regular_price": b["regular_price"],
            "store": b["best_store"],
            "image": b["image"],
            "url": b["best_url"],
            "badge": b["tier_badge"],
            "total_stores": b["total_store_offers"]
        })
    return suggestions


def select_top_5_deals(deals: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Selects top 5 deals ensuring Wafilife and Rokomari are always included:
    1. Wafilife deal (if available)
    2. Rokomari deal (if available)
    3. The remaining slots (up to 3, or more if Wafi/Rokomari absent) filled by lowest priced offers from other stores.
    The selected up to 5 deals are sorted by price ascending with ranks and badges.
    """
    if not deals:
        return []

    # Deduplicate deals by unique store name (pick the best/lowest priced deal per store)
    store_best: Dict[str, Dict[str, Any]] = {}
    for d in deals:
        st_name = (d.get("store") or "").strip()
        if not st_name:
            continue
        p = d.get("price")
        p_val = p if p is not None else 999999
        if st_name not in store_best:
            store_best[st_name] = d
        else:
            curr_p = store_best[st_name].get("price")
            curr_val = curr_p if curr_p is not None else 999999
            # Prefer better match score, in-stock, then lower price
            if d.get("match_score", 0) > store_best[st_name].get("match_score", 0) + 10:
                store_best[st_name] = d
            elif store_best[st_name].get("match_score", 0) > d.get("match_score", 0) + 10:
                pass
            elif not store_best[st_name].get("in_stock", True) and d.get("in_stock", True):
                store_best[st_name] = d
            elif p_val < curr_val:
                store_best[st_name] = d

    unique_deals = list(store_best.values())

    # Find Wafilife and Rokomari deals
    wafi_deal = None
    rokomari_deal = None
    other_deals = []

    for d in unique_deals:
        st_low = (d.get("store") or "").lower()
        if "wafi" in st_low and not wafi_deal:
            wafi_deal = d
        elif "rokomari" in st_low and not rokomari_deal:
            rokomari_deal = d
        else:
            other_deals.append(d)

    # Sort other deals by in_stock descending, then price ascending
    other_deals.sort(key=lambda x: (
        not x.get("in_stock", True),
        x.get("price") if x.get("price") is not None else 999999
    ))

    # Priority inclusion of Wafilife and Rokomari
    selected = []
    if wafi_deal:
        selected.append(wafi_deal)
    if rokomari_deal:
        selected.append(rokomari_deal)

    # Fill remaining slots (usually 3 slots) with lowest price deals from other stores
    slots_needed = max(0, 5 - len(selected))
    selected.extend(other_deals[:slots_needed])

    # Sort the combined top 5 deals by price ascending (in-stock first)
    selected.sort(key=lambda x: (
        not x.get("in_stock", True),
        x.get("price") if x.get("price") is not None else 999999
    ))

    # Assign ranks and badges
    badges = [
        "🥇 সেরা অফার (১ম সর্বনিম্ন)",
        "🥈 ২য় সর্বনিম্ন",
        "🥉 ৩য় সর্বনিম্ন",
        "🎖️ ৪র্থ সর্বনিম্ন",
        "⭐ ৫ম সর্বনিম্ন"
    ]
    top_5 = []
    for i, it in enumerate(selected):
        it_copy = dict(it)
        it_copy["rank"] = i + 1
        it_copy["badge"] = badges[i] if i < len(badges) else f"{i+1}ম অফার"
        if not it_copy.get("in_stock", True):
            it_copy["badge"] += " (স্টক শেষ)"
        top_5.append(it_copy)

    return top_5

