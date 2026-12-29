"""
Database reader module for querying EFB's message log in PostgreSQL.
"""

import pickle
from contextlib import closing
from typing import List, Dict, Any, Optional

import psycopg2
from psycopg2.extensions import connection
from psycopg2.extras import DictCursor, DictRow


def _connect(dsn: str) -> closing[connection]:
    """Open a read-only connection with time limits, closed at the end of its `with` block."""
    return closing(psycopg2.connect(
        dsn,
        connect_timeout=5,
        options="-c default_transaction_read_only=on -c statement_timeout=20s",
    ))


def get_messages_for_mp(
    dsn: str,
    puid: str,
    limit: int = 100
) -> List[Dict[str, Any]]:
    """
    Get messages for a specific public account from the message log.
    
    Args:
        dsn: PostgreSQL connection string
        puid: The puid of the public account
        limit: Maximum number of messages to return
    
    Returns:
        List of message dicts with title, description, url, image, pub_date.
    """
    slave_origin_uid = f"blueset.wechat {puid}"
    
    with _connect(dsn) as conn, conn.cursor(cursor_factory=DictCursor) as cursor:
        # Query messages of type 'Link' for this MP
        cursor.execute(
            """
            SELECT slave_message_id, text, pickle, time, msg_type
            FROM msglog
            WHERE slave_origin_uid = %s
              AND msg_type = 'Link'
            ORDER BY time DESC NULLS LAST
            LIMIT %s
            """,
            (slave_origin_uid, limit)
        )
        rows = cursor.fetchall()
    
    result = []
    seen_urls = set()
    
    for row in rows:
        msg = parse_message_row(row)
        if msg and msg.get("url"):
            url = msg["url"].replace("http://", "https://")
            # Only include mp.weixin.qq.com links, http or https
            if not url.startswith("https://mp.weixin.qq.com"):
                continue
            # Deduplicate by URL
            if url not in seen_urls:
                seen_urls.add(url)
                result.append(msg)
    
    return result


def parse_message_row(row: DictRow) -> Optional[Dict[str, Any]]:
    """
    Parse a message row from the database.
    
    Extracts LinkAttribute from the pickle field.
    """
    pickle_data = row["pickle"]
    pub_date = row["time"]
    
    if not pickle_data:
        return None
    
    try:
        data = pickle.loads(pickle_data)
    except Exception:
        return None
    
    attributes = data.get("attributes")
    if not attributes:
        return None
    
    # LinkAttribute has: title, description, url, image
    title = getattr(attributes, "title", None) or ""
    description = getattr(attributes, "description", None) or ""
    url = getattr(attributes, "url", None) or ""
    image = getattr(attributes, "image", None) or ""
    
    return {
        "title": title,
        "description": description,
        "url": url,
        "image": image,
        "pub_date": pub_date,
    }


def get_mp_message_count(dsn: str, puid: str) -> int:
    """Get the count of Link messages for a public account."""
    return batch_article_counts(dsn, [puid])[puid]


def has_articles_for_mp(dsn: str, puid: str) -> bool:
    """Check if a public account has any Link messages."""
    return batch_has_articles(dsn, [puid])[puid]


def batch_has_articles(dsn: str, puids: List[str]) -> Dict[str, bool]:
    """
    Check multiple public accounts for articles.
    
    Uses EXISTS for efficiency - stops as soon as one row is found.
    
    Returns a dict mapping puid -> has_articles (bool).
    """
    return _query_each(
        dsn,
        puids,
        """
        SELECT EXISTS(
            SELECT 1 FROM msglog
            WHERE slave_origin_uid = %s
              AND msg_type = 'Link'
        )
        """
    )


def batch_article_counts(dsn: str, puids: List[str]) -> Dict[str, int]:
    """
    Count articles for multiple public accounts.
    
    Returns a dict mapping puid -> count.
    """
    return _query_each(
        dsn,
        puids,
        """
        SELECT COUNT(*) FROM msglog
        WHERE slave_origin_uid = %s
          AND msg_type = 'Link'
        """
    )


def _query_each(dsn: str, puids: List[str], query: str) -> Dict[str, Any]:
    """
    Run a single-value query for each public account over one connection.
    
    A single query for all accounts would scan the whole table; one per account
    uses the index on slave_origin_uid.
    """
    if not puids:
        return {}
    
    result = {}
    with _connect(dsn) as conn, conn.cursor(cursor_factory=DictCursor) as cursor:
        for puid in puids:
            cursor.execute(query, (f"blueset.wechat {puid}",))
            row = cursor.fetchone()
            assert row is not None  # EXISTS and COUNT(*) always return one row
            result[puid] = row[0]
    
    return result
