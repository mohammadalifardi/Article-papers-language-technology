
import csv
import io
from pathlib import Path

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    Response,
)

from database import (
    init_db,
    save_translation,
    search_translations,
    count_translations,
)
from translator import translate_text
from glossary import (
    add_term,
    get_terms,
    list_terms,
    remove_term,
)

BASE_DIR = Path(__file__).resolve().parent

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
)

# Set a private, unpredictable value in .env for production.
import os
from dotenv import load_dotenv

load_dotenv()
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-only-change-this-secret")


# Initialize SQLite tables when the application starts.
init_db()


LANGUAGES = {
    "auto": "Auto-detect",
    "English": "English",
    "Persian": "Persian",
    "Arabic": "Arabic",
    "French": "French",
    "German": "German",
    "Spanish": "Spanish",
    "Chinese": "Chinese",
    "Japanese": "Japanese",
    "Russian": "Russian",
}


def get_page_data(**extra):
    """Shared data for the main page."""
    data = {
        "translation": "",
        "source_text": "",
        "source_lang": "auto",
        "target_lang": "English",
        "languages": LANGUAGES,
        "translation_count": count_translations(),
        "history": search_translations("", limit=10),
        "glossary_terms": list_terms(),
        "search_query": "",
        "error": None,
    }
    data.update(extra)
    return data


@app.route("/", methods=["GET"])
def home():
    return render_template("index.html", **get_page_data())


@app.route("/translate", methods=["POST"])
def translate():
    source_text = request.form.get("source_text", "").strip()
    source_lang = request.form.get("source_lang", "auto").strip()
    target_lang = request.form.get("target_lang", "English").strip()

    if not source_text:
        return render_template(
            "index.html",
            **get_page_data(error="Please enter text to translate."),
        ), 400

    if source_lang not in LANGUAGES or target_lang not in LANGUAGES:
        return render_template(
            "index.html",
            **get_page_data(
                source_text=source_text,
                error="Please select valid source and target languages.",
            ),
        ), 400

    if source_lang == target_lang and source_lang != "auto":
        return render_template(
            "index.html",
            **get_page_data(
                source_text=source_text,
                source_lang=source_lang,
                target_lang=target_lang,
                error="Source and target languages must be different.",
            ),
        ), 400

    # When the source is auto-detected, glossary lookup cannot reliably
    # choose a source-language pair. Use an empty glossary in that case.
    glossary = (
        get_terms(source_lang, target_lang)
        if source_lang != "auto"
        else {}
    )

    try:
        translated_text = translate_text(
            text=source_text,
            source_lang=source_lang,
            target_lang=target_lang,
            glossary=glossary,
        )

        # Only successful translations are saved.
        save_translation(
            source_text,
            translated_text,
            source_lang,
            target_lang,
        )

        return render_template(
            "index.html",
            **get_page_data(
                translation=translated_text,
                source_text=source_text,
                source_lang=source_lang,
                target_lang=target_lang,
                translation_count=count_translations(),
                history=search_translations("", limit=10),
            ),
        )

    except (RuntimeError, ValueError) as exc:
        app.logger.warning("Translation failed: %s", exc)
        return render_template(
            "index.html",
            **get_page_data(
                source_text=source_text,
                source_lang=source_lang,
                target_lang=target_lang,
                error=str(exc),
            ),
        ), 502


@app.route("/memory", methods=["GET"])
def memory():
    query = request.args.get("q", "").strip()
    results = search_translations(query, limit=100)

    return render_template(
        "index.html",
        **get_page_data(
            history=results,
            search_query=query,
        ),
    )


