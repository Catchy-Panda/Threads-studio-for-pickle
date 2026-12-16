import hashlib
import json
import os
import re
import sqlite3
import uuid
from datetime import datetime, timezone, timedelta
from flask import Flask, jsonify, request, send_from_directory

app = Flask(__name__)
# Korean text in the answers stays as UTF-8 instead of \uXXXX escapes: the page
# reads JSON as UTF-8 either way, and escaping roughly doubles the size of every
# Korean field, which matters for the 64 KB limit on the page's first data.
app.json.ensure_ascii = False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR") or "."
DB_PATH = os.path.join(DATA_DIR, "studio.db")


# 화면 파일 — `flask --app app run` 만으로 http://localhost:5000/ 에서 바로 열리도록
# 같은 폴더의 index.html·logo.png 를 그대로 내려줍니다. (api/* 응답과는 무관합니다.)
@app.get("/")
@app.get("/index.html")
def index_page():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/logo.png")
def logo_file():
    return send_from_directory(BASE_DIR, "logo.png")



# 시간대: 기본은 서버의 로컬 시간대입니다. 특정 지역 기준으로 기록하려면
# 환경 변수 STUDIO_TZ_OFFSET_HOURS 에 시차를 넣으세요(예: 9, -5, 5.5).
def local_tz():
    raw = (os.environ.get("STUDIO_TZ_OFFSET_HOURS") or "").strip()
    if raw:
        try:
            return timezone(timedelta(hours=float(raw)))
        except ValueError:
            pass
    return datetime.now().astimezone().tzinfo


