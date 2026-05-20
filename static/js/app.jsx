const { useState, useEffect, useRef, useMemo } = React;

/* ------------------------------------------------------------------ */
/* Mock data                                                           */
/* ------------------------------------------------------------------ */
const MOCK_FILES = [
  { ext: "ts",   path: "src/auth/",         name: "useAuthGuard.ts",   size: "2.4 KB" },
  { ext: "ts",   path: "src/auth/",         name: "tokenStore.ts",     size: "1.1 KB" },
  { ext: "tsx",  path: "src/components/",   name: "Composer.tsx",      size: "8.7 KB" },
  { ext: "tsx",  path: "src/components/",   name: "MessageList.tsx",   size: "4.2 KB" },
  { ext: "ts",   path: "src/api/",          name: "client.ts",         size: "3.0 KB" },
  { ext: "ts",   path: "src/api/",          name: "streaming.ts",      size: "5.6 KB" },
  { ext: "ts",   path: "src/state/",        name: "chatReducer.ts",    size: "6.3 KB" },
  { ext: "ts",   path: "src/state/",        name: "store.ts",          size: "1.8 KB" },
  { ext: "sql",  path: "db/migrations/",    name: "001_init.sql",      size: "1.4 KB" },
  { ext: "sql",  path: "db/migrations/",    name: "002_threads.sql",   size: "0.9 KB" },
  { ext: "ts",   path: "server/",           name: "index.ts",          size: "2.1 KB" },
  { ext: "ts",   path: "server/routes/",    name: "messages.ts",       size: "4.8 KB" },
  { ext: "ts",   path: "server/",           name: "rateLimiter.ts",    size: "1.6 KB" },
  { ext: "css",  path: "src/styles/",       name: "tokens.css",        size: "2.2 KB" },
  { ext: "json", path: "",                  name: "package.json",      size: "1.3 KB" },
];

const TERMINAL_LINES = [
  { glyph: "▸", what: "Indexing project tree…",                         tag: "47 files",              phase: 0 },
  { glyph: "✓", what: "src/auth/useAuthGuard.ts",                       tag: "hook · 4 fn",           phase: 0 },
  { glyph: "✓", what: "src/auth/tokenStore.ts",                         tag: "module · 6 exports",    phase: 0 },
  { glyph: "✓", what: "src/components/Composer.tsx",                    tag: "component · 287 LOC",   phase: 0 },
  { glyph: "✓", what: "src/api/streaming.ts",                           tag: "SSE handler",           phase: 0 },
  { glyph: "✓", what: "src/state/chatReducer.ts",                       tag: "reducer · 12 actions",  phase: 0 },
  { glyph: "▸", what: "Tracing call graph…",                            tag: "phase 2/4",             phase: 1 },
  { glyph: "✓", what: "Resolved 234 function references",               tag: "0 unresolved",          phase: 1 },
  { glyph: "✓", what: "Mapped state → component dependencies",          tag: "18 subscribers",        phase: 1 },
  { glyph: "▸", what: "Identifying patterns & idioms…",                 tag: "phase 3/4",             phase: 2 },
  { glyph: "✓", what: "Detected: optimistic UI updates",                tag: "Composer.tsx:142",      phase: 2 },
  { glyph: "✓", what: "Detected: SSE backpressure handling",            tag: "streaming.ts:88",       phase: 2 },
  { glyph: "✓", what: "Detected: race conditions guarded by AbortController", tag: "client.ts:54",   phase: 2 },
  { glyph: "▸", what: "Generating question set…",                       tag: "phase 4/4",             phase: 3 },
  { glyph: "✓", what: "Drafted 14 questions across 6 concepts",         tag: "ready",                 phase: 3 },
  { glyph: "✓", what: "Analysis complete",                              tag: "47 files · 4.2s",       phase: 3 },
];