@app.route("/glossary", methods=["GET", "POST"])
def glossary_page():
    if request.method == "POST":
        action = request.form.get("action", "add")

        if action == "delete":
            term_id = request.form.get("term_id", type=int)
            if term_id is None:
                flash("Invalid glossary term ID.", "error")
            elif remove_term(term_id):
                flash("Glossary term deleted.", "success")
            else:
                flash("Glossary term was not found.", "error")
            return redirect(url_for("glossary_page"))

        source_term = request.form.get("source_term", "").strip()
        translated_term = request.form.get("translated_term", "").strip()
        source_lang = request.form.get("source_lang", "English").strip()
        target_lang = request.form.get("target_lang", "Persian").strip()

        if (
            not source_term
            or not translated_term
            or source_lang not in LANGUAGES
            or target_lang not in LANGUAGES
            or source_lang == "auto"
            or target_lang == "auto"
            or source_lang == target_lang
        ):
            flash("Please enter valid glossary terms and languages.", "error")
        else:
            try:
                add_term(
                    source_term,
                    translated_term,
                    source_lang,
                    target_lang,
                )
                flash("Glossary term saved and approved.", "success")
            except (RuntimeError, ValueError) as exc:
                flash(str(exc), "error")

        return redirect(url_for("glossary_page"))

    return render_template(
        "index.html",
        **get_page_data(),
        active_page="glossary",
    )


@app.route("/documents", methods=["GET", "POST"])
def documents():
    if request.method == "GET":
        return render_template(
            "index.html",
            **get_page_data(),
            active_page="documents",
        )

    uploaded_file = request.files.get("document")

    if not uploaded_file or not uploaded_file.filename:
        flash("Please choose a PDF, DOCX, or TXT file.", "error")
        return redirect(url_for("documents"))

    try:
        # document_reader.py must provide this function.
        from document_reader import extract_text

        source_text = extract_text(
            uploaded_file,
            uploaded_file.filename,
        )

        if not source_text.strip():
            flash("No readable text was found in this document.", "error")
            return redirect(url_for("documents"))

        source_lang = request.form.get("source_lang", "auto").strip()
        target_lang = request.form.get("target_lang", "English").strip()

        if source_lang not in LANGUAGES or target_lang not in LANGUAGES:
            flash("Please select valid languages.", "error")
            return redirect(url_for("documents"))

        glossary = (
            get_terms(source_lang, target_lang)
            if source_lang != "auto"
            else {}
        )

        translated_text = translate_text(
            text=source_text,
            source_lang=source_lang,
            target_lang=target_lang,
            glossary=glossary,
        )

        save_translation(
            source_text,
            translated_text,
            source_lang,
            target_lang,
        )

        return render_template(
            "index.html",
            **get_page_data(
                translation=translated_text,
                source_text=source_text,
                source_lang=source_lang,
                target_lang=target_lang,
                translation_count=count_translations(),
                history=search_translations("", limit=10),
                document_name=uploaded_file.filename,
            ),
            active_page="documents",
        )

    except (RuntimeError, ValueError) as exc:
        app.logger.warning("Document translation failed: %s", exc)
        flash(str(exc), "error")
        return redirect(url_for("documents"))
    except ImportError:
        app.logger.exception("document_reader.py is not available")
        flash("The document reader module has not been created yet.", "error")
        return redirect(url_for("documents"))


@app.route("/export/csv", methods=["GET"])
def export_csv():
    rows = search_translations("", limit=500)

    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "ID",
        "Source text",
        "Translated text",
        "Source language",
        "Target language",
        "Created at",
    ])

    for row in rows:
        writer.writerow([
            row["id"],
            row["source_text"],
            row["translated_text"],
            row["source_lang"],
            row["target_lang"],
            row["created_at"],
        ])

    # utf-8-sig improves compatibility with Persian text in Excel.
    csv_bytes = output.getvalue().encode("utf-8-sig")

    return Response(
        csv_bytes,
        mimetype="text/csv; charset=utf-8",
        headers={
            "Content-Disposition":
                'attachment; filename="translation_history.csv"'
        },
    )


@app.errorhandler(413)
def file_too_large(_error):
    return "Uploaded file is too large.", 413


if __name__ == "__main__":
    app.run(debug=True)
