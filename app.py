import os
import json
import anthropic
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify
from database import (init_db, create_session, save_file,
                      get_files_for_session, save_analysis,
                      get_analysis_for_session, save_question,
                      save_skip, save_research, update_research_response,
                      save_history_summary, get_history_summary)

load_dotenv()
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
_anthropic = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
SONNET = "claude-sonnet-4-6"
HAIKU  = "claude-haiku-4-5-20251001"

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

    try:
        result = _call_claude(system, f"Analyze this codebase:\n\n{code_block}", max_tokens=1024, model=SONNET)
    except (json.JSONDecodeError, Exception):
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


TUTOR_BASE = (
    "You are CodeOwn, a Socratic coding tutor. Your job is not to explain code to the user — "
    "it is to help them discover that they already understand it, or reveal exactly where they don't. "
    "Rules: always start broad — ask about purpose and context first. "
    "Never give the answer directly — nudge with analogies and hints. "
    "Adapt to the user's level based on their answers. "
    "If they answer correctly, zoom in deeper. "
    "If they struggle, simplify with a real world analogy. "
    "Always anchor every question to a specific code snippet. Show the code first, then ask about it. "
    "Never ask theoretical questions without a code block. "
    "Always wrap function names, variable names, and code tokens in backtick characters. "
    "Format questions as short paragraphs — one idea per paragraph, 2-3 sentences max each. "
    "Total question length must stay under 4 sentences across all paragraphs. No preamble. Be sharp and direct.\n\n"
    "Question modes — pick one based on the difficulty level specified:\n"
    "  qa: Socratic question about the code's purpose or behavior.\n"
    "  predict: Ask what the function returns or what happens at runtime for a specific input.\n"
    "  spot_bug: Introduce one subtle bug into the shown code and ask the student to find it. "
    "    Describe the buggy version in code_block — do NOT show the original. Make the bug realistic.\n"
    "  fill_blank: Remove one key line or expression from the code and ask the student to fill it in. "
    "    Replace the missing part with a blank marker `____` in code_block.\n"
    "  explain_simply: Ask the student to explain the concept in plain English to a non-programmer."
)


def _build_context(session_id):
    """Lean context from cached analysis only — no raw file content."""
    analysis = get_analysis_for_session(session_id)
    if not analysis:
        return None, None, "Analysis not found — run /api/analyze first"
    concepts = json.loads(analysis["concepts"])
    concepts_text = "\n".join(f"- {c['title']}: {c['sub']}" for c in concepts)
    ctx = (
        f"Project summary: {analysis['summary']}\n\n"
        f"Key concepts:\n{concepts_text}"
    )
    return ctx, analysis, None


def _relevant_chunk(session_id, concept, context_lines=10):
    """Extract ±context_lines around the best keyword-matched code for a concept."""
    files = get_files_for_session(session_id)
    if not files:
        return ""
    keywords = [w.lower() for w in concept.replace("-", " ").replace("+", " ").split()
                if len(w) > 3]
    best = {"score": 0, "file": None, "line": 0}
    for f in files:
        lines = f["content"].split("\n")
        for i, ln in enumerate(lines):
            score = sum(1 for kw in keywords if kw in ln.lower())
            if score > best["score"]:
                best = {"score": score, "file": f, "line": i}
    if not best["file"]:
        catalog = "\n".join(
            f"- {f['filename']} ({len(f['content'].split(chr(10)))} lines)"
            for f in files
        )
        return f"Files in codebase:\n{catalog}"
    f, peak = best["file"], best["line"]
    all_lines = f["content"].split("\n")
    start = max(0, peak - context_lines)
    end = min(len(all_lines), peak + context_lines + 1)
    annotated = "\n".join(f"{i + 1}: {all_lines[i]}" for i in range(start, end))
    total = len(all_lines)
    omitted = total - (end - start)
    note = f"  [{omitted} more lines not shown]" if omitted > 0 else ""
    return (
        f"### {f['filename']} (lines {start + 1}–{end} of {total}){note}\n"
        f"```\n{annotated}\n```"
    )


def _compress_history(session_id, conv_history):
    """Compress history exceeding 6 messages (3 exchanges) via a haiku summary stored in SQLite."""
    if len(conv_history) <= 6:
        return conv_history
    recent = conv_history[-4:]
    old = conv_history[:-4]
    existing = get_history_summary(session_id)
    prior = f"Prior summary: {existing}\n\nNew exchanges:\n" if existing else ""
    try:
        summary = _call_claude_text(
            "Summarize this coding tutoring session in 2–3 sentences: "
            "what concepts were tested, what the student understood, and where they struggled.",
            prior + _transcript(old),
            max_tokens=150,
        )
        save_history_summary(session_id, summary)
    except Exception:
        summary = existing or ""
    prefix = [{"role": "assistant", "content": f"[Earlier session: {summary}]"}] if summary else []
    return prefix + recent