const CONCEPTS = [
  { glyph: "λ", title: "Streaming & SSE backpressure",  sub: "How the client consumes a stalling stream", count: "3 q" },
  { glyph: "∑", title: "Reducer state machine",         sub: "12 actions, 4 invariants you should know",  count: "3 q" },
  { glyph: "↻", title: "Optimistic UI + rollback",      sub: "Where the rollback happens and why",        count: "2 q" },
  { glyph: "⌥", title: "Auth token refresh flow",       sub: "Race condition between fetch and refresh",  count: "3 q" },
  { glyph: "◆", title: "Postgres schema & threads",     sub: "Why threads have soft deletes",             count: "2 q" },
  { glyph: "✕", title: "Abort & cancellation",          sub: "Three places AbortController is used",      count: "1 q" },
];

const QUESTION = {
  topic: "Auth token refresh",
  num: 4,
  total: 14,
  difficulty: 2,
  file: "src/auth/",
  filename: "useAuthGuard.ts",
  lang: "TypeScript",
  prompt: "What does useAuthGuard() return when the access token has expired but a refresh token is still valid?",
  promptSub: "Trace the early-return paths. There are three possible return shapes — name the one this case hits.",
  code: [
    { ln: 28, html: '<span class="tk-kw">export function</span> <span class="tk-fn">useAuthGuard</span><span class="tk-pn">()</span> <span class="tk-pn">{</span>' },
    { ln: 29, html: '  <span class="tk-kw">const</span> token <span class="tk-pn">=</span> <span class="tk-fn">useStored</span><span class="tk-pn">(</span><span class="tk-str">"access"</span><span class="tk-pn">);</span>' },
    { ln: 30, html: '  <span class="tk-kw">const</span> refresh <span class="tk-pn">=</span> <span class="tk-fn">useStored</span><span class="tk-pn">(</span><span class="tk-str">"refresh"</span><span class="tk-pn">);</span>' },
    { ln: 31, html: '' },
    { ln: 32, html: '  <span class="tk-kw">if</span> <span class="tk-pn">(!</span>token <span class="tk-pn">&amp;&amp;</span> <span class="tk-pn">!</span>refresh<span class="tk-pn">)</span> <span class="tk-kw">return</span> <span class="tk-pn">{</span> status<span class="tk-pn">:</span> <span class="tk-str">"signed-out"</span> <span class="tk-pn">};</span>', hi: false },
    { ln: 33, html: '' },
    { ln: 34, html: '  <span class="tk-kw">if</span> <span class="tk-pn">(</span><span class="tk-fn">isExpired</span><span class="tk-pn">(</span>token<span class="tk-pn">))</span> <span class="tk-pn">{</span>', hi: true },
    { ln: 35, html: '    <span class="tk-kw">if</span> <span class="tk-pn">(!</span>refresh<span class="tk-pn">)</span> <span class="tk-kw">return</span> <span class="tk-pn">{</span> status<span class="tk-pn">:</span> <span class="tk-str">"expired"</span> <span class="tk-pn">};</span>', hi: true },
    { ln: 36, html: '    <span class="tk-fn">queueRefresh</span><span class="tk-pn">(</span>refresh<span class="tk-pn">);</span>', hi: true },
    { ln: 37, html: '    <span class="tk-kw">return</span> <span class="tk-pn">{</span> status<span class="tk-pn">:</span> <span class="tk-str">"refreshing"</span><span class="tk-pn">,</span> retryAfter<span class="tk-pn">:</span> <span class="tk-num">300</span> <span class="tk-pn">};</span>', hi: true },
    { ln: 38, html: '  <span class="tk-pn">}</span>', hi: true },
    { ln: 39, html: '' },
    { ln: 40, html: '  <span class="tk-kw">return</span> <span class="tk-pn">{</span> status<span class="tk-pn">:</span> <span class="tk-str">"ok"</span><span class="tk-pn">,</span> token <span class="tk-pn">};</span>' },
    { ln: 41, html: '<span class="tk-pn">}</span>' },
  ],
  feedback: {
    verdict: "partial",
    grade: "Close · 6 / 10",
    paragraphs: [
      "Right shape, almost. You said it returns <code>{ status: 'expired' }</code> — that is what the code returns when the token is expired <b>and</b> there's no refresh token. The case in the question has a valid refresh token, so the hook falls through to <code>queueRefresh(refresh)</code> and returns <code>{ status: 'refreshing', retryAfter: 300 }</code>.",
      "The distinction matters: callers branch on <code>status</code>. <code>'expired'</code> kicks the user out, <code>'refreshing'</code> keeps the UI mounted and polls again in 300ms. Mixing them up logs healthy users out."
    ],
    reference: { file: "src/auth/useAuthGuard.ts", line: "L34–38" }
  }
};

