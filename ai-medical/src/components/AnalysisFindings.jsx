import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FlaskConical,
  Image as ImageIcon,
  Languages,
  Loader2,
  MessageCircle,
  Pill,
  RefreshCw,
  Send,
  ShieldAlert,
} from "lucide-react";
import { askDocumentChat } from "../services/api";

const RELIABILITY_STYLES = {
  reliable: { cls: "is-good", label: "Readable / Matched" },
  needs_verification: { cls: "is-warn", label: "Needs Verification" },
  unclear: { cls: "is-flag", label: "Unclear / Flagged" },
};

const RANGE_LABELS = {
  within_report_range: { cls: "is-good", text: "Within Report Range" },
  below_report_range: { cls: "is-flag", text: "Below Report Range" },
  above_report_range: { cls: "is-flag", text: "Above Report Range" },
  range_not_provided: { cls: "is-warn", text: "No Reference Range Printed" },
  invalid_range: { cls: "is-warn", text: "Invalid Range" },
  unknown: { cls: "is-warn", text: "Check Unit / Value" },
};

/**
 * Displays honest, actionable feedback when FastAPI returns an error or
 * when the backend Vision AI key/server is not configured yet.
 */
export function ProviderErrorCard({ error, onRetry }) {
  if (!error) return null;

  const isProviderMissing = error.code === "vision_provider_not_configured";
  const validated = error.validatedDocument;

  return (
    <div className="provider-notice-card" role="alert">
      <div className="provider-notice-header">
        <div>
          <h4>
            {isProviderMissing
              ? "Document Validated — Configure Vision AI to Run Extraction"
              : "Backend Request Notice"}
          </h4>
          <p>{error.message}</p>
        </div>
        {onRetry && (
          <button
            type="button"
            className="btn-clay-secondary"
            onClick={onRetry}
            style={{ flexShrink: 0 }}
          >
            <RefreshCw size={14} />
            <span>Retry</span>
          </button>
        )}
      </div>

      {validated && (
        <div className="tag-cloud">
          <span className="skill-tag-emerald">
            <CheckCircle2 size={13} />
            <span>Validated: {validated.filename}</span>
          </span>
          <span className="mint-pill">
            {validated.detected_mime} • {validated.page_count} page(s)
          </span>
        </div>
      )}

      {isProviderMissing && (
        <div className="next-step-box" style={{ marginTop: 4 }}>
          <strong>How to enable live Vision AI:</strong> Set{" "}
          <code>GEMINI_API_KEY</code> in <code>backend/.env</code> (for
          synthetic demos) or set <code>VISION_PROVIDER=ollama</code> with a
          local <code>qwen3-vl:4b</code> server, then restart FastAPI and click{" "}
          <strong>Retry</strong>.
        </div>
      )}
    </div>
  );
}

/**
 * Displays extracted lab tests, prescription medicines, diagram blocks,
 * quality warnings, and translated summaries cleanly without fabricating data.
 */