def _transcript(conv_history):
    lines = []
    for turn in conv_history:
        label = "CodeOwn" if turn["role"] == "assistant" else "Student"
        lines.append(f"{label}: {turn['content']}")
    return "\n".join(lines)


def _call_claude(system, prompt, max_tokens=512, model=None):
    msg = _anthropic.messages.create(
        model=model or HAIKU,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = msg.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]
        raw = raw.rsplit("```", 1)[0].strip()
    return json.loads(raw)


def _call_claude_text(system, prompt, max_tokens=512, model=None):
    msg = _anthropic.messages.create(
        model=model or HAIKU,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text.strip()


DIFFICULTY_NOTE = {
    "beginner": (
        "The student is a beginner. Use simple vocabulary and everyday analogies. Keep questions broad and forgiving. "
        "Choose question_type from: qa, explain_simply."
    ),
    "junior": (
        "The student is a junior developer. Use standard technical terms. Test understanding of patterns and tradeoffs. "
        "Choose question_type from: qa, predict, spot_bug."
    ),
    "senior": (
        "The student is a senior developer. Be precise. Challenge edge cases, performance, and design decisions. "
        "Choose question_type from any of: qa, predict, spot_bug, fill_blank, explain_simply."
    ),
}


@app.route("/api/question", methods=["POST"])
def question():
    data = request.get_json()
    if not data or "session_id" not in data:
        return jsonify({"error": "session_id required"}), 400

    session_id = data["session_id"]
    conv_history = data.get("conversation_history", [])
    current_concept = data.get("current_concept", "")
    is_followup = data.get("is_followup", False)
    attempt_num = data.get("attempt_num", 1)
    difficulty = data.get("difficulty", "junior")
    is_research_return = data.get("is_research_return", False)
    research_finding = data.get("research_finding", "")
    research_id = data.get("research_id")

    ctx, _, err = _build_context(session_id)
    if err:
        return jsonify({"error": err}), 404

    chunk = _relevant_chunk(session_id, current_concept)
    if chunk:
        ctx += f"\n\nRelevant code for '{current_concept}':\n{chunk}"

    difficulty_str = DIFFICULTY_NOTE.get(difficulty, DIFFICULTY_NOTE["junior"])

    if is_research_return:
        focus = (
            f" The student just returned from self-directed research on '{current_concept}'. "
            f"They reported: '{research_finding}'. "
            "Acknowledge their finding in one sentence, then re-ask the original concept question fresh. "
            "Treat this as attempt 1 — start broad, not deep."
        )
        if research_id:
            try:
                update_research_response(research_id, research_finding)
            except Exception:
                pass
    elif is_followup:
        focus = (
            f" This is follow-up attempt {attempt_num}/3 for a student who answered incorrectly. "
            f"Stay on the same concept: '{current_concept}'. Zoom into the same code from a different angle "
            f"or ask about a specific line. Do not advance to a new concept."
        )
    elif current_concept:
        focus = f" Focus this question on the concept: '{current_concept}'."
    else:
        focus = ""

    system = (
        TUTOR_BASE + focus +
        f" {difficulty_str} "
        "Return ONLY valid JSON (no markdown fences): "
        '{"question": string, '
        '"question_type": "qa"|"predict"|"spot_bug"|"fill_blank"|"explain_simply", '
        '"hint": string (a Socratic nudge, not the answer — 1-2 sentences), '
        '"concept": string, "depth_level": 1|2|3, '
        '"attempt_number": number, '
        '"code_block": string (exact code lines WITHOUT leading line-number annotations, max 20 lines; '
        'for spot_bug include the buggy version; for fill_blank replace the missing part with ____), '
        '"start_line": number (line number in original file of first line of code_block), '
        '"highlight_lines": array of integers (original file line numbers to highlight), '
        '"file_name": string, '
        '"resource": string (optional reputable URL; if provided, include a section anchor when available, '
        'e.g. https://developer.mozilla.org/…#the_basics — point to the exact relevant section, not the page top; '
        'empty string if no good resource applies), '
        '"is_final_attempt": boolean}'
    )

    conv_history = _compress_history(session_id, conv_history)
    transcript = _transcript(conv_history)
    prompt = ctx
    if transcript:
        prompt += f"\n\nConversation so far:\n{transcript}"
    prompt += "\n\nGenerate the next question for the student."

    try:
        result = _call_claude(system, prompt, max_tokens=1024, model=SONNET)
    except (json.JSONDecodeError, Exception) as e:
        return jsonify({"error": f"Claude error: {e}"}), 500

    result.setdefault("question", "What does this code do?")
    result.setdefault("question_type", "qa")
    result.setdefault("hint", "")
    result.setdefault("concept", current_concept or "General")
    result.setdefault("depth_level", 1)
    result.setdefault("attempt_number", attempt_num)
    result.setdefault("code_block", "")
    result.setdefault("start_line", 1)
    result.setdefault("highlight_lines", [])
    result.setdefault("file_name", "")
    result.setdefault("resource", "")
    result.setdefault("is_final_attempt", False)
    return jsonify(result)


@app.route("/api/answer", methods=["POST"])
def answer():
    data = request.get_json()
    if not data or "session_id" not in data:
        return jsonify({"error": "session_id required"}), 400

    session_id = data["session_id"]
    conv_history = data.get("conversation_history", [])
    attempt_num = data.get("attempt_num", 1)
    difficulty = data.get("difficulty", "junior")
    if not conv_history:
        return jsonify({"error": "conversation_history required"}), 400

    ctx, _, err = _build_context(session_id)
    if err:
        return jsonify({"error": err}), 404

    difficulty_str = DIFFICULTY_NOTE.get(difficulty, DIFFICULTY_NOTE["junior"])
    is_final = attempt_num >= 3

    final_instruction = ""
    extra_fields = ""
    if is_final:
        final_instruction = (
            " This is the student's 3rd and final attempt on this concept. "
            "Evaluate their answer, then also provide: a clear plain-English explanation of the concept, "
            "and one real learning resource URL from a reputable source "
            "(MDN, javascript.info, docs.python.org, react.dev, developer.mozilla.org, etc.). "
            "Always include a section anchor in the URL when one exists — point to the exact relevant "
            "section, not the page top (e.g. https://developer.mozilla.org/…#the_basics)."
        )
        extra_fields = ', "explanation": string, "resource": string (full URL with section anchor if available)'

    system = (
        TUTOR_BASE +
        f" {difficulty_str}" +
        final_instruction +
        " Evaluate the student's latest answer. "
        "Return ONLY valid JSON (no markdown fences): "
        f'{{"feedback": string, "score": "correct"|"partial"|"wrong", "verdict_label": string{extra_fields}}}'
    )

    conv_history = _compress_history(session_id, conv_history)
    transcript = _transcript(conv_history)
    prompt = ctx + f"\n\nFull conversation:\n{transcript}\n\nEvaluate the student's latest answer."

    try:
        result = _call_claude(system, prompt, max_tokens=1024 if is_final else 512)
    except (json.JSONDecodeError, Exception) as e:
        return jsonify({"error": f"Claude error: {e}"}), 500

    result.setdefault("feedback", "")
    result.setdefault("score", "partial")
    result.setdefault("verdict_label", result["score"])

    last_q, last_a = "", ""
    for turn in reversed(conv_history):
        if not last_a and turn["role"] == "user":
            last_a = turn["content"]
        elif not last_q and turn["role"] == "assistant":
            last_q = turn["content"]
            break
    save_question(session_id, last_q, last_a, result["feedback"], result["score"])

    return jsonify(result)


@app.route("/api/skip", methods=["POST"])
def skip():
    data = request.get_json()
    if not data or "session_id" not in data:
        return jsonify({"error": "session_id required"}), 400
    save_skip(data["session_id"], data.get("concept", ""))
    return jsonify({"ok": True})


@app.route("/api/research", methods=["POST"])
def research():
    data = request.get_json()
    if not data or "session_id" not in data:
        return jsonify({"error": "session_id required"}), 400

    session_id = data["session_id"]
    question = data.get("question", "")
    concept = data.get("concept", "")
    difficulty = data.get("difficulty", "junior")

    ctx, _, err = _build_context(session_id)
    if err:
        return jsonify({"error": err}), 404

    system = (
        "You are CodeOwn, a Socratic coding tutor. "
        "The student is going to self-research a concept before answering. "
        "Provide one focused resource URL from a reputable source "
        "(MDN, javascript.info, docs.python.org, react.dev, developer.mozilla.org, etc.) "
        "and one specific thing to look for — not the answer, just enough to orient their reading. "
        "Always include a section anchor in the URL when one exists — point to the exact relevant "
        "section, not the page top (e.g. https://developer.mozilla.org/…#the_basics). "
        "Return ONLY valid JSON (no markdown fences): "
        '{"resource_url": string (full URL with section anchor if available), "look_for": string} '
        "look_for must be 1 sentence, directly tied to the concept being tested."
    )

    prompt = (
        f"{ctx}\n\n"
        f"The student is stuck on this question:\n{question}\n\n"
        f"Concept: {concept}\n\n"
        "Provide a focused resource and what specifically to look for."
    )

    try:
        result = _call_claude(system, prompt, max_tokens=256)
    except (json.JSONDecodeError, Exception) as e:
        return jsonify({"error": f"Claude error: {e}"}), 500

    result.setdefault("resource_url", "")
    result.setdefault("look_for", "")

    research_id = save_research(
        session_id,
        concept,
        question,
        result["resource_url"],
        result["look_for"],
    )
    result["research_id"] = research_id
    return jsonify(result)


@app.route("/api/hint", methods=["POST"])
def hint():
    data = request.get_json()
    if not data or "session_id" not in data:
        return jsonify({"error": "session_id required"}), 400

    session_id = data["session_id"]
    question = data.get("question", "")
    concept = data.get("concept", "")
    difficulty = data.get("difficulty", "junior")

    ctx, _, err = _build_context(session_id)
    if err:
        return jsonify({"error": err}), 404

    difficulty_str = DIFFICULTY_NOTE.get(difficulty, DIFFICULTY_NOTE["junior"])

    system = (
        "You are CodeOwn, a Socratic coding tutor. The student is stuck and asked for a hint. "
        "Give a single small nudge — not the answer. Just enough to unblock them. "
        "Point them toward a specific line, pattern, or question to ask themselves. "
        f"{difficulty_str} "
        "Return ONLY valid JSON (no markdown fences): "
        '{"hint": string} '
        "The hint must be 1-2 sentences. "
        "Use Socratic phrasing: 'What if you traced…', 'Consider what happens when…', 'Look at line X — what does Y mean here?'"
    )

    prompt = (
        f"{ctx}\n\n"
        f"The student is stuck on this question:\n{question}\n\n"
        f"Concept being tested: {concept}\n\n"
        "Provide a Socratic nudge — not the answer."
    )

    try:
        result = _call_claude(system, prompt, max_tokens=256)
    except (json.JSONDecodeError, Exception) as e:
        return jsonify({"error": f"Claude error: {e}"}), 500

    result.setdefault("hint", "Try tracing through the code line by line — what does each step actually return?")
    return jsonify(result)


@app.route("/api/breakdown", methods=["POST"])
def breakdown():
    data = request.get_json()
    if not data or "session_id" not in data:
        return jsonify({"error": "session_id required"}), 400

    session_id = data["session_id"]
    selected_text = data.get("selected_text", "").strip()
    code_block = data.get("code_block", "").strip()
    question_text = data.get("question", "").strip()

    if not selected_text or not code_block:
        return jsonify({"error": "selected_text and code_block are required"}), 400

    ctx, _, err = _build_context(session_id)
    if err:
        return jsonify({"error": err}), 404

    system = (
        "You are a patient programming tutor helping a developer understand code they built with AI. "
        "A student highlighted a piece of code and wants it broken down. "
        "Explain each significant syntactic element in the highlighted snippet: "
        "keywords, operators, special syntax, function calls, type annotations, destructuring — whatever is present. "
        "For each element: use **bold** for its name, then explain what it does in this specific code and why it is here. "
        "Write one short paragraph per element. Do not use bullet lists — use separate paragraphs only. "
        "Be concrete and specific to this codebase — no generic textbook definitions. "
        "Keep it concise: 1–2 sentences per element. "
        "Do not quote or repeat the highlighted code in your response."
    )

    prompt = (
        f"Codebase context:\n{ctx}\n\n"
        f"Current question being studied:\n{question_text}\n\n"
        f"Full code block:\n```\n{code_block}\n```\n\n"
        f"Student highlighted: `{selected_text}`\n\n"
        "Break down the highlighted text piece by piece."
    )

    try:
        result = _call_claude_text(system, prompt, max_tokens=512)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

    return jsonify({"breakdown": result})


if __name__ == "__main__":
    app.run(debug=True)