const RESULTS = {
  score: 9,
  total: 14,
  understood: [
    { name: "Reducer state machine",      sub: "12 actions · clean separation", pct: 95 },
    { name: "Optimistic UI + rollback",   sub: "2 questions · both clean",      pct: 88 },
    { name: "Postgres schema & threads",  sub: "soft-delete reasoning",         pct: 82 },
    { name: "Abort & cancellation",       sub: "AbortController flow",          pct: 78 },
  ],
  weak: [
    { name: "Streaming & SSE backpressure", sub: "missed the 'pause' branch",          pct: 45 },
    { name: "Auth token refresh flow",      sub: "confused 'expired' vs 'refreshing'", pct: 52 },
  ],
  time: "11m 24s",
  topicsCovered: 6,
  longestStreak: 4,
};

/* ------------------------------------------------------------------ */
/* Top bar                                                             */
/* ------------------------------------------------------------------ */
function TopBar({ panel, projectName }) {
  const order = ["upload", "analysis", "learning", "results"];
  const idx = order.indexOf(panel);
  const steps = [
    { id: "upload",   label: "Upload" },
    { id: "analysis", label: "Analyze" },
    { id: "learning", label: "Learn" },
    { id: "results",  label: "Review" },
  ];
  return (
    <div className="topbar">
      <div className="topbar-inner">
        <div className="logo">
          <div className="logo-mark">{">"}</div>
          <b>CodeOwn</b>
          {projectName ? <span>· {projectName}</span> : <span>· own the code you wrote with AI</span>}
        </div>
        <div className="steps">
          {steps.map((s, i) => (
            <React.Fragment key={s.id}>
              <div className={`step ${i < idx ? "done" : ""} ${i === idx ? "active" : ""}`}>
                <span className="num">{i < idx ? "✓" : String(i + 1).padStart(2, "0")}</span>
                <span className="lbl">{s.label}</span>
              </div>
              {i < steps.length - 1 && <span className="step-sep">/</span>}
            </React.Fragment>
          ))}
        </div>
        <div className="user-pill">
          <span className="dot" />
          <span>haiku-4-5 · ready</span>
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Upload                                                              */
/* ------------------------------------------------------------------ */
function UploadPanel({ active, project, setProject, files, setFiles, onStart }) {
  const [over, setOver] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const inputRef = useRef(null);

  const totalSize = useMemo(() => {
    const kb = files.reduce((a, f) => a + parseFloat(f.size), 0);
    return `${kb.toFixed(1)} KB`;
  }, [files]);

  const addFiles = (fileList) => {
    const picked = Array.from(fileList).map(f => ({
      ext: f.name.split('.').pop(),
      path: "",
      name: f.name,
      size: `${(f.size / 1024).toFixed(1)} KB`,
      fileObject: f,
    }));
    if (picked.length) { setFiles(picked); setError(null); }
  };

  const handleStart = async () => {
    if (loading) return;
    setLoading(true);
    setError(null);

    const formData = new FormData();
    formData.append("project_name", project);
    files.forEach(f => {
      if (f.fileObject) {
        formData.append("files[]", f.fileObject, f.name);
      } else {
        const blob = new Blob([`// demo: ${f.path}${f.name}\n`], { type: "text/plain" });
        formData.append("files[]", blob, f.name);
      }
    });

    try {
      const res = await fetch("/api/upload", { method: "POST", body: formData });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Upload failed");
      onStart(data.session_id);
    } catch (err) {
      setError(err.message);
      setLoading(false);
    }
  };

  return (
    <section className={`panel ${active ? "active" : ""}`} aria-hidden={!active}>
      <div className="eyebrow">Step 01 · Bring your code</div>
      <h1>Hand Claude your codebase. <span className="sub">Let's see how well you actually know it.</span></h1>
      <p className="lede">
        Drop the files you (and your AI pair-programmer) wrote. CodeOwn reads them carefully,
        finds the parts you're least likely to understand, and asks you about them — until you do.
      </p>

      <div className="upload-grid">
        <div>
          <input
            ref={inputRef}
            type="file"
            multiple
            accept=".ts,.tsx,.js,.jsx,.py,.go,.rs,.sql,.css,.json,.md"
            style={{ display: "none" }}
            onChange={(e) => addFiles(e.target.files)}
          />
          <div
            className={`drop ${over ? "over" : ""}`}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); addFiles(e.dataTransfer.files); }}
            onClick={() => inputRef.current.click()}
          >
            <div className="drop-icon">{"{ }"}</div>
            <h3>Drop files or click to browse</h3>
            <p>repo files, individual files, or any mix</p>
            <div className="hint">
              <span>✓  .ts .tsx .js .py .go .rs .sql .css</span>
              <span>✗  node_modules · build · .git</span>
            </div>
          </div>

          <ul className="files">
            {files.map((f, i) => (
              <li className="file" key={i}>
                <span className="ext">.{f.ext}</span>
                <span className="name"><span className="path">{f.path}</span>{f.name}</span>
                <span className="size">{f.size}</span>
                <button className="del" onClick={() => setFiles(files.filter((_, j) => j !== i))} title="Remove">×</button>
              </li>
            ))}
          </ul>
        </div>

        <aside className="sidecard">
          <h4>// PROJECT</h4>
          <div className="field">
            <label htmlFor="pname">Project name</label>
            <input
              id="pname"
              className="input"
              value={project}
              onChange={(e) => setProject(e.target.value)}
              placeholder="acme-chat-app"
            />
            <div className="helper">used to label your study session.</div>
          </div>

          <div className="field">
            <label>Depth</label>
            <select className="select" defaultValue="standard">
              <option value="quick">Quick · 6 questions · ~5 min</option>
              <option value="standard">Standard · 14 questions · ~15 min</option>
              <option value="deep">Deep · 30 questions · ~40 min</option>
            </select>
            <div className="helper">how exhaustively to quiz you.</div>
          </div>

          <div className="field">
            <label>Focus</label>
            <select className="select" defaultValue="weak">
              <option value="weak">Auto · target weak spots</option>
              <option value="even">Even coverage</option>
              <option value="all">Everything Claude touched</option>
            </select>
          </div>

          <div className="meta-stats">
            <div className="meta-stat">
              <div className="k">Files</div>
              <div className="v">{files.length}</div>
            </div>
            <div className="meta-stat">
              <div className="k">Total size</div>
              <div className="v">{totalSize}</div>
            </div>
          </div>
        </aside>
      </div>

      {error && (
        <div style={{ marginTop: 16, padding: "10px 14px", background: "oklch(0.72 0.18 25 / 0.1)", border: "1px solid oklch(0.45 0.12 25)", borderRadius: 7, fontFamily: "var(--mono)", fontSize: 13, color: "var(--danger)" }}>
          ⚠ {error}
        </div>
      )}

      <div className="footer-bar">
        <div className="left">
          {loading
            ? "Uploading…"
            : <>Ready when you are. <b>{files.length} files</b> · <b>{totalSize}</b> · est. 4–6s to analyze.</>
          }
        </div>
        <div className="row">
          <button className="btn btn-ghost" disabled={loading}>Cancel</button>
          <button className="btn btn-primary" onClick={handleStart} disabled={!files.length || !project.trim() || loading}>
            {loading ? "Uploading…" : <>Start Analysis <span className="kbd">↵</span></>}
          </button>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Analysis                                                            */
/* ------------------------------------------------------------------ */
function AnalysisPanel({ active, project, sessionId, onBegin }) {
  const [step, setStep] = useState(0);
  const [done, setDone] = useState(false);
  const [analysisData, setAnalysisData] = useState(null);
  const [analysisError, setAnalysisError] = useState(null);
  const bodyRef = useRef(null);

  useEffect(() => {
    if (!active) { setStep(0); setDone(false); setAnalysisData(null); setAnalysisError(null); return; }
    setStep(0); setDone(false);
    const total = TERMINAL_LINES.length;
    const id = setInterval(() => {
      setStep((s) => {
        if (s >= total - 1) {
          clearInterval(id);
          setTimeout(() => setDone(true), 600);
          return total - 1;
        }
        return s + 1;
      });
    }, 380);
    return () => clearInterval(id);
  }, [active]);

  useEffect(() => {
    if (!bodyRef.current) return;
    bodyRef.current.scrollTop = bodyRef.current.scrollHeight;
  }, [step]);

  useEffect(() => {
    if (!active || !sessionId) return;
    setAnalysisData(null);
    setAnalysisError(null);
    fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId }),
    })
      .then((r) => r.ok ? r.json() : r.json().then((e) => Promise.reject(e.error || "Analysis failed")))
      .then((d) => setAnalysisData(d))
      .catch((err) => setAnalysisError(String(err)));
  }, [active, sessionId]);

  const pctRaw = Math.round(((step + 1) / TERMINAL_LINES.length) * 100);
  const pct = done ? 100 : Math.min(pctRaw, 97);
  const currentPhase = TERMINAL_LINES[step]?.phase ?? 0;
  const phases = [
    "Indexing files",
    "Tracing call graph",
    "Detecting patterns",
    "Drafting questions",
  ];

  return (
    <section className={`panel ${active ? "active" : ""}`} aria-hidden={!active}>
      <div className="eyebrow">Step 02 · Claude reads everything</div>
      <h1>Analyzing <span className="sub">{project || "your project"}</span></h1>
      <p className="lede">
        Looking for the parts that <em>look</em> like you understand them — the bits where AI made a
        choice you didn't think hard about. This usually takes a few seconds.
      </p>

      <div className="analysis-grid">
        <div className="terminal card">
          <div className="card-head">
            <div className="left">
              <div className="traffic"><i /><i /><i /></div>
              <span>claude · analyze</span>
            </div>
            <span style={{color:"var(--text-4)"}}>$ codeown analyze --depth standard</span>
          </div>
          <div className="terminal-body" ref={bodyRef}>
            {TERMINAL_LINES.map((l, i) => {
              const state = i < step ? "done" : i === step ? (done ? "done" : "active") : "pending";
              const ts = `[+${(0.18 * (i + 1)).toFixed(2)}s]`;
              return (
                <div key={i} className={`line ${state}`}>
                  <span className="ts">{ts}</span>
                  <span className="glyph">{state === "done" ? "✓" : state === "active" ? "▸" : "·"}</span>
                  <span className="what">
                    <span className="file">{l.what}</span>
                    <span className="tag">{l.tag}</span>
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        <aside className="progress">
          <h4>// PROGRESS</h4>
          <div className="pct"><b>{pct}</b><span className="unit"> %</span></div>
          <div className="bar"><i style={{ width: `${pct}%` }} /></div>
          <div className="substep">
            <span>{done ? "Complete" : phases[currentPhase]}</span>
            <span className="ok">{done ? "✓ done" : "running…"}</span>
          </div>

          <ul className="phase-list">
            {phases.map((p, i) => {
              const cls = i < currentPhase || done ? "done" : i === currentPhase ? "active" : "";
              return <li key={i} className={cls}><span className="pip" />{p}</li>;
            })}
          </ul>
        </aside>
      </div>

      <div className={`summary ${done ? "show" : ""}`}>
        <div className="eyebrow" style={{marginBottom: 6}}>Analysis summary</div>
        <h3>Here's what Claude found in {project || "your project"}.</h3>
        <p className="lead">
          {analysisError
            ? <span style={{color: "var(--danger)"}}>⚠ {analysisError}</span>
            : analysisData
              ? analysisData.summary
              : "Waiting for analysis…"}
        </p>

        <div className="stat-row">
          <div className="stat"><div className="k">Files</div><div className="v">{analysisData ? analysisData.file_count : "—"}</div></div>
          <div className="stat"><div className="k">Functions</div><div className="v">{analysisData ? analysisData.function_count : "—"}</div></div>
          <div className="stat"><div className="k">Concepts</div><div className="v">{analysisData ? analysisData.concepts.length : "—"}</div></div>
          <div className="stat"><div className="k">Est. session</div><div className="v">{analysisData ? `~${Math.round(analysisData.estimated_questions * 1.2)} min` : "—"}</div></div>
        </div>

        <div className="concepts">
          <h5>// KEY CONCEPTS</h5>
          <ul className="concept-list">
            {(analysisData ? analysisData.concepts : CONCEPTS).map((c, i) => (
              <li className="concept" key={i}>
                <span className="glyph">{c.glyph}</span>
                <div className="name"><b>{c.title}</b><span>{c.sub}</span></div>
                <span className="count">{c.count}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="footer-bar">
          <div className="left">
            {analysisData
              ? `${analysisData.estimated_questions} questions queued · weighted toward your weakest concepts.`
              : "Analysis in progress…"}
          </div>
          <div className="row">
            <button className="btn btn-ghost">Edit focus</button>
            <button className="btn btn-primary" onClick={onBegin} disabled={!analysisData}>
              Begin Learning <span className="kbd">↵</span>
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Learning                                                            */
/* ------------------------------------------------------------------ */
function LearningPanel({ active, onFinish }) {
  const [answer, setAnswer] = useState("");
  const [submitted, setSubmitted] = useState(false);
  const [questionsDone, setQuestionsDone] = useState(3);
  const taRef = useRef(null);

  useEffect(() => {
    if (!active) { setAnswer(""); setSubmitted(false); }
  }, [active]);

  const handleSubmit = () => {
    if (!answer.trim() || submitted) return;
    setSubmitted(true);
  };

  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
        handleSubmit();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [answer, submitted]);

  const progressPct = ((questionsDone + (submitted ? 1 : 0)) / QUESTION.total) * 100;

  return (
    <section className={`panel ${active ? "active" : ""}`} aria-hidden={!active}>
      <div className="eyebrow">Step 03 · Prove you own it</div>

      <div className="session-bar">
        <div className="label">Question <b>{QUESTION.num}</b> of {QUESTION.total}</div>
        <div className="bar" style={{flex: 1, maxWidth: 280, height: 6, background: "var(--bg-2)", borderRadius: 3}}>
          <i style={{ width: `${progressPct}%`, display:"block", height:"100%", background:"var(--accent)", borderRadius: 3, transition:"width .4s ease" }} />
        </div>
        <div className="time">
          <span className="dot" /> session 04:18 · streak 2
        </div>
      </div>

      <div className="qcard">
        <div className="qcard-head">
          <div className="left">
            <span className="num">Q{String(QUESTION.num).padStart(2, "0")}</span>
            <span className="topic">{QUESTION.topic}</span>
          </div>
          <div className="diff">
            difficulty
            <span className="pips">
              {[0,1,2,3].map(i => <span key={i} className={`pip ${i < QUESTION.difficulty ? "on" : ""}`} />)}
            </span>
          </div>
        </div>
        <div className="qcard-body">
          <p className="prompt">{QUESTION.prompt}</p>
          <p className="prompt-sub">{QUESTION.promptSub}</p>

          <div className="code">
            <div className="code-head">
              <span className="file"><span className="path">{QUESTION.file}</span>{QUESTION.filename}</span>
              <span className="lang">{QUESTION.lang}</span>
            </div>
            <pre>{QUESTION.code.map((row, i) => (
              <span key={i} className={row.hi ? "hi" : ""}>
                <span className="ln">{row.ln}</span>
                <span dangerouslySetInnerHTML={{__html: row.html || " "}} />
                {"\n"}
              </span>
            ))}</pre>
          </div>

          <div className="answer-area">
            <textarea
              ref={taRef}
              className="textarea mono"
              placeholder={"// Type your answer. Plain English is fine; pseudo-code is great."}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              disabled={submitted}
            />
            <div className="answer-toolbar">
              <div className="pills">
                <span className="pill active">Plain text</span>
                <span className="pill">Code block</span>
                <span className="pill">Mark unsure</span>
              </div>
              <span>
                <span className="kbd" style={{padding:"2px 5px", border:"1px solid var(--border)", borderRadius:3, color:"var(--text-3)"}}>⌘↵</span>
                {" "}to submit
              </span>
            </div>
          </div>

          <div className={`feedback ${submitted ? "show" : ""}`}>
            <div className="fb-head">
              <span className={`verdict ${QUESTION.feedback.verdict}`}>
                {QUESTION.feedback.verdict === "partial" ? "⚠  Close, but missing detail" : "✓  Correct"}
              </span>
              <span className="grade">{QUESTION.feedback.grade}</span>
            </div>
            <div className="fb-body">
              <h5>// CLAUDE'S READ</h5>
              {QUESTION.feedback.paragraphs.map((p, i) => (
                <p key={i} dangerouslySetInnerHTML={{__html: p}} />
              ))}
              <div className="ref">
                <b>see</b> {QUESTION.feedback.reference.file} · {QUESTION.feedback.reference.line}
              </div>
            </div>
          </div>

          <div className="footer-bar">
            <div className="left">
              {submitted
                ? <>Logged. <b>3 right</b> · <b>1 partial</b> so far.</>
                : <>Take your time. There's no penalty for getting it wrong.</>
              }
            </div>
            <div className="row">
              <button className="btn btn-ghost">Skip</button>
              {submitted
                ? <button className="btn btn-primary" onClick={() => { setQuestionsDone(QUESTION.total - 1); onFinish(); }}>
                    Continue <span className="kbd">↵</span>
                  </button>
                : <button className="btn btn-primary" onClick={handleSubmit} disabled={!answer.trim()}>
                    Submit answer <span className="kbd">⌘↵</span>
                  </button>
              }
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* Results                                                             */
/* ------------------------------------------------------------------ */
function ResultsPanel({ active, project, onAgain, onReset }) {
  const pct = Math.round((RESULTS.score / RESULTS.total) * 100);
  return (
    <section className={`panel ${active ? "active" : ""}`} aria-hidden={!active}>
      <div className="eyebrow">Step 04 · The honest verdict</div>
      <h1>You own most of <span className="sub">{project || "your project"}</span> — but not all of it.</h1>
      <p className="lede">
        You answered <b>{RESULTS.score} of {RESULTS.total}</b> cleanly. Two concepts came back fuzzy.
        Here's exactly where to go back to the code.
      </p>

      <div className="result-hero">
        <div className="donut" style={{"--p": pct}}>
          <div>
            <div className="score"><b>{RESULTS.score}</b><span className="sl">/</span>{RESULTS.total}</div>
            <div className="label">{pct}% understood</div>
          </div>
        </div>
        <div className="meta">
          <h2>Solid foundation, two soft spots.</h2>
          <p>Your reducer and rollback logic are watertight. Streaming and the auth refresh path
            are where Claude made calls you'd struggle to defend in code review.</p>
          <div className="tags">
            <span className="tag">14 questions</span>
            <span className="tag">6 concepts</span>
            <span className="tag">{RESULTS.time}</span>
            <span className="tag">streak {RESULTS.longestStreak}</span>
          </div>
        </div>
        <div className="ministats">
          <div className="ms"><span className="v">{RESULTS.time}</span>session time</div>
          <div className="ms"><span className="v">{RESULTS.topicsCovered}</span>concepts covered</div>
          <div className="ms"><span className="v">{RESULTS.longestStreak} in a row</span>longest streak</div>
        </div>
      </div>

      <div className="result-cols">
        <div className="result-col good">
          <header>
            <h4><span className="gl">✓</span>Understood well</h4>
            <span className="ct">{RESULTS.understood.length} concepts</span>
          </header>
          {RESULTS.understood.map((t, i) => (
            <div className="topic" key={i}>
              <div className="t-name"><b>{t.name}</b><span className="sub">{t.sub}</span></div>
              <div className="t-score">
                <span className="t-bar"><i style={{width: `${t.pct}%`}} /></span>
                {t.pct}%
              </div>
            </div>
          ))}
        </div>
        <div className="result-col weak">
          <header>
            <h4><span className="gl">!</span>Needs more work</h4>
            <span className="ct">{RESULTS.weak.length} concepts</span>
          </header>
          {RESULTS.weak.map((t, i) => (
            <div className="topic" key={i}>
              <div className="t-name"><b>{t.name}</b><span className="sub">{t.sub}</span></div>
              <div className="t-score">
                <span className="t-bar"><i style={{width: `${t.pct}%`}} /></span>
                {t.pct}%
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="recommend">
        <div>
          <h4>Recommended next session</h4>
          <p>6 questions on streaming backpressure and the token refresh race — about 5 minutes.</p>
        </div>
        <div className="actions">
          <button className="btn btn-ghost" onClick={onReset}>New project</button>
          <button className="btn" onClick={() => {}}>Export report</button>
          <button className="btn btn-primary" onClick={onAgain}>
            Study Again <span className="kbd">↵</span>
          </button>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/* App                                                                 */
/* ------------------------------------------------------------------ */
function App() {
  const [panel, setPanel] = useState("upload");
  const [project, setProject] = useState("acme-chat-app");
  const [files, setFiles] = useState(MOCK_FILES);
  const [sessionId, setSessionId] = useState(null);

  return (
    <div className="app">
      <TopBar panel={panel} projectName={project} />
      <main>
        <div className="stage">
          <UploadPanel
            active={panel === "upload"}
            project={project}
            setProject={setProject}
            files={files}
            setFiles={setFiles}
            onStart={(sid) => { setSessionId(sid); setPanel("analysis"); }}
          />
          <AnalysisPanel
            active={panel === "analysis"}
            project={project}
            sessionId={sessionId}
            onBegin={() => setPanel("learning")}
          />
          <LearningPanel
            active={panel === "learning"}
            onFinish={() => setPanel("results")}
          />
          <ResultsPanel
            active={panel === "results"}
            project={project}
            onAgain={() => setPanel("learning")}
            onReset={() => setPanel("upload")}
          />
        </div>
      </main>
      <div className="appfoot">
        <div className="left">
          <span className="ok">✓</span>
          <span>local · nothing leaves your machine until you press analyze</span>
          <span>·</span>
          <span>v0.4.2-alpha</span>
        </div>
        <div className="right">
          <span>docs</span>
          <span>shortcuts</span>
          <span>feedback</span>
        </div>
      </div>
    </div>
  );
}

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(<App />);