def get_conn():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS reports (id TEXT PRIMARY KEY, title TEXT, url TEXT, edited TEXT, markdown TEXT)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS item_details (id TEXT PRIMARY KEY, body TEXT)"
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS insights_snapshot (
            id INTEGER PRIMARY KEY,
            payload TEXT,
            updated_at TEXT
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS gotchi_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            handle TEXT DEFAULT 'my_handle',
            followers INTEGER DEFAULT 0,
            follower_delta_30d INTEGER DEFAULT 0,
            gender TEXT DEFAULT 'female',
            equipped_char TEXT DEFAULT 'ceo_f',
            equipped_room TEXT DEFAULT 'room_matcha',
            equipped_items TEXT DEFAULT '["item_lamp","item_bamboo"]',
            owned_items TEXT DEFAULT '["room_matcha","item_lamp","item_bamboo"]',
            owned_specials TEXT DEFAULT '[]',
            earned_posts INTEGER DEFAULT 0,
            spent_points INTEGER DEFAULT 0,
            hunger INTEGER DEFAULT 82,
            mood INTEGER DEFAULT 88,
            clean INTEGER DEFAULT 90,
            follower_history TEXT DEFAULT '[]'
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS gotchi_friends (
            handle TEXT PRIMARY KEY,
            nickname TEXT,
            note TEXT DEFAULT '',
            created_at TEXT
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS gotchi_gifts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            to_handle TEXT,
            item_id TEXT,
            item_name TEXT,
            cost INTEGER,
            message TEXT,
            created_at TEXT
        )"""
    )
    try:
        conn.execute("ALTER TABLE gotchi_state ADD COLUMN item_layout TEXT DEFAULT '{}'")
    except Exception:
        pass
    conn.execute("INSERT OR IGNORE INTO gotchi_state (id) VALUES (1)")
    # ---- 📌 스크랩: 타깃 DB와 스크랩 글은 api/load 를 키우지 않도록 따로 둡니다.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS scrap_targets (
            id TEXT PRIMARY KEY,
            handle TEXT NOT NULL,
            nickname TEXT DEFAULT '',
            category TEXT DEFAULT '',
            memo TEXT DEFAULT '',
            days TEXT DEFAULT '[0,1,2,3,4,5,6]',
            time TEXT DEFAULT '08:30',
            enabled INTEGER DEFAULT 1,
            created_at TEXT,
            updated_at TEXT
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS scrap_posts (
            id TEXT PRIMARY KEY,
            target_handle TEXT DEFAULT '',
            shortcode TEXT DEFAULT '',
            url TEXT DEFAULT '',
            text TEXT DEFAULT '',
            posted_at TEXT DEFAULT '',
            collected_at TEXT DEFAULT '',
            likes INTEGER,
            replies INTEGER,
            reposts INTEGER,
            tag TEXT DEFAULT 'none',
            weekly_included INTEGER DEFAULT 1,
            nickname TEXT DEFAULT '',
            category TEXT DEFAULT '',
            created_at TEXT,
            updated_at TEXT
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS scrap_settings (
            k TEXT PRIMARY KEY,
            v TEXT NOT NULL
        )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS scrap_posts_handle ON scrap_posts (target_handle)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS scrap_posts_collected ON scrap_posts (collected_at)"
    )
    conn.execute(
        "INSERT OR IGNORE INTO scrap_settings (k, v) VALUES ('weekly_auto_include', '1')"
    )
    conn.execute(
        "INSERT OR IGNORE INTO scrap_settings (k, v) VALUES ('categories', ?)",
        (json.dumps(SCRAP_DEFAULT_CATEGORIES, ensure_ascii=False),),
    )
    # ---- 🛡️ 댓글 가드: 목업 확정안의 DB. api/load 64KB 한도와 분리합니다.
    conn.execute(
        """CREATE TABLE IF NOT EXISTS guard_items (
            id TEXT PRIMARY KEY,
            handle TEXT NOT NULL,
            nick TEXT DEFAULT '',
            post_title TEXT DEFAULT '',
            post_date TEXT DEFAULT '',
            post_url TEXT DEFAULT '',
            comment TEXT DEFAULT '',
            category TEXT DEFAULT 'other',
            reason TEXT DEFAULT '스팸 의심',
            rel TEXT DEFAULT '',
            comment_time TEXT DEFAULT '',
            status TEXT DEFAULT 'pending',
            memo TEXT DEFAULT '',
            created_at TEXT,
            updated_at TEXT,
            decided_at TEXT DEFAULT ''
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS guard_rules (
            k TEXT PRIMARY KEY,
            v TEXT NOT NULL
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS guard_keywords (
            word TEXT PRIMARY KEY,
            created_at TEXT
        )"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS guard_whitelist (
            handle TEXT PRIMARY KEY,
            nick TEXT DEFAULT '',
            created_at TEXT
        )"""
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS guard_items_status ON guard_items (status, created_at)"
    )
    # 기본 규칙·감지 키워드는 맨 처음 한 번만 세팅합니다 (지운 키워드가 되살아나지 않게).
    if not conn.execute("SELECT 1 FROM guard_rules WHERE k = 'seeded'").fetchone():
        seeded_at = guard_now()
        for gk, gv in GUARD_DEFAULT_RULES.items():
            conn.execute(
                "INSERT OR REPLACE INTO guard_rules (k, v) VALUES (?, ?)", (gk, str(gv))
            )
        for gw in GUARD_DEFAULT_KEYWORDS:
            conn.execute(
                "INSERT OR IGNORE INTO guard_keywords (word, created_at) VALUES (?, ?)",
                (gw, seeded_at),
            )
        conn.execute("INSERT OR REPLACE INTO guard_rules (k, v) VALUES ('seeded', '1')")
        conn.commit()
    return conn


GOTCHI_CHARS = [
    {"id": "egg", "name": "판다 알", "req": 0, "gender": "all"},
    {"id": "baby", "name": "아기 판다", "req": 1000, "gender": "all"},
    {"id": "teen_m", "name": "청소년 판다 ♂", "req": 2000, "gender": "male"},
    {"id": "teen_f", "name": "청소년 판다 ♀", "req": 2000, "gender": "female"},
    {"id": "univ_m", "name": "대학생 판다 ♂", "req": 3000, "gender": "male"},
    {"id": "univ_f", "name": "대학생 판다 ♀", "req": 3000, "gender": "female"},
    {"id": "worker_m", "name": "직장인 판다 ♂", "req": 4000, "gender": "male"},
    {"id": "worker_f", "name": "직장인 판다 ♀", "req": 4000, "gender": "female"},
    {"id": "ceo_m", "name": "CEO 판다 ♂", "req": 5000, "gender": "male"},
    {"id": "ceo_f", "name": "CEO 판다 ♀", "req": 5000, "gender": "female"},
    {"id": "cat", "name": "미니 고양이", "req": 0, "gender": "special"},
    {"id": "hamster", "name": "미니 햄스터", "req": 0, "gender": "special"},
]

SCRAP_DEFAULT_CATEGORIES = [
    "AI·자동화",
    "디자인·UI",
    "브랜딩·마케팅",
    "생산성·루틴",
    "글쓰기·기록",
]
SCRAP_TAGS = ("none", "must", "try")

GOTCHI_SHOP = [
    {"id": "room_matcha", "name": "햇살 세이지 룸", "type": "room", "cost": 0, "desc": "따뜻한 크림 우드 기본 방"},
    {"id": "room_starry", "name": "별빛 다락방", "type": "room", "cost": 8, "desc": "야경과 네온이 반짝이는 다락방"},
    {"id": "item_lamp", "name": "스탠드 램프", "type": "prop", "cost": 3, "desc": "은은한 도트 무드 조명"},
    {"id": "item_bamboo", "name": "대나무 화분", "type": "prop", "cost": 3, "desc": "판다가 좋아하는 싱그러운 화분"},
    {"id": "item_neon", "name": "네온 하트 사인", "type": "prop", "cost": 5, "desc": "벽을 꾸며주는 감성 네온"},
    {"id": "item_cushion", "name": "세이지 폭신 쿠션", "type": "prop", "cost": 4, "desc": "포근한 도트 좌식 쿠션"},
]


def build_gotchi_payload(conn, items):
    my_post_cnt = sum(1 for x in items if x.get("type") == "내 글")
    row = conn.execute(
        "SELECT handle, followers, follower_delta_30d, gender, equipped_char, equipped_room, equipped_items, owned_items, owned_specials, earned_posts, spent_points, hunger, mood, clean, follower_history, item_layout FROM gotchi_state WHERE id = 1"
    ).fetchone()
    earned = max(row[9] or 0, my_post_cnt)
    if earned != (row[9] or 0):
        conn.execute("UPDATE gotchi_state SET earned_posts = ? WHERE id = 1", (earned,))
        conn.commit()
    spent = row[10] or 0
    points = max(0, earned - spent)
    friends = [
        {"handle": r[0], "nickname": r[1], "note": r[2], "created_at": r[3]}
        for r in conn.execute("SELECT handle, nickname, note, created_at FROM gotchi_friends ORDER BY created_at DESC").fetchall()
    ]
    gifts = [
        {"id": r[0], "to_handle": r[1], "item_id": r[2], "item_name": r[3], "cost": r[4], "message": r[5], "created_at": r[6]}
        for r in conn.execute("SELECT id, to_handle, item_id, item_name, cost, message, created_at FROM gotchi_gifts ORDER BY id DESC LIMIT 20").fetchall()
    ]
    return {
        "handle": row[0],
        "followers": row[1],
        "follower_delta_30d": row[2],
        "gender": row[3],
        "equipped_char": row[4],
        "equipped_room": row[5],
        "equipped_items": json.loads(row[6] or "[]"),
        "owned_items": json.loads(row[7] or "[]"),
        "owned_specials": json.loads(row[8] or "[]"),
        "earned_posts": earned,
        "spent_points": spent,
        "points": points,
        "hunger": row[11],
        "mood": row[12],
        "clean": row[13],
        "follower_history": json.loads(row[14] or "[]"),
        "item_layout": json.loads(row[15] or "{}"),
        "chars": GOTCHI_CHARS,
        "shop": GOTCHI_SHOP,
        "friends": friends,
        "gifts": gifts,
    }


def read_cache():
    conn = get_conn()
    try:
        cur = conn.execute(
            "SELECT k, v FROM kv WHERE k IN ('items', 'reports', 'suggested_drafts', 'synced_date')"
        )
        rows = dict(cur.fetchall())
    finally:
        conn.close()
    items = json.loads(rows["items"]) if "items" in rows else []
    reports = json.loads(rows["reports"]) if "reports" in rows else []
    suggested_drafts = (
        json.loads(rows["suggested_drafts"]) if "suggested_drafts" in rows else []
    )
    synced_date = rows.get("synced_date") or ""
    return items, reports, suggested_drafts, synced_date


def read_insights():
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT payload, updated_at FROM insights_snapshot WHERE id = 1"
        ).fetchone()
    finally:
        conn.close()
    if not row or not row[0]:
        return None
    try:
        return {"data": json.loads(row[0]), "updated_at": row[1] or ""}
    except Exception:
        return None


def build_stats(items):
    saves = sum(1 for x in items if x.get("type") == "저장")
    reposts = sum(1 for x in items if x.get("type") == "리포스트")
    my_items = [x for x in items if x.get("type") == "내 글"]
    my_posts = len(my_items)
    my_likes = sum(int(x.get("likes") or 0) for x in my_items)
    my_reposts = sum(int(x.get("reposts") or 0) for x in my_items)
    topic_counts = {}
    for x in items:
        for t in x.get("topics") or []:
            topic_counts[t] = topic_counts.get(t, 0) + 1
    top5 = sorted(
        items,
        key=lambda x: (x.get("likes") or 0) + (x.get("reposts") or 0),
        reverse=True,
    )[:5]
    return {
        "total": len(items),
        "saves": saves,
        "reposts": reposts,
        "my_posts": my_posts,
        "my_likes": my_likes,
        "my_reposts": my_reposts,
        "topic_counts": topic_counts,
        "top5": top5,
    }


POST_SHORTCODE_RE = re.compile(r"/post/([A-Za-z0-9_-]+)")


def post_shortcode(*candidates):
    """Extract the Threads post shortcode from a link, or fall back to a bare id."""
    for value in candidates:
        if not value:
            continue
        m = POST_SHORTCODE_RE.search(str(value))
        if m:
            return m.group(1).strip("/")
    for value in candidates:
        if value and re.fullmatch(r"[A-Za-z0-9_-]{5,}", str(value).strip()):
            return str(value).strip()
    return ""


def norm_text(value):
    return re.sub(r"\s+", "", (value or "")).lower()


def text_prefix_match(field, prefix):
    """True when the field and the insight text start the same way."""
    f = norm_text(field)
    if not f or not prefix:
        return False
    n = min(len(f), len(prefix))
    return n >= 8 and f[:n] == prefix[:n]


def sync_item_stats_from_insights(payload):
    """Copy likes/reposts of the insight posts onto the matching '내 글' items.

    Matching order: post shortcode in the item link (or item id), then the first
    characters of the post text against the item's text fields. Only likes and
    reposts are touched; memo, bookmarks, archive, topics and everything else on
    the item stay as they were.
    """
    posts = payload.get("posts") if isinstance(payload, dict) else None
    if not isinstance(posts, list) or not posts:
        return {"matched": 0, "updated": 0, "changes": []}
    tz = local_tz()
    synced_at = datetime.now(tz).strftime("%Y-%m-%d %H:%M")
    conn = get_conn()
    try:
        row = conn.execute("SELECT v FROM kv WHERE k = ?", ("items",)).fetchone()
        items = json.loads(row[0]) if row and row[0] else []
        if not items:
            return {"matched": 0, "updated": 0, "changes": []}
        bodies = {}
        for r in conn.execute("SELECT id, body FROM item_details").fetchall():
            if r[0] and r[1]:
                bodies[r[0]] = r[1]
        by_shortcode = {}
        for it in items:
            sc = post_shortcode(it.get("link")) or post_shortcode(it.get("id"))
            if sc:
                by_shortcode.setdefault(sc, it)
        matched = 0
        changes = []
        for po in posts:
            if not isinstance(po, dict):
                continue
            likes = po.get("likes")
            reposts = po.get("reposts")
            if not isinstance(likes, (int, float)) and not isinstance(reposts, (int, float)):
                continue
            sc = post_shortcode(po.get("link"), po.get("url"), po.get("id"))
            target = by_shortcode.get(sc) if sc else None
            if target is None:
                prefix = norm_text(po.get("text"))[:20]
                if len(prefix) >= 8:
                    for it in items:
                        if it.get("type") != "내 글":
                            continue
                        fields = [it.get("content"), it.get("title"), bodies.get(it.get("id") or "")]
                        if any(text_prefix_match(f, prefix) for f in fields if f):
                            target = it
                            break
            if target is None or target.get("type") != "내 글":
                continue
            matched += 1
            before = (target.get("likes"), target.get("reposts"))
            if isinstance(likes, (int, float)):
                target["likes"] = int(likes)
            if isinstance(reposts, (int, float)):
                target["reposts"] = int(reposts)
            after = (target.get("likes"), target.get("reposts"))
            if after != before:
                target["stats_synced_at"] = synced_at
                changes.append(
                    {
                        "id": target.get("id"),
                        "title": (target.get("title") or "")[:60],
                        "likes_before": before[0],
                        "likes_after": after[0],
                        "reposts_before": before[1],
                        "reposts_after": after[1],
                    }
                )
        if changes:
            conn.execute(
                "INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)",
                ("items", json.dumps(items, ensure_ascii=False)),
            )
            conn.commit()
        return {"matched": matched, "updated": len(changes), "changes": changes}
    finally:
        conn.close()


# /api/load holds the page's first screen only: the app hands it to the page as
# window.initialData, and anything over 64 KB keeps that hand-over from happening.
# The rest of the list comes from /api/items in pages once the page is open.
LOAD_ITEM_LIMIT = 30
ITEMS_PAGE_MAX = 150


@app.get("/api/load")
def load():
    """Bootstrap answer for the page (must stay well under 64 KB).

    Only the first screen is here: recent items, the stats built from the whole
    list, insights, reports, drafts, the gotchi payload and the sync date.
    The page fetches every item with /api/items?offset=&limit= and rebuilds the
    '내 글' list from those items, so nothing it showed before is lost.
    """
    items, reports, suggested_drafts, synced_date = read_cache()
    conn = get_conn()
    try:
        gotchi = build_gotchi_payload(conn, items)
        guard = guard_summary(conn)
    finally:
        conn.close()
    total = len(items)
    return jsonify(
        ok=True,
        items=items[:LOAD_ITEM_LIMIT],
        has_more=total > LOAD_ITEM_LIMIT,
        total_items=total,
        item_limit=LOAD_ITEM_LIMIT,
        my_posts=[],
        stats=build_stats(items),
        reports=reports,
        suggested_drafts=suggested_drafts,
        synced_date=synced_date,
        gotchi=gotchi,
        insights=read_insights(),
        guard=guard,
    )


@app.post("/api/upsert_insights")
def upsert_insights():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(ok=False, error="invalid_payload"), 400
    payload = body.get("insights") if isinstance(body.get("insights"), dict) else body
    if not isinstance(payload, dict) or not payload:
        return jsonify(ok=False, error="empty_payload"), 400
    tz = local_tz()
    updated_at = datetime.now(tz).strftime("%Y-%m-%d %H:%M")
    conn = get_conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO insights_snapshot (id, payload, updated_at) VALUES (1, ?, ?)",
            (json.dumps(payload, ensure_ascii=False), updated_at),
        )
        conn.commit()
    finally:
        conn.close()
    stats = sync_item_stats_from_insights(payload)
    items, _, _, _ = read_cache()
    return jsonify(
        ok=True,
        updated_at=updated_at,
        posts=len(payload.get("posts") or []),
        daily=len(payload.get("daily_views") or []),
        total_items=len(items),
        items_matched=stats["matched"],
        items_updated=stats["updated"],
        item_changes=stats["changes"],
    )


@app.post("/api/sync_item_stats")
def sync_item_stats():
    """Re-run the stats sync from the insights snapshot last saved."""
    snapshot = read_insights()
    if not snapshot:
        return jsonify(ok=False, error="no_insights_snapshot"), 400
    stats = sync_item_stats_from_insights(snapshot["data"])
    return jsonify(
        ok=True,
        insights_updated_at=snapshot.get("updated_at", ""),
        items_matched=stats["matched"],
        items_updated=stats["updated"],
        item_changes=stats["changes"],
    )


@app.get("/api/items")
def get_all_items():
    """One page of the item list, newest first.

    The whole list is close to 270 KB today and a single answer may not pass
    192 KB, so it comes in pages: offset (default 0) and limit (default/max 150,
    about 90 KB). has_more/next_offset tell the page whether to ask again.
    """
    items, _, _, synced_date = read_cache()
    total = len(items)
    try:
        offset = int(request.args.get("offset") or 0)
    except (TypeError, ValueError):
        offset = 0
    try:
        limit = int(request.args.get("limit") or ITEMS_PAGE_MAX)
    except (TypeError, ValueError):
        limit = ITEMS_PAGE_MAX
    offset = max(0, min(offset, total))
    limit = max(1, min(limit, ITEMS_PAGE_MAX))
    page = items[offset : offset + limit]
    next_offset = offset + len(page)
    return jsonify(
        ok=True,
        items=page,
        total=total,
        offset=offset,
        limit=limit,
        count=len(page),
        has_more=next_offset < total,
        next_offset=next_offset if next_offset < total else None,
        synced_date=synced_date,
    )


@app.get("/api/links")
def get_links():
    items, _, _, synced_date = read_cache()
    slim = [
        {
            "id": it.get("id"),
            "link": it.get("link"),
            "type": it.get("type"),
            "posted": it.get("posted"),
        }
        for it in items
    ]
    return jsonify(ok=True, total=len(slim), links=slim)


@app.get("/api/report")
def get_report():
    page_id = (request.args.get("id") or "").strip()
    if not page_id:
        return jsonify(ok=False, error="invalid_id"), 400

    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, title, edited, markdown FROM reports WHERE id = ?",
            (page_id,),
        ).fetchone()
    finally:
        conn.close()

    if not row or not row[3]:
        return jsonify(ok=False, error="not_found"), 404

    return jsonify(
        ok=True,
        report={
            "id": row[0],
            "title": row[1],
            "url": "",
            "edited": row[2],
            "markdown": row[3],
        },
    )


@app.post("/api/upsert_items")
def upsert_items():
    body = request.get_json(silent=True) or {}
    new_items = body.get("items") or []
    conn = get_conn()
    try:
        row = conn.execute("SELECT v FROM kv WHERE k = ?", ("items",)).fetchone()
        existing = json.loads(row[0]) if row and row[0] else []
        by_key = {}
        for it in existing:
            key = (it.get("link") or it.get("id") or "").strip()
            if key:
                by_key[key] = it
        added = 0
        for it in new_items:
            key = (it.get("link") or it.get("id") or "").strip()
            if not key:
                continue
            if key not in by_key:
                added += 1
            by_key[key] = {**by_key.get(key, {}), **it}
        merged = list(by_key.values())
        merged.sort(
            key=lambda x: (x.get("posted") or "", x.get("likes") or 0), reverse=True
        )
        tz = local_tz()
        synced_date = datetime.now(tz).strftime("%Y-%m-%d %H:%M")
        conn.execute(
            "INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)",
            ("items", json.dumps(merged, ensure_ascii=False)),
        )
        conn.execute(
            "INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)",
            ("synced_date", synced_date),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify(ok=True, added=added, total=len(merged), synced_date=synced_date)


@app.post("/api/upsert_report")
def upsert_report():
    body = request.get_json(silent=True) or {}
    rid = (body.get("id") or "").strip()
    title = (body.get("title") or "주간 보고").strip()
    edited = (body.get("edited") or "").strip()
    markdown = body.get("markdown") or ""
    if not rid or not markdown:
        return jsonify(ok=False, error="missing_id_or_markdown"), 400
    conn = get_conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO reports (id, title, url, edited, markdown) VALUES (?, ?, ?, ?, ?)",
            (rid, title, "", edited, markdown),
        )
        row = conn.execute("SELECT v FROM kv WHERE k = ?", ("reports",)).fetchone()
        rlist = json.loads(row[0]) if row and row[0] else []
        rlist = [r for r in rlist if r.get("id") != rid]
        rlist.insert(0, {"id": rid, "title": title, "edited": edited})
        conn.execute(
            "INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)",
            ("reports", json.dumps(rlist, ensure_ascii=False)),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify(ok=True, id=rid, title=title)


@app.post("/api/upsert_drafts")
def upsert_drafts():
    body = request.get_json(silent=True) or {}
    new_drafts = body.get("drafts") or []
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT v FROM kv WHERE k = ?", ("suggested_drafts",)
        ).fetchone()
        existing = json.loads(row[0]) if row and row[0] else []
        by_id = {}
        order = []
        for d in existing:
            did = (d.get("id") or "").strip()
            if did:
                by_id[did] = d
                order.append(did)
        added = 0
        for d in reversed(new_drafts):
            did = (d.get("id") or "").strip()
            if not did:
                continue
            if did not in by_id:
                added += 1
                order.insert(0, did)
            by_id[did] = {**by_id.get(did, {}), **d}
        merged = [by_id[did] for did in order if did in by_id]
        conn.execute(
            "INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)",
            ("suggested_drafts", json.dumps(merged, ensure_ascii=False)),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify(ok=True, added=added, total=len(merged))


@app.post("/api/delete_draft")
def delete_draft():
    body = request.get_json(silent=True) or {}
    did = (body.get("id") or "").strip()
    if not did:
        return jsonify(ok=False, error="missing_id"), 400
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT v FROM kv WHERE k = ?", ("suggested_drafts",)
        ).fetchone()
        existing = json.loads(row[0]) if row and row[0] else []
        filtered = [d for d in existing if (d.get("id") or "").strip() != did]
        conn.execute(
            "INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)",
            ("suggested_drafts", json.dumps(filtered, ensure_ascii=False)),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify(ok=True, id=did, total=len(filtered))


@app.get("/api/item_detail")
def get_item_detail():
    item_id = (request.args.get("id") or "").strip()
    if not item_id:
        return jsonify(ok=False, error="missing_id"), 400
    conn = get_conn()
    try:
        row = conn.execute("SELECT v FROM kv WHERE k = ?", ("items",)).fetchone()
        if row and row[0]:
            for it in json.loads(row[0]):
                if it.get("id") == item_id and it.get("content"):
                    return jsonify(ok=True, body=it["content"])
        cached = conn.execute(
            "SELECT body FROM item_details WHERE id = ?", (item_id,)
        ).fetchone()
        if cached and cached[0]:
            return jsonify(ok=True, body=cached[0])
    finally:
        conn.close()
    return jsonify(ok=True, body="")


def _gotchi_response():
    items, _, _, _ = read_cache()
    conn = get_conn()
    try:
        g = build_gotchi_payload(conn, items)
    finally:
        conn.close()
    return jsonify(ok=True, gotchi=g)


@app.post("/api/gotchi/action")
def gotchi_action():
    body = request.get_json(silent=True) or {}
    act = body.get("action") or ""
    conn = get_conn()
    try:
        row = conn.execute("SELECT hunger, mood, clean FROM gotchi_state WHERE id = 1").fetchone()
        h, m, c = row[0], row[1], row[2]
        if act == "feed":
            h = min(100, h + 15)
            m = min(100, m + 5)
        elif act == "play":
            m = min(100, m + 15)
            h = max(0, h - 5)
        elif act == "sing":
            m = min(100, m + 12)
        elif act == "clean":
            c = min(100, c + 20)
            m = min(100, m + 5)
        conn.execute("UPDATE gotchi_state SET hunger = ?, mood = ?, clean = ? WHERE id = 1", (h, m, c))
        conn.commit()
    finally:
        conn.close()
    return _gotchi_response()


@app.post("/api/gotchi/gender")
def gotchi_gender():
    body = request.get_json(silent=True) or {}
    g = "male" if body.get("gender") == "male" else "female"
    conn = get_conn()
    try:
        cur_char = conn.execute("SELECT equipped_char FROM gotchi_state WHERE id = 1").fetchone()[0]
        if cur_char.endswith("_m") and g == "female":
            cur_char = cur_char[:-2] + "_f"
        elif cur_char.endswith("_f") and g == "male":
            cur_char = cur_char[:-2] + "_m"
        conn.execute("UPDATE gotchi_state SET gender = ?, equipped_char = ? WHERE id = 1", (g, cur_char))
        conn.commit()
    finally:
        conn.close()
    return _gotchi_response()


@app.post("/api/gotchi/equip")
def gotchi_equip():
    body = request.get_json(silent=True) or {}
    cid = (body.get("char_id") or "").strip()
    valid = {c["id"]: c for c in GOTCHI_CHARS}
    if cid not in valid:
        return jsonify(ok=False, error="invalid_char"), 400
    items, _, _, _ = read_cache()
    conn = get_conn()
    try:
        g = build_gotchi_payload(conn, items)
        cinfo = valid[cid]
        if cinfo["gender"] == "special":
            if cid not in g["owned_specials"]:
                return jsonify(ok=False, error="not_owned"), 400
        elif g["followers"] < cinfo["req"]:
            return jsonify(ok=False, error="locked_followers"), 400
        conn.execute("UPDATE gotchi_state SET equipped_char = ? WHERE id = 1", (cid,))
        conn.commit()
    finally:
        conn.close()
    return _gotchi_response()


@app.post("/api/gotchi/gacha")
def gotchi_gacha():
    cost = 3
    items, _, _, _ = read_cache()
    conn = get_conn()
    try:
        g = build_gotchi_payload(conn, items)
        if g["points"] < cost:
            return jsonify(ok=False, error="not_enough_points"), 400
        pool = ["cat", "hamster"]
        unowned = [x for x in pool if x not in g["owned_specials"]]
        picked = unowned[0] if unowned else pool[g["spent_points"] % len(pool)]
        owned_sp = list(dict.fromkeys(g["owned_specials"] + [picked]))
        conn.execute(
            "UPDATE gotchi_state SET spent_points = spent_points + ?, owned_specials = ?, equipped_char = ? WHERE id = 1",
            (cost, json.dumps(owned_sp), picked),
        )
        conn.commit()
    finally:
        conn.close()
    return jsonify(ok=True, picked=picked, gotchi=_gotchi_response().get_json()["gotchi"])


@app.post("/api/gotchi/buy")
def gotchi_buy():
    body = request.get_json(silent=True) or {}
    iid = (body.get("item_id") or "").strip()
    shop_map = {s["id"]: s for s in GOTCHI_SHOP}
    if iid not in shop_map:
        return jsonify(ok=False, error="invalid_item"), 400
    item = shop_map[iid]
    items, _, _, _ = read_cache()
    conn = get_conn()
    try:
        g = build_gotchi_payload(conn, items)
        owned = g["owned_items"]
        if iid in owned:
            return jsonify(ok=False, error="already_owned"), 400
        if g["points"] < item["cost"]:
            return jsonify(ok=False, error="not_enough_points"), 400
        owned.append(iid)
        eq_room = iid if item["type"] == "room" else g["equipped_room"]
        eq_items = g["equipped_items"]
        if item["type"] == "prop" and iid not in eq_items:
            eq_items.append(iid)
        conn.execute(
            "UPDATE gotchi_state SET spent_points = spent_points + ?, owned_items = ?, equipped_room = ?, equipped_items = ? WHERE id = 1",
            (item["cost"], json.dumps(owned), eq_room, json.dumps(eq_items)),
        )
        conn.commit()
    finally:
        conn.close()
    return _gotchi_response()


@app.post("/api/gotchi/toggle")
def gotchi_toggle():
    body = request.get_json(silent=True) or {}
    iid = (body.get("item_id") or "").strip()
    shop_map = {s["id"]: s for s in GOTCHI_SHOP}
    if iid not in shop_map:
        return jsonify(ok=False, error="invalid_item"), 400
    item = shop_map[iid]
    items, _, _, _ = read_cache()
    conn = get_conn()
    try:
        g = build_gotchi_payload(conn, items)
        if iid not in g["owned_items"]:
            return jsonify(ok=False, error="not_owned"), 400
        if item["type"] == "room":
            conn.execute("UPDATE gotchi_state SET equipped_room = ? WHERE id = 1", (iid,))
        else:
            eq = list(g["equipped_items"])
            if iid in eq:
                eq.remove(iid)
            else:
                eq.append(iid)
            conn.execute("UPDATE gotchi_state SET equipped_items = ? WHERE id = 1", (json.dumps(eq),))
        conn.commit()
    finally:
        conn.close()
    return _gotchi_response()


@app.post("/api/gotchi/friend")
def gotchi_friend():
    body = request.get_json(silent=True) or {}
    handle = (body.get("handle") or "").strip().lstrip("@")
    nickname = (body.get("nickname") or handle).strip()
    note = (body.get("note") or "").strip()
    if not handle:
        return jsonify(ok=False, error="missing_handle"), 400
    tz = local_tz()
    now = datetime.now(tz).strftime("%Y-%m-%d %H:%M")
    conn = get_conn()
    try:
        conn.execute(
            "INSERT OR REPLACE INTO gotchi_friends (handle, nickname, note, created_at) VALUES (?, ?, ?, ?)",
            (handle, nickname, note, now),
        )
        conn.commit()
    finally:
        conn.close()
    return _gotchi_response()


@app.post("/api/gotchi/gift")
def gotchi_gift():
    body = request.get_json(silent=True) or {}
    to_handle = (body.get("to_handle") or "").strip().lstrip("@")
    iid = (body.get("item_id") or "").strip()
    msg = (body.get("message") or "스레드 활동 응원 선물!").strip()
    shop_map = {s["id"]: s for s in GOTCHI_SHOP if s["cost"] > 0}
    if not to_handle or iid not in shop_map:
        return jsonify(ok=False, error="invalid_gift"), 400
    item = shop_map[iid]
    items, _, _, _ = read_cache()
    conn = get_conn()
    try:
        g = build_gotchi_payload(conn, items)
        if g["points"] < item["cost"]:
            return jsonify(ok=False, error="not_enough_points"), 400
        tz = local_tz()
        now = datetime.now(tz).strftime("%Y-%m-%d %H:%M")
        conn.execute(
            "UPDATE gotchi_state SET spent_points = spent_points + ? WHERE id = 1",
            (item["cost"],),
        )
        conn.execute(
            "INSERT INTO gotchi_gifts (to_handle, item_id, item_name, cost, message, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (to_handle, iid, item["name"], item["cost"], msg, now),
        )
        conn.commit()
    finally:
        conn.close()
    return _gotchi_response()


@app.post("/api/gotchi/layout")
def gotchi_layout():
    body = request.get_json(silent=True) or {}
    layout = body.get("layout")
    if not isinstance(layout, dict):
        return jsonify(ok=False, error="invalid_layout"), 400
    conn = get_conn()
    try:
        conn.execute(
            "UPDATE gotchi_state SET item_layout = ? WHERE id = 1",
            (json.dumps(layout, ensure_ascii=False),),
        )
        conn.commit()
    finally:
        conn.close()
    return _gotchi_response()


# =====================================================================
# 📌 스크랩 — 타깃 DB / 스크랩 글 / 주간보고 연동
# ---------------------------------------------------------------------
# api/load(첫 화면 64KB 한도)와는 완전히 분리된 저장소를 씁니다.
#   · scrap_targets : 수집 타깃(계정) — 시간·요일·카테고리·메모
#   · scrap_posts   : 스크랩한 글 — 타깃을 지워도 글은 남습니다(별도 표)
#   · scrap_settings: 주간보고 자동 반영 스위치 · 카테고리 사전
# =====================================================================


def scrap_now():
    tz = local_tz()
    return datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")


def scrap_norm_handle(raw):
    """@아이디 · 스레드 링크 · 그냥 아이디를 모두 아이디 하나로 맞춥니다."""
    v = str(raw or "").strip()
    if not v:
        return ""
    m = re.search(r"@([A-Za-z0-9._]{2,30})", v)
    if m:
        return m.group(1)
    m = re.search(r"threads\.(?:net|com)/@?([A-Za-z0-9._]{2,30})", v, re.IGNORECASE)
    if m:
        return m.group(1)
    plain = v.lstrip("@").strip("/")
    if re.fullmatch(r"[A-Za-z0-9._]{2,30}", plain):
        return plain
    return ""


def scrap_norm_days(raw):
    out = set()
    if isinstance(raw, (list, tuple)):
        for v in raw:
            try:
                d = int(v)
            except (TypeError, ValueError):
                continue
            if 0 <= d <= 6:
                out.add(d)
    return sorted(out)


def scrap_norm_time(raw):
    m = re.match(r"^(\d{1,2}):(\d{1,2})$", str(raw or "").strip())
    if not m:
        return "08:30"
    h, mi = int(m.group(1)), int(m.group(2))
    if not (0 <= h <= 23 and 0 <= mi <= 59):
        return "08:30"
    return f"{h:02d}:{mi:02d}"


def scrap_settings_dict(conn):
    rows = dict(conn.execute("SELECT k, v FROM scrap_settings").fetchall())
    weekly = rows.get("weekly_auto_include", "1") != "0"
    cats = []
    try:
        raw = json.loads(rows.get("categories") or "[]")
        if isinstance(raw, list):
            for c in raw:
                c = str(c or "").strip()
                if c and c not in cats:
                    cats.append(c[:20])
    except Exception:
        cats = []
    if not cats:
        cats = list(SCRAP_DEFAULT_CATEGORIES)
    return {"weekly_auto_include": weekly, "categories": cats}


def scrap_target_row(row):
    try:
        days = json.loads(row[5] or "[]")
        if not isinstance(days, list):
            days = []
    except Exception:
        days = []
    return {
        "id": row[0],
        "handle": row[1] or "",
        "nickname": row[2] or "",
        "category": row[3] or "",
        "memo": row[4] or "",
        "days": scrap_norm_days(days),
        "time": scrap_norm_time(row[6]),
        "enabled": bool(row[7]),
        "created_at": row[8] or "",
        "updated_at": row[9] or "",
    }


SCRAP_TARGET_COLS = (
    "id, handle, nickname, category, memo, days, time, enabled, created_at, updated_at"
)


def scrap_targets_all(conn):
    rows = conn.execute(
        f"SELECT {SCRAP_TARGET_COLS} FROM scrap_targets ORDER BY created_at ASC, rowid ASC"
    ).fetchall()
    return [scrap_target_row(r) for r in rows]


def scrap_category_list(conn, settings=None):
    """설정 카테고리 → 타깃 카테고리 순서로, 중복 없이."""
    settings = settings or scrap_settings_dict(conn)
    out = list(settings.get("categories") or [])
    for (c,) in conn.execute(
        "SELECT DISTINCT category FROM scrap_targets WHERE TRIM(COALESCE(category,'')) <> ''"
    ).fetchall():
        c = str(c or "").strip()[:20]
        if c and c not in out:
            out.append(c)
    return out


SCRAP_POST_SELECT = """
    SELECT p.id, p.target_handle, p.shortcode, p.url, p.text, p.posted_at,
           p.collected_at, p.likes, p.replies, p.reposts, p.tag, p.weekly_included,
           COALESCE(NULLIF(TRIM(t.nickname), ''), p.nickname, '') AS nickname,
           COALESCE(NULLIF(TRIM(t.category), ''), p.category, '') AS category
    FROM scrap_posts p
    LEFT JOIN scrap_targets t ON LOWER(t.handle) = LOWER(p.target_handle)
"""


SCRAP_CAT_EXPR = (
    "COALESCE(NULLIF(TRIM(t.category), ''), NULLIF(TRIM(p.category), ''), '미분류')"
)


def scrap_post_row(row):
    tag = row[10] if row[10] in SCRAP_TAGS else "none"
    return {
        "id": row[0],
        "target_handle": row[1] or "",
        "shortcode": row[2] or "",
        "url": row[3] or "",
        "text": row[4] or "",
        "posted_at": row[5] or "",
        "collected_at": row[6] or "",
        "likes": row[7],
        "replies": row[8],
        "reposts": row[9],
        "tag": tag,
        "weekly_included": bool(row[11]) if row[11] is not None else True,
        "nickname": row[12] or "",
        "category": row[13] or "",
    }


def scrap_filter_sql(q="", handle="all", category="all", tag="all"):
    where, args = [], []
    if handle and handle != "all":
        where.append("LOWER(p.target_handle) = ?")
        args.append(str(handle).lower())
    if category and category != "all":
        if category == "미분류":
            where.append(f"{SCRAP_CAT_EXPR} = '미분류'")
        else:
            where.append(f"{SCRAP_CAT_EXPR} = ?")
            args.append(category)
    if tag and tag != "all":
        if tag == "none":
            where.append("COALESCE(NULLIF(p.tag, ''), 'none') = 'none'")
        elif tag in SCRAP_TAGS:
            where.append("p.tag = ?")
            args.append(tag)
    if q:
        like = "%" + str(q).strip().lower() + "%"
        where.append(
            "("
            "LOWER(COALESCE(p.text, '')) LIKE ? OR "
            "LOWER(COALESCE(p.nickname, '')) LIKE ? OR "
            "LOWER(COALESCE(p.target_handle, '')) LIKE ? OR "
            "LOWER(COALESCE(t.nickname, '')) LIKE ? OR "
            "LOWER(COALESCE(t.memo, '')) LIKE ? OR "
            "LOWER(COALESCE(t.category, '')) LIKE ?"
            ")"
        )
        args.extend([like] * 6)
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    return clause, args


def scrap_counts(conn, category="all", handle="all"):
    """필터 칩 숫자용 집계 — 전역(by_*) + 지금 주제/계정 범위(scope)."""
    by_tag = {"none": 0, "must": 0, "try": 0}
    for t, n in conn.execute(
        "SELECT COALESCE(NULLIF(tag, ''), 'none') AS tg, COUNT(*) FROM scrap_posts GROUP BY tg"
    ).fetchall():
        if t in by_tag:
            by_tag[t] = n
    total = sum(by_tag.values())
    by_cat = {}
    for c, n in conn.execute(
        f"SELECT {SCRAP_CAT_EXPR} AS c, COUNT(*) FROM scrap_posts p "
        "LEFT JOIN scrap_targets t ON LOWER(t.handle) = LOWER(p.target_handle) GROUP BY c"
    ).fetchall():
        by_cat[c or "미분류"] = n
    by_handle = {}
    for h, n in conn.execute(
        "SELECT LOWER(target_handle) AS h, COUNT(*) FROM scrap_posts GROUP BY h"
    ).fetchall():
        by_handle[h or ""] = n
    scoped_where, scoped_args = scrap_filter_sql(category=category, handle="all")
    by_handle_scoped = {}
    for h, n in conn.execute(
        "SELECT LOWER(p.target_handle) AS h, COUNT(*) FROM scrap_posts p "
        "LEFT JOIN scrap_targets t ON LOWER(t.handle) = LOWER(p.target_handle)"
        + scoped_where
        + " GROUP BY h",
        scoped_args,
    ).fetchall():
        by_handle_scoped[h or ""] = n
    scope_clause, scope_args = scrap_filter_sql(category=category, handle=handle)
    scope_all = conn.execute(
        "SELECT COUNT(*) FROM scrap_posts p "
        "LEFT JOIN scrap_targets t ON LOWER(t.handle) = LOWER(p.target_handle)"
        + scope_clause,
        scope_args,
    ).fetchone()[0]
    return {
        "total": total,
        "by_tag": by_tag,
        "by_category": by_cat,
        "by_handle": by_handle,
        "by_handle_scoped": by_handle_scoped,
        "scope_count": scope_all,
    }


def scrap_posts_page(conn, q="", handle="all", category="all", tag="all", page=1, limit=20):
    try:
        page = max(1, int(page))
    except (TypeError, ValueError):
        page = 1
    try:
        limit = max(1, min(int(limit), 80))
    except (TypeError, ValueError):
        limit = 20
    clause, args = scrap_filter_sql(q=q, handle=handle, category=category, tag=tag)
    total = conn.execute(
        "SELECT COUNT(*) FROM scrap_posts p "
        "LEFT JOIN scrap_targets t ON LOWER(t.handle) = LOWER(p.target_handle)" + clause,
        args,
    ).fetchone()[0]
    offset = (page - 1) * limit
    rows = conn.execute(
        SCRAP_POST_SELECT
        + clause
        + " ORDER BY COALESCE(p.collected_at, '') DESC, COALESCE(p.posted_at, '') DESC, p.rowid DESC"
        + " LIMIT ? OFFSET ?",
        args + [limit, offset],
    ).fetchall()
    posts = [scrap_post_row(r) for r in rows]
    return {
        "posts": posts,
        "total": total,
        "page": page,
        "limit": limit,
        "has_more": offset + len(posts) < total,
        "next_page": page + 1 if offset + len(posts) < total else None,
    }


@app.get("/api/scrap/load")
def scrap_load():
    """스크랩 탭 첫 화면: 타깃 전체 + 설정 + 집계 + 스크랩 글 첫 페이지.

    api/load 와 따로 두어 첫 화면(64KB)이 커지지 않게 합니다.
    """
    conn = get_conn()
    try:
        targets = scrap_targets_all(conn)
        settings = scrap_settings_dict(conn)
        categories = scrap_category_list(conn, settings)
        counts = scrap_counts(conn)
        page1 = scrap_posts_page(conn, limit=20)
    finally:
        conn.close()
    return jsonify(
        ok=True,
        targets=targets,
        settings=settings,
        categories=categories,
        counts=counts,
        **page1,
    )


@app.get("/api/scrap/posts")
def scrap_posts_list():
    q = request.args.get("q") or ""
    handle = request.args.get("handle") or "all"
    category = request.args.get("category") or "all"
    tag = request.args.get("tag") or "all"
    page = request.args.get("page") or 1
    limit = request.args.get("limit") or 20
    conn = get_conn()
    try:
        data = scrap_posts_page(
            conn, q=q, handle=handle, category=category, tag=tag, page=page, limit=limit
        )
        counts = scrap_counts(conn, category=category, handle=handle)
        settings = scrap_settings_dict(conn)
        categories = scrap_category_list(conn, settings)
    finally:
        conn.close()
    return jsonify(ok=True, counts=counts, categories=categories, **data)


@app.post("/api/scrap/targets")
def scrap_target_save():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(ok=False, error="invalid_payload"), 400
    tid = str(body.get("id") or "").strip()
    conn = get_conn()
    try:
        now = scrap_now()
        if tid:
            row = conn.execute(
                f"SELECT {SCRAP_TARGET_COLS} FROM scrap_targets WHERE id = ?", (tid,)
            ).fetchone()
            if not row:
                return jsonify(ok=False, error="not_found"), 404
            cur = scrap_target_row(row)
            handle = cur["handle"]
            if "handle" in body and str(body.get("handle") or "").strip():
                handle = scrap_norm_handle(body.get("handle")) or handle
            nickname = body.get("nickname", cur["nickname"])
            category = body.get("category", cur["category"])
            memo = body.get("memo", cur["memo"])
            days = body.get("days", cur["days"])
            time_s = body.get("time", cur["time"])
            enabled = body.get("enabled", cur["enabled"])
            other = conn.execute(
                "SELECT id FROM scrap_targets WHERE LOWER(handle) = LOWER(?) AND id <> ?",
                (handle, tid),
            ).fetchone()
            if other:
                return jsonify(ok=False, error="duplicate_handle", handle=handle), 409
            conn.execute(
                "UPDATE scrap_targets SET handle = ?, nickname = ?, category = ?, memo = ?, "
                "days = ?, time = ?, enabled = ?, updated_at = ? WHERE id = ?",
                (
                    handle,
                    str(nickname or "").strip()[:40],
                    str(category or "").strip()[:20],
                    str(memo or "").strip()[:120],
                    json.dumps(scrap_norm_days(days)),
                    scrap_norm_time(time_s),
                    1 if enabled else 0,
                    now,
                    tid,
                ),
            )
        else:
            handle = scrap_norm_handle(body.get("handle"))
            if not handle:
                return jsonify(ok=False, error="invalid_handle"), 400
            if conn.execute(
                "SELECT id FROM scrap_targets WHERE LOWER(handle) = LOWER(?)", (handle,)
            ).fetchone():
                return jsonify(ok=False, error="duplicate_handle", handle=handle), 409
            tid = uuid.uuid4().hex[:12]
            conn.execute(
                "INSERT INTO scrap_targets "
                f"({SCRAP_TARGET_COLS}) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    tid,
                    handle,
                    str(body.get("nickname") or handle).strip()[:40],
                    str(body.get("category") or "").strip()[:20],
                    str(body.get("memo") or "").strip()[:120],
                    json.dumps(scrap_norm_days(body.get("days", [0, 1, 2, 3, 4, 5, 6]))),
                    scrap_norm_time(body.get("time")),
                    0 if body.get("enabled") is False else 1,
                    now,
                    now,
                ),
            )
        conn.commit()
        row = conn.execute(
            f"SELECT {SCRAP_TARGET_COLS} FROM scrap_targets WHERE id = ?", (tid,)
        ).fetchone()
        target = scrap_target_row(row)
        targets = scrap_targets_all(conn)
        categories = scrap_category_list(conn)
        counts = scrap_counts(conn)
    finally:
        conn.close()
    return jsonify(ok=True, target=target, targets=targets, categories=categories, counts=counts)


@app.delete("/api/scrap/targets/<tid>")
def scrap_target_delete(tid):
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT id, handle FROM scrap_targets WHERE id = ?", (tid,)
        ).fetchone()
        if not row:
            return jsonify(ok=False, error="not_found"), 404
        conn.execute("DELETE FROM scrap_targets WHERE id = ?", (tid,))
        conn.commit()
        targets = scrap_targets_all(conn)
        categories = scrap_category_list(conn)
        counts = scrap_counts(conn)
    finally:
        conn.close()
    return jsonify(ok=True, deleted=row[1], targets=targets, categories=categories, counts=counts)


@app.post("/api/scrap/posts")
def scrap_posts_upsert():
    """외부 수집기/에이전트가 스크랩 글을 한 번에 적재하는 upsert API.

    body: {"posts": [ {target_handle|handle, shortcode|url, text, posted_at,
                       collected_at, likes, replies, reposts, tag?}, ... ]}
    id 는 shortcode(없으면 url) 기준으로 같은 글을 다시 넣으면 갱신됩니다.
    """
    body = request.get_json(silent=True) or {}
    raw = body.get("posts")
    if raw is None and isinstance(body.get("post"), dict):
        raw = [body.get("post")]
    if not isinstance(raw, list) or not raw:
        return jsonify(ok=False, error="no_posts"), 400
    now = scrap_now()
    added = updated = skipped = 0
    conn = get_conn()
    try:
        for po in raw:
            if not isinstance(po, dict):
                skipped += 1
                continue
            handle = scrap_norm_handle(po.get("target_handle") or po.get("handle"))
            url = str(po.get("url") or "").strip()
            shortcode = str(po.get("shortcode") or "").strip()
            if not shortcode and url:
                m = POST_SHORTCODE_RE.search(url)
                if m:
                    shortcode = m.group(1)
            if not shortcode:
                shortcode = str(po.get("id") or "").strip()
            if not shortcode and not url:
                skipped += 1
                continue
            pid = str(po.get("id") or shortcode).strip()
            if not pid:
                skipped += 1
                continue
            if not url and shortcode and handle:
                url = f"https://www.threads.com/@{handle}/post/{shortcode}"
            trow = None
            if handle:
                trow = conn.execute(
                    "SELECT nickname, category FROM scrap_targets WHERE LOWER(handle) = LOWER(?)",
                    (handle,),
                ).fetchone()
            nickname = str(po.get("nickname") or (trow[0] if trow else "") or "").strip()[:40]
            category = str(po.get("category") or (trow[1] if trow else "") or "").strip()[:20]
            tag = po.get("tag") if po.get("tag") in SCRAP_TAGS else None
            exists = conn.execute(
                "SELECT id, tag FROM scrap_posts WHERE id = ? "
                "OR (shortcode <> '' AND shortcode = ? AND LOWER(target_handle) = LOWER(?))",
                (pid, shortcode, handle),
            ).fetchone()
            likes = po.get("likes")
            replies = po.get("replies")
            reposts = po.get("reposts")

            def _num(v):
                try:
                    return int(v)
                except (TypeError, ValueError):
                    return None

            likes, replies, reposts = _num(likes), _num(replies), _num(reposts)
            if exists:
                real_id = exists[0]
                conn.execute(
                    "UPDATE scrap_posts SET target_handle = ?, shortcode = ?, url = ?, text = ?, "
                    "posted_at = ?, likes = COALESCE(?, likes), replies = COALESCE(?, replies), "
                    "reposts = COALESCE(?, reposts), nickname = ?, category = ?, updated_at = ?"
                    + (", tag = ?" if tag else "")
                    + " WHERE id = ?",
                    (
                        handle,
                        shortcode,
                        url,
                        str(po.get("text") or ""),
                        str(po.get("posted_at") or ""),
                        likes,
                        replies,
                        reposts,
                        nickname,
                        category,
                        now,
                    )
                    + ((tag,) if tag else ())
                    + (real_id,),
                )
                if po.get("collected_at"):
                    conn.execute(
                        "UPDATE scrap_posts SET collected_at = ? WHERE id = ?",
                        (str(po.get("collected_at")), real_id),
                    )
                updated += 1
            else:
                conn.execute(
                    "INSERT INTO scrap_posts (id, target_handle, shortcode, url, text, posted_at, "
                    "collected_at, likes, replies, reposts, tag, weekly_included, nickname, category, "
                    "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        pid,
                        handle,
                        shortcode,
                        url,
                        str(po.get("text") or ""),
                        str(po.get("posted_at") or ""),
                        str(po.get("collected_at") or now),
                        likes,
                        replies,
                        reposts,
                        tag or "none",
                        0 if po.get("weekly_included") is False else 1,
                        nickname,
                        category,
                        now,
                        now,
                    ),
                )
                added += 1
        conn.commit()
        total = conn.execute("SELECT COUNT(*) FROM scrap_posts").fetchone()[0]
        counts = scrap_counts(conn)
    finally:
        conn.close()
    return jsonify(ok=True, added=added, updated=updated, skipped=skipped, total=total, counts=counts)


@app.post("/api/scrap/posts/<pid>/tag")
def scrap_post_tag(pid):
    """⭐ 꼭 봐야 할 글 / 💡 해보면 좋은 것 태그 토글 (한 글에 하나)."""
    body = request.get_json(silent=True) or {}
    want = body.get("tag")
    if want not in SCRAP_TAGS:
        return jsonify(ok=False, error="invalid_tag"), 400
    conn = get_conn()
    try:
        row = conn.execute("SELECT tag FROM scrap_posts WHERE id = ?", (pid,)).fetchone()
        if not row:
            return jsonify(ok=False, error="not_found"), 404
        cur = row[0] if row[0] in SCRAP_TAGS else "none"
        if body.get("on") is True:
            new = want
        elif body.get("on") is False:
            new = "none" if cur == want else cur
        else:
            new = "none" if cur == want else want
        conn.execute(
            "UPDATE scrap_posts SET tag = ?, updated_at = ? WHERE id = ?",
            (new, scrap_now(), pid),
        )
        conn.commit()
        counts = scrap_counts(conn)
    finally:
        conn.close()
    return jsonify(ok=True, id=pid, tag=new, counts=counts)


@app.post("/api/scrap/settings")
def scrap_settings_save():
    body = request.get_json(silent=True) or {}
    conn = get_conn()
    try:
        if "weekly_auto_include" in body:
            val = "1" if body.get("weekly_auto_include") else "0"
            conn.execute(
                "INSERT OR REPLACE INTO scrap_settings (k, v) VALUES ('weekly_auto_include', ?)",
                (val,),
            )
        if isinstance(body.get("categories"), list):
            cats = []
            for c in body.get("categories"):
                c = str(c or "").strip()[:20]
                if c and c not in cats:
                    cats.append(c)
            conn.execute(
                "INSERT OR REPLACE INTO scrap_settings (k, v) VALUES ('categories', ?)",
                (json.dumps(cats, ensure_ascii=False),),
            )
        conn.commit()
        settings = scrap_settings_dict(conn)
        categories = scrap_category_list(conn, settings)
    finally:
        conn.close()
    return jsonify(ok=True, settings=settings, categories=categories)


@app.get("/api/scrap/weekly")
def scrap_weekly():
    """📊 주간보고 연동 — ⭐/💡 태그가 붙은 글을 섹션별로."""
    limit = 60
    conn = get_conn()
    try:
        settings = scrap_settings_dict(conn)
        out = {"must": [], "try": []}
        if settings["weekly_auto_include"]:
            for tag in ("must", "try"):
                rows = conn.execute(
                    SCRAP_POST_SELECT
                    + " WHERE p.tag = ? AND COALESCE(p.weekly_included, 1) = 1"
                    + " ORDER BY COALESCE(p.collected_at, '') DESC, COALESCE(p.posted_at, '') DESC"
                    + " LIMIT ?",
                    (tag, limit),
                ).fetchall()
                out[tag] = [scrap_post_row(r) for r in rows]
        counts = scrap_counts(conn)
    finally:
        conn.close()
    return jsonify(
        {
            "ok": True,
            "weekly_auto_include": settings["weekly_auto_include"],
            "must": out["must"],
            "try": out["try"],
            "must_total": counts["by_tag"]["must"],
            "try_total": counts["by_tag"]["try"],
        }
    )


# ======================================================================
# 🛡️ 댓글 가드 — guard_items · guard_rules · guard_keywords · guard_whitelist
#   api/load 에는 요약 카운트만 넣어 64KB 한도를 지키고, 전체 데이터는
#   GET api/guard/load / POST api/guard/upsert / api/guard/decide / api/guard/rules
#   로 주고받습니다. 스캔 자체는 사용자의 AI 에이전트(피클 등)가 스레드를 보고 upsert 로 채웁니다.
# ======================================================================
GUARD_DEFAULT_KEYWORDS = [
    "추천인",
    "초대코드",
    "레퍼럴",
    "뮤즈 코드",
    "피클 코드",
    "프로필 링크",
    "DM 주세요",
    "할인코드",
    "쿠팡/특가",
]
GUARD_DEFAULT_RULES = {
    "mode": "review",          # review(확인 후 일괄) | auto(조건부 자동)
    "non_follower": "1",
    "no_interact": "1",
    "cycle": "3h",             # 1h | 3h | 2d | manual
    "handle": "",
    "scanned_posts": "0",
    "last_scan_at": "",
    "last_request_at": "",
    "range_label": "",
}
GUARD_CATEGORIES = ("code", "promo", "link", "other")
GUARD_PENDING_LIMIT = 80
GUARD_DONE_LIMIT = 40
GUARD_ITEM_COLS = (
    "id, handle, nick, post_title, post_date, post_url, comment, category, "
    "reason, rel, comment_time, status, memo, created_at, updated_at, decided_at"
)


def guard_now():
    tz = local_tz()
    return datetime.now(tz).strftime("%Y-%m-%d %H:%M")


def guard_norm_handle(raw):
    s = str(raw or "").strip().replace(" ", "")
    if not s:
        return ""
    if not s.startswith("@"):
        s = "@" + s
    s = re.sub(r"[^@a-zA-Z0-9._]", "", s)
    return s if len(s) > 1 else ""


def guard_signature(handle, post, comment):
    """같은 계정이 같은 글에 같은 댓글을 다시 스캔해도 한 번만 쌓이게 하는 키."""
    raw = "|".join([
        str(handle or "").lower(),
        str(post or "")[:200],
        re.sub(r"\s+", "", str(comment or "")),
    ])
    return "g" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:14]


def guard_rules_dict(conn):
    out = dict(GUARD_DEFAULT_RULES)
    for k, v in conn.execute("SELECT k, v FROM guard_rules").fetchall():
        if k == "seeded":
            continue
        out[k] = v
    return out


def guard_set_rule(conn, k, v):
    conn.execute("INSERT OR REPLACE INTO guard_rules (k, v) VALUES (?, ?)", (k, str(v)))


def guard_keywords_list(conn):
    return [r[0] for r in conn.execute(
        "SELECT word FROM guard_keywords ORDER BY rowid").fetchall()]


def guard_whitelist_list(conn):
    return [
        {"handle": r[0], "nick": r[1] or r[0]}
        for r in conn.execute("SELECT handle, nick FROM guard_whitelist ORDER BY rowid").fetchall()
    ]


def guard_item_row(r):
    return {
        "id": r[0], "handle": r[1], "nick": r[2] or r[1],
        "post_title": r[3] or "", "post_date": r[4] or "", "post_url": r[5] or "",
        "comment": r[6] or "", "category": r[7] or "other", "reason": r[8] or "스팸 의심",
        "rel": r[9] or "", "comment_time": r[10] or "", "status": r[11] or "pending",
        "memo": r[12] or "", "created_at": r[13] or "", "updated_at": r[14] or "",
        "decided_at": r[15] or "",
    }


def guard_counts(conn):
    counts = {"pending": 0, "queued": 0, "done": 0, "whitelisted": 0}
    for status, n in conn.execute(
        "SELECT status, COUNT(*) FROM guard_items GROUP BY status"
    ).fetchall():
        counts[status or "pending"] = n
    counts["waiting"] = counts["pending"] + counts["queued"]
    counts["blocked_accounts"] = conn.execute(
        "SELECT COUNT(DISTINCT LOWER(handle)) FROM guard_items WHERE status = 'done'"
    ).fetchone()[0]
    return counts


def guard_payload(conn):
    rules = guard_rules_dict(conn)
    pending = [
        guard_item_row(r)
        for r in conn.execute(
            f"SELECT {GUARD_ITEM_COLS} FROM guard_items "
            "WHERE status IN ('pending','queued') "
            f"ORDER BY created_at DESC LIMIT {GUARD_PENDING_LIMIT}"
        ).fetchall()
    ]
    done = [
        guard_item_row(r)
        for r in conn.execute(
            f"SELECT {GUARD_ITEM_COLS} FROM guard_items WHERE status = 'done' "
            f"ORDER BY decided_at DESC, updated_at DESC LIMIT {GUARD_DONE_LIMIT}"
        ).fetchall()
    ]
    try:
        scanned_posts = int(rules.get("scanned_posts") or 0)
    except (TypeError, ValueError):
        scanned_posts = 0
    return {
        "ok": True,
        "rules": rules,
        "keywords": guard_keywords_list(conn),
        "whitelist": guard_whitelist_list(conn),
        "counts": guard_counts(conn),
        "pending": pending,
        "done": done,
        "meta": {
            "last_scan_at": rules.get("last_scan_at") or "",
            "last_request_at": rules.get("last_request_at") or "",
            "scanned_posts": scanned_posts,
            "range_label": rules.get("range_label") or "",
        },
    }


def guard_summary(conn):
    """api/load 에 실리는 요약 — 64KB 한도를 건드리지 않을 만큼 작게."""
    counts = guard_counts(conn)
    rules = guard_rules_dict(conn)
    return {
        "pending": counts["pending"],
        "queued": counts["queued"],
        "done": counts["done"],
        "mode": rules.get("mode") or "review",
    }


@app.get("/api/guard/load")
def guard_load():
    conn = get_conn()
    try:
        return jsonify(guard_payload(conn))
    finally:
        conn.close()


@app.post("/api/guard/upsert")
def guard_upsert():
    """에이전트가 스캔 결과를 채울 때 씁니다. `scan_requested: true` 는 요청 시각만 적습니다."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(ok=False, error="invalid_payload"), 400
    now = guard_now()
    added = 0
    skipped = 0
    conn = get_conn()
    try:
        items = body.get("items")
        if isinstance(items, dict):
            items = [items]
        if not isinstance(items, list):
            items = []
        whitelisted = {
            (r[0] or "").lower()
            for r in conn.execute("SELECT handle FROM guard_whitelist").fetchall()
        }
        for raw in items[:200]:
            if not isinstance(raw, dict):
                skipped += 1
                continue
            handle = guard_norm_handle(raw.get("handle"))
            comment = str(raw.get("comment") or "").strip()
            if not handle or not comment:
                skipped += 1
                continue
            if handle.lower() in whitelisted:
                skipped += 1
                continue
            sig = guard_signature(
                handle,
                raw.get("post_url") or raw.get("post_title") or "",
                comment,
            )
            if conn.execute("SELECT 1 FROM guard_items WHERE id = ?", (sig,)).fetchone():
                skipped += 1
                continue
            category = str(raw.get("category") or "").strip().lower()
            if category not in GUARD_CATEGORIES:
                category = "other"
            conn.execute(
                "INSERT INTO guard_items ("
                + GUARD_ITEM_COLS
                + ") VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    sig,
                    handle,
                    str(raw.get("nick") or handle).strip()[:40],
                    str(raw.get("post_title") or "").strip()[:160],
                    str(raw.get("post_date") or "").strip()[:12],
                    str(raw.get("post_url") or "").strip()[:300],
                    comment[:600],
                    category,
                    str(raw.get("reason") or "스팸 의심").strip()[:40],
                    str(raw.get("rel") or "").strip()[:60],
                    str(raw.get("comment_time") or "").strip()[:12],
                    "pending",
                    "",
                    now,
                    now,
                    "",
                ),
            )
            added += 1
        # 스캔이 실제로 돌아왔는지(items 배열·단일 객체·scanned_posts 중 하나라도 있으면)를 봅니다.
        # 스팸이 0건이어도 스캔은 끝난 것이므로 마지막 스캔 시각을 갱신하고,
        # '요청만 한 상태'(last_request_at)는 지웁니다.
        scan_returned = (
            isinstance(body.get("items"), (list, dict))
            or body.get("scanned_posts") is not None
        )
        if scan_returned:
            guard_set_rule(conn, "last_scan_at", now)
            guard_set_rule(conn, "last_request_at", "")
        if body.get("scanned_posts") is not None:
            try:
                guard_set_rule(conn, "scanned_posts", str(int(body.get("scanned_posts"))))
            except (TypeError, ValueError):
                pass
        if body.get("range_label"):
            guard_set_rule(conn, "range_label", str(body.get("range_label"))[:40])
        if body.get("scan_requested"):
            guard_set_rule(conn, "last_request_at", now)
        conn.commit()
        payload = guard_payload(conn)
    finally:
        conn.close()
    payload["added"] = added
    payload["skipped"] = skipped
    return jsonify(payload)


@app.post("/api/guard/decide")
def guard_decide():
    """action: queue(숨김+차단 요청) | done(에이전트가 실행 완료) | pending(요청 취소) |
    whitelist(괜찮은 댓글) | memo(차단 해제 메모)."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(ok=False, error="invalid_payload"), 400
    action = str(body.get("action") or "").strip()
    if action not in ("queue", "done", "pending", "whitelist", "memo"):
        return jsonify(ok=False, error="unknown_action"), 400
    ids = body.get("ids")
    if isinstance(ids, str):
        ids = [ids]
    if not isinstance(ids, list):
        ids = []
    ids = [str(x) for x in ids if str(x).strip()][:200]
    if not ids:
        return jsonify(ok=False, error="no_ids"), 400
    now = guard_now()
    memo = str(body.get("memo") or "").strip()[:400]
    conn = get_conn()
    try:
        for iid in ids:
            row = conn.execute(
                "SELECT handle, nick FROM guard_items WHERE id = ?", (iid,)
            ).fetchone()
            if not row:
                continue
            if action == "queue":
                conn.execute(
                    "UPDATE guard_items SET status = 'queued', decided_at = ?, updated_at = ? WHERE id = ?",
                    (now, now, iid),
                )
            elif action == "done":
                conn.execute(
                    "UPDATE guard_items SET status = 'done', decided_at = ?, updated_at = ? WHERE id = ?",
                    (now, now, iid),
                )
            elif action == "pending":
                conn.execute(
                    "UPDATE guard_items SET status = 'pending', decided_at = '', updated_at = ? WHERE id = ?",
                    (now, iid),
                )
            elif action == "whitelist":
                conn.execute(
                    "INSERT OR IGNORE INTO guard_whitelist (handle, nick, created_at) VALUES (?,?,?)",
                    (row[0], row[1] or row[0], now),
                )
                conn.execute(
                    "UPDATE guard_items SET status = 'whitelisted', decided_at = ?, updated_at = ? WHERE id = ?",
                    (now, now, iid),
                )
            else:  # memo
                conn.execute(
                    "UPDATE guard_items SET memo = ?, updated_at = ? WHERE id = ?",
                    (memo, now, iid),
                )
        conn.commit()
        payload = guard_payload(conn)
    finally:
        conn.close()
    return jsonify(payload)


@app.post("/api/guard/rules")
def guard_rules_save():
    """처리 모드·조건 스위치·주기·감지 키워드·예외 계정을 DB에 영구 저장합니다."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify(ok=False, error="invalid_payload"), 400
    now = guard_now()
    conn = get_conn()
    try:
        mode = str(body.get("mode") or "").strip()
        if mode:
            if mode not in ("review", "auto"):
                return jsonify(ok=False, error="invalid_mode"), 400
            guard_set_rule(conn, "mode", mode)
        for key in ("non_follower", "no_interact"):
            if key in body:
                val = str(body.get(key)).strip().lower()
                guard_set_rule(conn, key, "1" if val in ("1", "true", "on", "yes") else "0")
        cycle = str(body.get("cycle") or "").strip()
        if cycle:
            if cycle not in ("1h", "3h", "2d", "manual"):
                return jsonify(ok=False, error="invalid_cycle"), 400
            guard_set_rule(conn, "cycle", cycle)

        add = body.get("keyword_add")
        adds = add if isinstance(add, list) else ([add] if add else [])
        for word in adds:
            w = str(word or "").strip().lstrip("#")[:20]
            if w:
                conn.execute(
                    "INSERT OR IGNORE INTO guard_keywords (word, created_at) VALUES (?,?)",
                    (w, now),
                )
        remove = body.get("keyword_remove")
        removes = remove if isinstance(remove, list) else ([remove] if remove else [])
        for word in removes:
            w = str(word or "").strip()
            if w:
                conn.execute("DELETE FROM guard_keywords WHERE word = ?", (w,))

        wadd = body.get("whitelist_add")
        wadds = wadd if isinstance(wadd, list) else ([wadd] if wadd else [])
        for raw in wadds:
            handle = guard_norm_handle(raw.get("handle") if isinstance(raw, dict) else raw)
            if not handle:
                continue
            nick = str((raw.get("nick") if isinstance(raw, dict) else "") or handle).strip()[:40]
            conn.execute(
                "INSERT OR REPLACE INTO guard_whitelist (handle, nick, created_at) VALUES (?,?,?)",
                (handle, nick, now),
            )
            conn.execute(
                "UPDATE guard_items SET status = 'whitelisted', decided_at = ?, updated_at = ? "
                "WHERE LOWER(handle) = LOWER(?) AND status IN ('pending','queued')",
                (now, now, handle),
            )
        wremove = body.get("whitelist_remove")
        wremoves = wremove if isinstance(wremove, list) else ([wremove] if wremove else [])
        for raw in wremoves:
            handle = guard_norm_handle(raw.get("handle") if isinstance(raw, dict) else raw)
            if handle:
                conn.execute(
                    "DELETE FROM guard_whitelist WHERE LOWER(handle) = LOWER(?)", (handle,)
                )
        conn.commit()
        payload = guard_payload(conn)
    finally:
        conn.close()
    return jsonify(payload)
