"""
Entity Merger & Canonical Resolution Engine for Authors & Publishers.
Merges duplicate spelling variations, honorific prefixes, legal suffixes,
and aliases across the 270,000+ catalog into unified canonical entities.
"""

import re
import sqlite3
import urllib.parse
from collections import defaultdict
from salesman.catalog_fts import DB_PATH, normalize_bangla_phonetic

# Non-publisher retail and placeholder junk
NON_PUBLISHERS = {
    'unknown', 'unknown publisher', 'অজ্ঞাত', 'অজ্ঞাত প্রকাশনী', 'none', 'n/a',
    'abc toys', 'sevendays notes', 'general', '', 'null'
}

# Non-author retail, publishers, and placeholder junk mistakenly placed in author field
NON_AUTHORS = {
    'unknown', 'unknown author', 'অজ্ঞাত', 'অজ্ঞাত লেখক', 'none', 'n/a',
    'লেকচার', 'পাঞ্জেরী সম্পাদনা পর্ষদ', 'রয়েল সম্পাদনা পর্ষদ', 'মাকতাবাতুল ফাতাহ বাংলাদেশ',
    'আল ফাতাহ পাবলিকেশন্স', 'আল-কাউসার প্রকাশনী', 'প্রাণ', 'কওমী লাইব্রেরী', 'আনোয়ার লাইব্রেরী',
    'qna publications', 'কবির পাবলিকেশন্স', 'দিকদর্শন প্রকাশনী', 'ফয়েজিয়া কুতুবখানা',
    'abc toys', 'sevendays notes', 'সম্পাদনা পর্ষদ', 'অন্যান্য', '', 'null'
}

MULTI_WORD_HONORIFICS = [
    'শাইখুল ইসলাম', 'হাকীমুল উম্মত', 'হুজ্জাতুল ইসলাম', 'জাতীয় কবি',
    'বিশ্বকবি', 'পীর সাহেব'
]

SINGLE_HONORIFICS = [
    'মুফতী', 'মুফতি', 'মাওলানা', 'আল্লামা', 'ড.', 'ডক্টর', 'ডা.',
    'প্রফেসর', 'অধ্যাপক', 'হযরত', 'হাফেজ', 'কারী', 'ইমাম',
    'শাইখ', 'শেখ', 'শায়খ', 'সৈয়দ', 'মোঃ'
]

PUBLISHER_SUFFIXES = [
    'লিমিটেড', 'লি.', 'লি:', 'ltd', 'ltd.', 'সংস্থা', 'পাবলিকেশন্স', 'পাবলিকেশনস',
    'পাবলিকেশন', 'প্রকাশনী', 'প্রকাশনা', 'প্রকাশন', 'প্রকাশ', 'পাবলিশার্স',
    'বুক হাউস', 'বুক কর্নার', 'বুক সেন্টার', 'গ্রন্থ প্রকাশ', 'লাইব্রেরী', 'লাইব্রেরি',
    'বুকস্', 'বুকস', 'বুক কনসার্ন'
]

PUBLISHER_PREFIXES = [
    'দি ', 'দ্য ', 'মেসার্স ', 'আল-', 'মেসার্স'
]

_CACHED_PUBLISHERS = None
_CACHED_AUTHORS = None
_PUB_CLUSTER_BY_NAME = {}
_AUTH_CLUSTER_BY_NAME = {}


def clean_text(s: str) -> str:
    if not s:
        return ""
    # Strip zero-width chars and extra spaces
    s = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', str(s))
    # Normalize য় vs য়
    s = s.replace('\u09af\u09bc', 'য়').replace('য়', 'য়')
    s = re.sub(r'\s+', ' ', s).strip()
    return s


# ==============================================================================
# PUBLISHER / PUBLICATION MERGING
# ==============================================================================