export function StructuredFindingsView({
  analysis,
  translatedResult = null,
  compact = false,
  activeBoxKey = null,
  onSelectBox,
  onTranslateLanguage,
  isTranslating = false,
  translateError = "",
  targetLanguageCode = "en",
  availableLanguages = [],
  onChangeTargetLanguage,
}) {
  if (!analysis) return null;

  const summaryText =
    translatedResult?.translated_summary || analysis.summary || "No summary returned.";
  const tests = analysis.tests || [];
  const medicines = analysis.medicines || [];
  const diagrams = analysis.diagrams || [];
  const qualityWarnings = analysis.quality_summary?.warnings || [];
  const allWarnings = [...new Set([...(analysis.warnings || []), ...qualityWarnings])];

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Re-translation Controls (Full view) */}
      {!compact && onTranslateLanguage && (
        <div
          className="clay-sub-strip"
          style={{
            display: "flex",
            flexWrap: "wrap",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 10,
            padding: "10px 14px",
            borderRadius: 14,
            background: "var(--surface-elevated)",
            border: "1px solid var(--border)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Languages size={16} color="var(--terracotta)" />
            <span style={{ fontSize: 13, fontWeight: 700 }}>
              Explanation Language
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <select
              value={targetLanguageCode}
              onChange={(e) => onChangeTargetLanguage?.(e.target.value)}
              aria-label="Translate explanation language"
              style={{
                padding: "6px 10px",
                borderRadius: 10,
                border: "1px solid var(--border)",
                background: "var(--bg-card)",
                color: "var(--text-primary)",
                fontSize: 13,
              }}
            >
              {availableLanguages.slice(0, 12).map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.name} ({lang.nativeName})
                </option>
              ))}
            </select>

            <button
              type="button"
              className="btn-clay-secondary"
              disabled={isTranslating}
              onClick={() => onTranslateLanguage(targetLanguageCode)}
            >
              {isTranslating ? (
                <>
                  <Loader2 size={14} className="spin-icon" />
                  <span>Translating...</span>
                </>
              ) : (
                <span>Translate Safely</span>
              )}
            </button>
          </div>
        </div>
      )}

      {translateError && (
        <div className="alert-clay-banner" role="alert">
          <AlertTriangle size={15} />
          <span>{translateError}</span>
        </div>
      )}

      {translatedResult?.preserved_notice && (
        <div className="selected-lang-chip">
          <CheckCircle2 size={14} />
          <span>{translatedResult.preserved_notice}</span>
        </div>
      )}

      {/* Summary & Warnings */}
      <div className="finding-row-card" style={{ cursor: "default" }}>
        <div className="finding-row-head">
          <strong style={{ fontSize: 14 }}>Patient-Friendly Summary</strong>
          <span className="mint-pill">
            {analysis.provider} • {analysis.document_type}
          </span>
        </div>
        <p className="finding-row-meta" style={{ fontSize: 13.5, color: "var(--text-primary)" }}>
          {summaryText}
        </p>
      </div>

      {allWarnings.length > 0 && (
        <div className="alert-clay-banner" role="status">
          <AlertTriangle size={16} style={{ flexShrink: 0 }} />
          <span>{allWarnings.join(" • ")}</span>
        </div>
      )}

      {/* Lab Tests */}
      {tests.length > 0 && (
        <div className="structured-findings-stack">
          <div className="field-label" style={{ marginBottom: 0 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <FlaskConical size={15} color="var(--emerald)" />
              <strong>Extracted Lab Values ({tests.length})</strong>
            </span>
          </div>

          {(compact ? tests.slice(0, 3) : tests).map((item, idx) => {
            const key = `test-${idx}`;
            const rel = RELIABILITY_STYLES[item.reliability] || RELIABILITY_STYLES.needs_verification;
            const rangeMeta = RANGE_LABELS[item.range_status] || RANGE_LABELS.unknown;
            const explanationText =
              translatedResult?.test_explanations?.[idx] || item.explanation;

            return (
              <div
                key={key}
                className={`finding-row-card ${activeBoxKey === key ? "is-highlighted" : ""}`}
                onMouseEnter={() => onSelectBox?.(key)}
                onClick={() => onSelectBox?.(key)}
              >
                <div className="finding-row-head">
                  <strong>
                    {item.name}:{" "}
                    {item.value !== null && item.value !== undefined
                      ? `${item.value} ${item.unit || ""}`.trim()
                      : "Unreadable (verify)"}
                  </strong>
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    <span className={`badge-reliability ${rangeMeta.cls}`}>
                      {rangeMeta.text}
                    </span>
                    <span className={`badge-reliability ${rel.cls}`}>{rel.label}</span>
                  </div>
                </div>
                {item.reference_range?.raw_text && (
                  <p className="finding-row-meta">
                    Report Reference: {item.reference_range.raw_text}
                  </p>
                )}
                {explanationText && <p className="finding-row-meta">{explanationText}</p>}
              </div>
            );
          })}
        </div>
      )}

      {/* Medicines */}
      {medicines.length > 0 && (
        <div className="structured-findings-stack">
          <div className="field-label" style={{ marginBottom: 0 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <Pill size={15} color="var(--terracotta)" />
              <strong>Extracted Prescription Items ({medicines.length})</strong>
            </span>
          </div>

          {(compact ? medicines.slice(0, 3) : medicines).map((med, idx) => {
            const key = `med-${idx}`;
            const rel = RELIABILITY_STYLES[med.reliability] || RELIABILITY_STYLES.needs_verification;
            const medExplanation =
              translatedResult?.medicine_explanations?.[idx] || med.explanation;

            return (
              <div
                key={key}
                className={`finding-row-card ${activeBoxKey === key ? "is-highlighted" : ""}`}
                onMouseEnter={() => onSelectBox?.(key)}
                onClick={() => onSelectBox?.(key)}
              >
                <div className="finding-row-head">
                  <strong>
                    {med.name || "Unconfirmed Medicine Name (Verify)"}
                  </strong>
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                    {med.lexicon_match && (
                      <span className="badge-reliability is-good">
                        Lexicon Matched
                      </span>
                    )}
                    <span className={`badge-reliability ${rel.cls}`}>
                      {med.agreement === "matched"
                        ? "2-Pass Agreement"
                        : med.agreement === "mismatch"
                          ? "2-Pass Mismatch (Verify)"
                          : rel.label}
                    </span>
                    <span className="badge-reliability is-warn">
                      <ShieldAlert size={11} />
                      <span>Verify with Pharmacist/Doctor</span>
                    </span>
                  </div>
                </div>
                {med.generic_composition && (
                  <p className="finding-row-meta" style={{ fontWeight: 600 }}>
                    Composition: {med.generic_composition}
                    {med.category ? ` • ${med.category}` : ""}
                  </p>
                )}
                <p className="finding-row-meta">
                  Dosage: <strong>{med.dosage || "Not confirmed"}</strong> •{" "}
                  Frequency: <strong>{med.frequency || "Not confirmed"}</strong> •{" "}
                  Duration: <strong>{med.duration || "Not confirmed"}</strong>
                </p>
                {med.instructions && (
                  <p className="finding-row-meta">
                    Instructions: <strong>{med.instructions}</strong>
                  </p>
                )}
                {(med.pass1_reading || med.pass2_reading) && med.agreement === "mismatch" && (
                  <p className="finding-row-meta">
                    Pass 1 read: <code>{med.pass1_reading || "—"}</code> • Pass 2 read:{" "}
                    <code>{med.pass2_reading || "—"}</code>
                  </p>
                )}
                {med.abbreviation_notes?.length > 0 && (
                  <div className="tag-cloud" style={{ marginTop: 6 }}>
                    {med.abbreviation_notes.map((note) => (
                      <span key={note} className="mint-pill">
                        {note}
                      </span>
                    ))}
                  </div>
                )}
                {medExplanation && <p className="finding-row-meta">{medExplanation}</p>}
              </div>
            );
          })}
        </div>
      )}

      {/* Diagrams */}
      {diagrams.length > 0 && (
        <div className="structured-findings-stack">
          <div className="field-label" style={{ marginBottom: 0 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <ImageIcon size={15} color="var(--coral)" />
              <strong>Visual Diagrams &amp; Redrawn Schematics ({diagrams.length})</strong>
            </span>
          </div>

          {diagrams.map((diag, idx) => {
            const key = `diag-${idx}`;
            const diagDesc =
              translatedResult?.diagram_descriptions?.[idx] || diag.educational_description;

            const handleDownloadSvg = (e) => {
              e.stopPropagation();
              if (!diag.redrawn_svg) return;
              const blob = new Blob([diag.redrawn_svg], { type: "image/svg+xml;charset=utf-8" });
              const url = URL.createObjectURL(blob);
              const link = document.createElement("a");
              link.href = url;
              link.download = `${(diag.title || diag.diagram_type || "diagram").toLowerCase().replace(/[^a-z0-9]+/g, "-")}.svg`;
              document.body.appendChild(link);
              link.click();
              link.remove();
              URL.revokeObjectURL(url);
            };

            return (
              <div
                key={key}
                className={`finding-row-card ${activeBoxKey === key ? "is-highlighted" : ""}`}
                onMouseEnter={() => onSelectBox?.(key)}
                onClick={() => onSelectBox?.(key)}
              >
                <div className="finding-row-head">
                  <strong>{diag.title || diag.diagram_type}</strong>
                  <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <span className="mint-pill">Page {diag.page_number}</span>
                    {!compact && diag.redrawn_svg && (
                      <button
                        type="button"
                        className="btn-clay-secondary"
                        style={{ padding: "4px 10px", fontSize: 11.5 }}
                        onClick={handleDownloadSvg}
                      >
                        <Download size={12} />
                        <span>SVG</span>
                      </button>
                    )}
                  </div>
                </div>
                {diagDesc && <p className="finding-row-meta">{diagDesc}</p>}

                {!compact && diag.redrawn_svg && (
                  <div className="diagram-redraw-card">
                    <div className="diagram-redraw-caption">
                      AI Redrawn Clarity Sketch (Educational Only)
                    </div>
                    <div
                      className="diagram-redraw-stage"
                      dangerouslySetInnerHTML={{ __html: diag.redrawn_svg }}
                    />
                  </div>
                )}

                {diag.relationships?.length > 0 && (
                  <p className="finding-row-meta" style={{ marginTop: 6 }}>
                    Connections: {diag.relationships.join(" • ")}
                  </p>
                )}

                {diag.labels?.length > 0 && (
                  <div className="tag-cloud" style={{ marginTop: 8 }}>
                    {diag.labels.map((label) => (
                      <span key={label} className="skill-tag-emerald">
                        {label}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {!compact && (
        <div className="next-step-box">
          <strong>Safety &amp; Verification Notice:</strong> {analysis.disclaimer}
        </div>
      )}
    </div>
  );
}

/**
 * Interactive grounded Q&A panel backed by POST /api/chat.
 */
export function DocumentChatPanel({
  analysis,
  languageCode = "en",
  visionProvider = "auto",
}) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [isSending, setIsSending] = useState(false);
  const [chatError, setChatError] = useState("");

  if (!analysis) return null;

  const quickPrompts = [
    "Summarize this document in simple words",
    "Which values or medicines need verification?",
    "List all visible tests or labels",
  ];

  const handleSend = async (promptText) => {
    const clean = (promptText ?? question).trim();
    if (clean.length < 2 || isSending) return;

    setChatError("");
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", text: clean }]);
    if (!promptText) setQuestion("");
    setIsSending(true);

    try {
      const res = await askDocumentChat({
        analysisId: analysis.analysis_id,
        analysisContext: analysis,
        question: clean,
        language: languageCode,
        visionProvider,
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: res.answer,
          blocked: Boolean(res.blocked_reason),
          groundedFields: res.grounded_fields || [],
          safetyNotice: res.safety_notice,
        },
      ]);
    } catch (err) {
      setChatError(err.message || "Could not answer question right now.");
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="clay-card doc-chat-card">
      <div className="card-header-row" style={{ marginBottom: 6 }}>
        <div className="card-title-group">
          <MessageCircle size={20} color="var(--terracotta)" />
          <h3>Ask Questions About This Document</h3>
        </div>
        <span className="mint-pill">Grounded Only • No Diagnosis</span>
      </div>
      <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
        Responses are strictly grounded in extracted fields. Requests for
        medical diagnosis, prescriptions, or dosage changes are automatically refused.
      </p>

      <div className="doc-chat-chips">
        {quickPrompts.map((q) => (
          <button
            key={q}
            type="button"
            className="filter-pill-btn"
            disabled={isSending}
            onClick={() => handleSend(q)}
          >
            {q}
          </button>
        ))}
      </div>

      {messages.length > 0 && (
        <div className="doc-chat-messages">
          {messages.map((m) => (
            <div
              key={m.id}
              className={`doc-chat-bubble ${m.role} ${m.blocked ? "blocked" : ""}`}
            >
              <div>{m.text}</div>
              {m.groundedFields?.length > 0 && (
                <div style={{ fontSize: 11, opacity: 0.78, marginTop: 6 }}>
                  Grounded in: {m.groundedFields.join(", ")}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {chatError && (
        <div className="alert-clay-banner" style={{ marginTop: 12 }} role="alert">
          <AlertTriangle size={15} />
          <span>{chatError}</span>
        </div>
      )}

      <form
        className="doc-chat-form"
        onSubmit={(e) => {
          e.preventDefault();
          handleSend();
        }}
      >
        <div className="clay-input-row">
          <input
            type="text"
            placeholder="Ask about a test value, medicine spelling, or unit..."
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            aria-label="Ask a question about your uploaded medical document"
          />
        </div>
        <button
          type="submit"
          className="btn-clay-primary"
          disabled={isSending || question.trim().length < 2}
        >
          {isSending ? (
            <>
              <Loader2 size={15} className="spin-icon" />
              <span>Checking...</span>
            </>
          ) : (
            <>
              <Send size={15} />
              <span>Ask</span>
            </>
          )}
        </button>
      </form>
    </div>
  );
}
