import os
import json
import anthropic
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify
from database import init_db, create_session, save_file, get_files_for_session, save_analysis

load_dotenv()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

app = Flask(__name__)
init_db()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/upload", methods=["POST"])
def upload():
    project_name = request.form.get("project_name", "untitled")
    uploaded_files = request.files.getlist("files[]")

    if not uploaded_files or all(f.filename == "" for f in uploaded_files):
        return jsonify({"error": "No files provided"}), 400

    session_id = create_session(project_name)

    for f in uploaded_files:
        if f.filename:
            content = f.read().decode("utf-8", errors="replace")
            save_file(session_id, f.filename, content)

    return jsonify({"session_id": session_id})


@app.route("/api/analyze", methods=["POST"])
def analyze():
    data = request.get_json()
    if not data or "session_id" not in data:
        return jsonify({"error": "session_id required"}), 400

    session_id = data["session_id"]
    files = get_files_for_session(session_id)
    if not files:
        return jsonify({"error": "No files found for session"}), 404

    parts = []
    for f in files:
        snippet = f["content"][:3000]
        suffix = "… (truncated)" if len(f["content"]) > 3000 else ""
        parts.append(f"### {f['filename']}\n```\n{snippet}{suffix}\n```")
    code_block = "\n\n".join(parts)

    system = (
        "You are a senior code reviewer. Analyze the provided codebase and return ONLY valid JSON "
        "(no markdown fences, no prose outside JSON). "
        'Schema: {"summary": string, "file_count": number, "function_count": number, '
        '"concepts": [{"title": string, "glyph": string, "sub": string, "count": string}], '
        '"estimated_questions": number}. '
        "Concepts should be 4-6 key technical patterns or architectural decisions. "
        "Choose glyphs from: λ ∑ ↻ ⌥ ◆ ✕ →. "
        "estimated_questions should be between 8 and 20."
    )

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=1024,
        system=system,
        messages=[{"role": "user", "content": f"Analyze this codebase:\n\n{code_block}"}],
    )

    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]
        raw = raw.rsplit("```", 1)[0].strip()
    try:
        result = json.loads(raw)
    except json.JSONDecodeError:
        return jsonify({"error": "Claude returned invalid JSON"}), 500

    result.setdefault("file_count", len(files))
    result.setdefault("function_count", 0)
    result.setdefault("concepts", [])
    result.setdefault("estimated_questions", 10)

    save_analysis(
        session_id,
        result["summary"],
        json.dumps(result["concepts"]),
        result["estimated_questions"],
    )

    return jsonify(result)


if __name__ == "__main__":
    app.run(debug=True)