def publisher_canonical_key(raw_name: str) -> str:
    """Computes a normalized root key for grouping publisher variants."""
    s = clean_text(raw_name)
    if not s or s.lower() in NON_PUBLISHERS:
        return ""

    # Preserve distinct regional branch tags (India vs Local, Chittagong vs Local)
    geo_tag = ""
    for g in ['(ভারত)', '(ইন্ডিয়া)', '(চট্টগ্রাম)', '(ঢাকা)']:
        if g in s:
            geo_tag = f" {g}"
            break

    # Strip other parentheses/acronyms for root calculation
    s_clean = re.sub(r'\(.*?\)', '', s).strip()

    # Strip prefixes
    for pref in PUBLISHER_PREFIXES:
        if s_clean.startswith(pref):
            s_clean = s_clean[len(pref):].strip()

    # Iteratively strip suffixes
    changed = True
    while changed:
        changed = False
        for suf in PUBLISHER_SUFFIXES:
            if s_clean.endswith(suf):
                s_clean = s_clean[:-len(suf)].strip()
                changed = True

    if len(s_clean) < 2:
        s_clean = s

    # Phonetic normalization (appending geo tag if present)
    return normalize_bangla_phonetic(s_clean + geo_tag)


def _build_publisher_clusters():
    global _CACHED_PUBLISHERS, _PUB_CLUSTER_BY_NAME
    if _CACHED_PUBLISHERS is not None:
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''
        SELECT publisher_name, count(DISTINCT book_name) as cnt 
        FROM master_store_catalog 
        WHERE publisher_name is not null AND publisher_name != ''
        GROUP BY publisher_name 
        ORDER BY cnt DESC
    ''')
    raw_pubs = cur.fetchall()
    conn.close()

    clusters = defaultdict(lambda: {"total_cnt": 0, "variants": {}, "raw_variants": set()})

    for raw_p, cnt in raw_pubs:
        p_clean = clean_text(raw_p)
        if not p_clean or p_clean.lower() in NON_PUBLISHERS:
            continue
        # Avoid non-book retail artifact
        if "toys" in p_clean.lower() or "notes" in p_clean.lower():
            continue

        root = publisher_canonical_key(p_clean)
        if not root:
            continue

        clusters[root]["total_cnt"] += cnt
        clusters[root]["variants"][p_clean] = clusters[root]["variants"].get(p_clean, 0) + cnt
        clusters[root]["raw_variants"].add(raw_p)
        clusters[root]["raw_variants"].add(p_clean)

    result_list = []
    _PUB_CLUSTER_BY_NAME.clear()

    # Well-known preferred official publication display names
    PREFERRED_PUB_NAMES = {
        "পাঞজেরি": "পাঞ্জেরী পাবলিকেশন্স",
        "অননযা": "অনন্যা",
        "ৈতিহয": "ঐতিহ্য",
        "আগামি": "আগামী প্রকাশনী",
        "কথা পরকাশ": "কথাপ্রকাশ",
        "শময়": "সময় প্রকাশন",
        "শেবা": "সেবা প্রকাশনী",
        "পরথমা": "প্রথমা প্রকাশন",
        "অবশর": "অবসর প্রকাশনা সংস্থা",
        "জঞানকোশ": "জ্ঞানকোষ প্রকাশনী",
        "গারডিয়ান": "গার্ডিয়ান পাবলিকেশনস",
        "অনযপরকাশ": "অন্যপ্রকাশ",
        "ইউনিভারশিটি পরেশ": "দি ইউনিভার্সিটি প্রেস লিমিটেড (UPL)",
        "কওমি": "কওমী লাইব্রেরী",
        "আনোয়ার": "আনোয়ার লাইব্রেরী",
        "রয়েল শায়েনটিফিক": "দি রয়েল সায়েন্টিফিক পাবলিকেশন্স",
        "ইতযাদি": "ইত্যাদি গ্রন্থ প্রকাশ",
        "এডরন": "অ্যাডর্ন পাবলিকেশন",
        "অনবেশা": "অন্বেষা প্রকাশন",
        "বাংল একাডেমি": "বাংলা একাডেমি",
        "দারুশ শালাম": "দারুস সালাম",
        "বাতিঘর": "বাতিঘর",
        "আদরশ": "আদর্শ",
        "ইশলামিক ফাউনডেশন": "ইসলামিক ফাউন্ডেশন",
        "লেকচার": "লেকচার পাবলিকেশন্স",
        "পরফেশর’শ": "প্রফেসর’স পাবলিকেশন্স",
        "শিশটেক": "সিসটেক পাবলিকেশন্স",
        "মাকতাবাতুল ফাতাহ": "মাকতাবাতুল ফাতাহ বাংলাদেশ",
        "মাকতাবাতুল ফাতাহ বাংলাদেশ": "মাকতাবাতুল ফাতাহ বাংলাদেশ",
        "অনয": "অন্যপ্রকাশ",
        "বাবুই": "বাবুই",
        "আবির": "আবীর পাবলিকেশন্স",
        "আদি": "আদী প্রকাশন",
        "নাদিয়াতুল কুরআন": "নাদিয়াতুল কুরআন প্রকাশনী",
        "চনদরবিনদু": "চন্দ্রবিন্দু",
        "অকশর (ভারত)": "অক্ষর প্রকাশন (ভারত)"
    }

    for root, data in clusters.items():
        variants = data["variants"]
        raw_variants_list = list(data["raw_variants"])

        # Determine primary display name
        if root in PREFERRED_PUB_NAMES and any(PREFERRED_PUB_NAMES[root] in v for v in variants):
            primary = PREFERRED_PUB_NAMES[root]
        else:
            primary = max(variants.items(), key=lambda x: x[1])[0]

        total_cnt = data["total_cnt"]

        entry = {
            "name": primary,
            "count": f"{total_cnt:,}",
            "raw_count": total_cnt,
            "variants": raw_variants_list,
            "icon": "🏢",
            "url": f"/?publisher={urllib.parse.quote(primary)}"
        }
        result_list.append(entry)

        # Index all variants and primary pointing to this cluster's raw variants
        _PUB_CLUSTER_BY_NAME[primary] = raw_variants_list
        _PUB_CLUSTER_BY_NAME[clean_text(primary)] = raw_variants_list
        _PUB_CLUSTER_BY_NAME[root] = raw_variants_list
        for v in raw_variants_list:
            _PUB_CLUSTER_BY_NAME[v] = raw_variants_list
            _PUB_CLUSTER_BY_NAME[clean_text(v)] = raw_variants_list

    result_list.sort(key=lambda x: x["raw_count"], reverse=True)
    _CACHED_PUBLISHERS = result_list


def get_merged_publishers_directory(limit: int = 2500) -> list[dict]:
    """Returns all canonical merged publications sorted by book count."""
    _build_publisher_clusters()
    if limit and limit > 0:
        return _CACHED_PUBLISHERS[:limit]
    return _CACHED_PUBLISHERS


def get_publisher_variants(pub_name: str) -> list[str]:
    """Given a publisher name, returns all matching raw database variants."""
    _build_publisher_clusters()
    clean_p = clean_text(pub_name)
    if clean_p in _PUB_CLUSTER_BY_NAME:
        return _PUB_CLUSTER_BY_NAME[clean_p]
    if pub_name in _PUB_CLUSTER_BY_NAME:
        return _PUB_CLUSTER_BY_NAME[pub_name]
    root = publisher_canonical_key(clean_p)
    if root in _PUB_CLUSTER_BY_NAME:
        return _PUB_CLUSTER_BY_NAME[root]
    return [pub_name, clean_p] if pub_name else []


# ==============================================================================
# AUTHOR MERGING
# ==============================================================================

def author_canonical_key(raw_name: str) -> str:
    """Computes a normalized root key for grouping author variants."""
    s = clean_text(raw_name)
    if not s or s.lower() in NON_AUTHORS:
        return ""

    # Filter out obvious publishers/editing boards mistakenly placed in author field
    for bad in ['সম্পাদনা পর্ষদ', 'পাবলিকেশন্স', 'পাবলিকেশনস', 'লাইব্রেরী', 'কুতুবখানা', 'বুক হাউস']:
        if bad in s:
            return ""

    # Remove text in parentheses e.g. (شيخ الاسلام مفتي محمد تقي عثماني) or (রহ.) or (রহঃ)
    s_clean = re.sub(r'\(.*?\)', '', s).strip()
    # Remove Arabic script if any left
    s_clean = re.sub(r'[\u0600-\u06FF]+', '', s_clean).strip()

    # Remove multi-word honorific phrases first
    for m in MULTI_WORD_HONORIFICS:
        s_clean = s_clean.replace(m, ' ')

    # Remove single honorific words
    words = s_clean.split()
    clean_words = []
    for w in words:
        w_clean = w.strip('.,()')
        if w_clean in SINGLE_HONORIFICS or w_clean in ['রহ.', 'রহঃ', 'র.', 'র', 'রহিমাহুল্লাহ', 'হাফিজাহুল্লাহ', 'হাফিযাহুল্লাহ', 'স্যার']:
            continue
        clean_words.append(w)
    s_clean = " ".join(clean_words).strip()

    # Normalize common optional 'মুহাম্মাদ / মুহাম্মদ / মোহাম্মদ' prefix when followed by 2+ words
    for mp in ['মুহাম্মাদ ', 'মুহাম্মদ ', 'মোহাম্মদ ']:
        if s_clean.startswith(mp):
            rem = s_clean[len(mp):].strip()
            if len(rem.split()) >= 2:
                s_clean = rem
                break

    if len(s_clean) < 2:
        s_clean = s

    return normalize_bangla_phonetic(s_clean)


def _build_author_clusters():
    global _CACHED_AUTHORS, _AUTH_CLUSTER_BY_NAME
    if _CACHED_AUTHORS is not None:
        return

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''
        SELECT author_name, count(DISTINCT book_name) as cnt 
        FROM master_store_catalog 
        WHERE author_name is not null AND author_name != ''
        GROUP BY author_name 
        ORDER BY cnt DESC
    ''')
    raw_authors = cur.fetchall()
    conn.close()

    clusters = defaultdict(lambda: {"total_cnt": 0, "variants": {}, "raw_variants": set()})

    for raw_a, cnt in raw_authors:
        a_clean = clean_text(raw_a)
        if not a_clean or a_clean.lower() in NON_AUTHORS:
            continue
        # Avoid non-book retail artifact
        if "toys" in a_clean.lower() or "notes" in a_clean.lower() or "সম্পাদনা" in a_clean:
            continue

        root = author_canonical_key(a_clean)
        if not root:
            continue

        clusters[root]["total_cnt"] += cnt
        clusters[root]["variants"][a_clean] = clusters[root]["variants"].get(a_clean, 0) + cnt
        clusters[root]["raw_variants"].add(raw_a)
        clusters[root]["raw_variants"].add(a_clean)

    result_list = []
    _AUTH_CLUSTER_BY_NAME.clear()

    # Preferred official author display names
    PREFERRED_AUTH_NAMES = {
        "হুমায়ুন আহামেদ": "হুমায়ূন আহমেদ",
        "রবিনদরনাথ ঠাকুর": "রবীন্দ্রনাথ ঠাকুর",
        "কাজি নজরল ইশলাম": "কাজী নজরুল ইসলাম",
        "আরীফ আজ়াদ": "আরিফ আজাদ",
        "আরিফ আজাদ": "আরিফ আজাদ",
        "শামশুল আরেফিন": "ডা. শামসুল আরেফীন",
        "জ়াফর ইকবাল": "মুহম্মদ জাফর ইকবাল",
        "তাকি উশমানি": "মুফতী তাকী উসমানী",
        "আশরাফ আলি থানভি": "মাওলানা আশরাফ আলী থানভী",
        "আহমদ ছফা": "আহমদ ছফা",
        "শরতচনদর চটটোপাধযায়": "শরৎচন্দ্র চট্টোপাধ্যায়",
        "বনকিমচনদর চটটোপাধযায়": "বঙ্কিমচন্দ্র চট্টোপাধ্যায়",
        "শুনিল গনগোপাধযায়": "সুনীল গঙ্গোপাধ্যায়",
        "তারিক জামিল": "মাওলানা তারিক জামিল",
        "মুহিউদদিন ইয়াহইয়া আন-নববি": "ইমাম মুহিউদ্দীন ইয়াহইয়া আন-নববী (রহ.)",
        "মুহিউদদীন ইয়াহইয়া আন-নববী": "ইমাম মুহিউদ্দীন ইয়াহইয়া আন-নববী (রহ.)",
        "খনদকার আবুল খায়ের": "খন্দকার আবুল খায়ের (রহ.)",
        "মুনিরুল ইশলাম": "মাওলানা মুনীরুল ইসলাম",
        "রাগিব শারজানি": "ড. রাগিব সারজানী",
        "আবদুল মালিক আল কাশিম": "আবদুল মালিক আল কাসিম",
        "কাজি আবুল কালাম শিদদিক": "কাজী আবুল কালাম সিদ্দীক",
        "আলি মুহামমদ শাললাবি": "ড. আলী মুহাম্মদ সাল্লাবী",
        "আবদুশ শহিদ নাশিম": "মাওলানা আবদুস শহীদ নাসিম",
        "নাশিম আরাফাত": "মাওলানা নাসীম আরাফাত",
        "মাহবুবুর রহমান": "মাহবুবুর রহমান (আইসিটি)",
        "মাহবুবুর রহমান আইশিটি": "মাহবুবুর রহমান (আইসিটি)",
        "শাইয়েদ আবুল আলা মওদুদি": "সাইয়েদ আবুল আলা মওদূদী",
        "ডেল কারনেগি": "ডেল কার্নেগী",
        "জালালুদদিন শুয়ুতি": "আল্লামা জালালুদ্দীন সুয়ূতী রহ.",
        "শামশুজজামান খান": "শামসুজ্জামান খান",
        "শাখাওয়াত হোশেন": "ড. মোঃ সাখাওয়াত হোসেন",
        "মোঃ শাখাওয়াত হোশেন": "ড. মোঃ সাখাওয়াত হোসেন",
        "আহশান হাবিব": "আহসান হাবীব",
        "শামশুল হক": "সৈয়দ শামসুল হক",
        "রফিকুল ইশলাম": "রফিকুল ইসলাম",
        "রাজিব আহমেদ": "রাজিব আহমেদ",
        "আমিনুল ইশলাম": "আমিনুল ইসলাম"
    }

    for root, data in clusters.items():
        variants = data["variants"]
        raw_variants_list = list(data["raw_variants"])

        # Clean display names without ugly parentheses
        clean_variants = {}
        for v, count in variants.items():
            cv = re.sub(r'\(.*?\)', '', v).strip()
            cv = re.sub(r'[\u0600-\u06FF]+', '', cv).strip()
            cv = re.sub(r'\s+', ' ', cv).strip()
            if not cv:
                cv = v
            clean_variants[cv] = clean_variants.get(cv, 0) + count

        if root in PREFERRED_AUTH_NAMES:
            primary = PREFERRED_AUTH_NAMES[root]
        else:
            primary = max(clean_variants.items(), key=lambda x: x[1])[0]

        total_cnt = data["total_cnt"]

        entry = {
            "name": primary,
            "count": f"{total_cnt:,}",
            "raw_count": total_cnt,
            "variants": raw_variants_list,
            "icon": "✍️",
            "url": f"/?author={urllib.parse.quote(primary)}"
        }
        result_list.append(entry)

        # Index all variants and primary pointing to this cluster's raw variants
        _AUTH_CLUSTER_BY_NAME[primary] = raw_variants_list
        _AUTH_CLUSTER_BY_NAME[clean_text(primary)] = raw_variants_list
        _AUTH_CLUSTER_BY_NAME[root] = raw_variants_list
        for v in raw_variants_list:
            _AUTH_CLUSTER_BY_NAME[v] = raw_variants_list
            _AUTH_CLUSTER_BY_NAME[clean_text(v)] = raw_variants_list

    result_list.sort(key=lambda x: x["raw_count"], reverse=True)
    _CACHED_AUTHORS = result_list


def get_merged_authors_directory(limit: int = 2500) -> list[dict]:
    """Returns all canonical merged authors sorted by book count."""
    _build_author_clusters()
    if limit and limit > 0:
        return _CACHED_AUTHORS[:limit]
    return _CACHED_AUTHORS


def get_author_variants(author_name: str) -> list[str]:
    """Given an author name, returns all matching raw database variants."""
    _build_author_clusters()
    clean_a = clean_text(author_name)
    if clean_a in _AUTH_CLUSTER_BY_NAME:
        return _AUTH_CLUSTER_BY_NAME[clean_a]
    if author_name in _AUTH_CLUSTER_BY_NAME:
        return _AUTH_CLUSTER_BY_NAME[author_name]
    root = author_canonical_key(clean_a)
    if root in _AUTH_CLUSTER_BY_NAME:
        return _AUTH_CLUSTER_BY_NAME[root]
    return [author_name, clean_a] if author_name else []
