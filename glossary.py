
from database import (
    init_db,
    add_glossary_term,
    get_approved_glossary,
    delete_glossary_term,
    get_connection,
)


def add_term(source_term, translated_term, source_lang, target_lang):
    """Add or update an approved glossary term."""
    init_db()
    add_glossary_term(
        source_term,
        translated_term,
        source_lang,
        target_lang,
    )


def get_terms(source_lang, target_lang):
    """Return approved glossary terms as a dictionary."""
    init_db()
    return get_approved_glossary(source_lang, target_lang)


def list_terms(source_lang=None, target_lang=None):
    """List glossary entries, optionally filtered by language pair."""
    init_db()

    with get_connection() as conn:
        if source_lang and target_lang:
            rows = conn.execute(
                """
                SELECT id, source_term, translated_term,
                       source_lang, target_lang, approved
                FROM glossary
                WHERE source_lang = ? AND target_lang = ?
                ORDER BY source_term
                """,
                (source_lang, target_lang),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, source_term, translated_term,
                       source_lang, target_lang, approved
                FROM glossary
                ORDER BY source_lang, target_lang, source_term
                """
            ).fetchall()

        return [dict(row) for row in rows]


def remove_term(term_id):
    """Delete a glossary entry by its database ID."""
    init_db()
    return delete_glossary_term(term_id)
