import { useState } from "react";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  ClipboardList,
  Clock,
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
  Stethoscope,
  User,
} from "lucide-react";
import { askDocumentChat } from "../services/api";

const RELIABILITY_STYLES = {
  reliable: { cls: "is-good", label: "Confirmed Reading" },
  needs_verification: { cls: "is-warn", label: "Confirm With Doctor" },
  unclear: { cls: "is-flag", label: "Unclear — Ask Doctor" },
};

const RANGE_LABELS = {
  within_report_range: { cls: "is-good", text: "Normal (Within Range)" },
  below_report_range: { cls: "is-flag", text: "Low (Below Range)" },
  above_report_range: { cls: "is-flag", text: "High (Above Range)" },
  range_not_provided: { cls: "is-neutral", text: "Recorded Value" },
  invalid_range: { cls: "is-warn", text: "Check Printed Range" },
  unknown: { cls: "is-warn", text: "Needs Verification" },
};

function getMedicineFormLabel(name = "") {
  const lower = name.trim().toLowerCase();
  if (/^inj\.?\b/.test(lower)) return "Injection";
  if (/^tab\.?\b/.test(lower)) return "Tablet";
  if (/^cap\.?\b/.test(lower)) return "Capsule";
  if (/^(syp|syrup)\b/.test(lower)) return "Syrup / Liquid";
  if (/^drops?\b/.test(lower)) return "Drops";
  if (/^(gel|cream|oint)\b/.test(lower)) return "Topical";
  return "Medicine";
}

function formatTimingFriendly(frequency, instructions) {
  const freq = (frequency || "").trim();
  const instr = (instructions || "").trim();
  const combined = `${freq} ${instr}`.toLowerCase();

  if (!freq && !instr) return "Ask doctor or pharmacist";
  if (/\bstat\b/.test(combined)) {
    const route = /\bi\/?m\b/.test(combined)
      ? " (via muscle injection)"
      : /\bi\/?v\b/.test(combined)
        ? " (via IV injection)"
        : "";
    return `Right away — Single dose${route}${freq ? ` (${freq})` : ""}`;
  }
  if (/\bbbf\b|\bbefore\s*breakfast\b/.test(combined)) {
    return `Before breakfast${freq ? ` (${freq})` : ""}`;
  }
  if (/\bb\/?f\b|\bac\b|\bbefore\s*food\b/.test(combined)) {
    return `Before meals${freq ? ` (${freq})` : ""}`;
  }
  if (/\ba\/?f\b|\bpc\b|\bafter\s*food\b/.test(combined)) {
    return `After meals${freq ? ` (${freq})` : ""}`;
  }
  if (/^(od|1-0-0|once daily)$/i.test(freq)) return `Once a day (${freq})`;
  if (/^(bd|bid|1-0-1|2-2|twice daily)$/i.test(freq)) {
    return `Twice a day — Morning & Night (${freq})`;
  }
  if (/^(tds|tid|1-1-1|thrice daily)$/i.test(freq)) {
    return `3 times a day (${freq})`;
  }
  if (/^(hs|0-0-1)$/i.test(freq)) return `At bedtime (${freq})`;
  if (/\bsos\b/i.test(freq)) return `Only when needed (${freq})`;
  return freq || instr;
}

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
  const meta = analysis.metadata || {};
  const tests = analysis.tests || [];
  const medicines = analysis.medicines || [];
  const diagrams = analysis.diagrams || [];
  const advisedTests = meta.advised_tests || [];
  const complaints = meta.chief_complaints || [];
  const qualityWarnings = analysis.quality_summary?.warnings || [];
  const allWarnings = [...new Set([...(analysis.warnings || []), ...qualityWarnings])];

  const doctorDisplay =
    [meta.doctor_name, meta.clinic_name].filter(Boolean).join(" • ") || null;
  const patientDisplay = meta.patient_name
    ? `${meta.patient_name}${meta.patient_age_sex ? ` (${meta.patient_age_sex})` : ""}`
    : meta.patient_age_sex || null;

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

      {/* Senior-Friendly Visit Overview Banner */}
      <div className="visit-overview-card">
        <div className="finding-row-head" style={{ marginBottom: 10 }}>
          <strong style={{ fontSize: 16 }}>Prescription &amp; Visit Overview</strong>
          <span className="mint-pill">
            {analysis.provider} • {analysis.document_type.replace("_", " ")}
          </span>
        </div>

        {(patientDisplay || doctorDisplay || meta.document_date || complaints.length > 0) && (
          <div className="visit-meta-grid">
            {patientDisplay && (
              <div className="visit-meta-tile">
                <span className="visit-meta-label">
                  <User size={13} /> Patient Name
                </span>
                <strong>{patientDisplay}</strong>
              </div>
            )}
            {doctorDisplay && (
              <div className="visit-meta-tile">
                <span className="visit-meta-label">
                  <Stethoscope size={13} /> Doctor &amp; Clinic
                </span>
                <strong>{doctorDisplay}</strong>
              </div>
            )}
            {meta.document_date && (
              <div className="visit-meta-tile">
                <span className="visit-meta-label">
                  <Calendar size={13} /> Visit Date
                </span>
                <strong>{meta.document_date}</strong>
              </div>
            )}
            {complaints.length > 0 && (
              <div className="visit-meta-tile">
                <span className="visit-meta-label">
                  <ClipboardList size={13} /> Health Reason / Symptoms
                </span>
                <strong>{complaints.join(", ")}</strong>
              </div>
            )}
          </div>
        )}

        <p className="summary-easy-text">{summaryText}</p>
      </div>

      {allWarnings.length > 0 && (
        <div className="alert-clay-banner" role="status">
          <AlertTriangle size={16} style={{ flexShrink: 0 }} />
          <span>{allWarnings.join(" • ")}</span>
        </div>
      )}

      {/* Tests Recommended by Doctor (Advised Orders) */}
      {advisedTests.length > 0 && (
        <div className="advised-tests-card">
          <div className="field-label" style={{ marginBottom: 8 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <ClipboardList size={15} color="var(--emerald)" />
              <strong>Tests Recommended to Get Done ({advisedTests.length})</strong>
            </span>
          </div>
          <div className="tag-cloud">
            {advisedTests.map((tName) => (
              <span key={tName} className="skill-tag-emerald">
                <CheckCircle2 size={13} />
                <span>{tName}</span>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Measured Vitals & Lab Tests Grid */}
      {tests.length > 0 && (
        <div className="structured-findings-stack">
          <div className="field-label" style={{ marginBottom: 0 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <FlaskConical size={16} color="var(--emerald)" />
              <strong>Measured Vitals &amp; Test Values ({tests.length})</strong>
            </span>
          </div>

          <div className="vitals-readout-grid">
            {(compact ? tests.slice(0, 4) : tests).map((item, idx) => {
              const key = `test-${idx}`;
              const rangeMeta = RANGE_LABELS[item.range_status] || RANGE_LABELS.unknown;
              const valueStr =
                item.value !== null && item.value !== undefined
                  ? `${item.value} ${item.unit || ""}`.trim()
                  : "Unclear — Ask doctor";

              return (
                <div
                  key={key}
                  className={`vital-easy-tile finding-row-card ${
                    activeBoxKey === key ? "is-highlighted" : ""
                  }`}
                  onMouseEnter={() => onSelectBox?.(key)}
                  onClick={() => onSelectBox?.(key)}
                >
                  <div className="vital-easy-name">{item.name}</div>
                  <div className="vital-easy-value">{valueStr}</div>
                  <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginTop: 6 }}>
                    <span className={`badge-reliability ${rangeMeta.cls}`}>
                      {rangeMeta.text}
                    </span>
                    {item.reference_range?.raw_text && (
                      <span className="mint-pill">
                        Ref: {item.reference_range.raw_text}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Senior-Friendly Medicine Schedule Cards */}
      {medicines.length > 0 && (
        <div className="structured-findings-stack">
          <div className="field-label" style={{ marginBottom: 0 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <Pill size={16} color="var(--terracotta)" />
              <strong>Your Medicines Schedule ({medicines.length})</strong>
            </span>
          </div>

          {(compact ? medicines.slice(0, 3) : medicines).map((med, idx) => {
            const key = `med-${idx}`;
            const formLabel = getMedicineFormLabel(med.name || "");
            const timingFriendly = formatTimingFriendly(med.frequency, med.instructions);
            const medTranslation =
              translatedResult?.medicine_explanations?.[idx] || null;

            return (
              <div
                key={key}
                className={`med-senior-card finding-row-card ${
                  activeBoxKey === key ? "is-highlighted" : ""
                }`}
                onMouseEnter={() => onSelectBox?.(key)}
                onClick={() => onSelectBox?.(key)}
              >
                <div className="med-senior-top">
                  <div className="med-number-badge">{idx + 1}</div>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div className="med-title-row">
                      <strong className="med-large-name">
                        {med.name || "Medicine Name Unclear — Verify Paper"}
                      </strong>
                      <span className="mint-pill">{formLabel}</span>
                    </div>
                    {med.generic_composition && (
                      <div className="med-purpose-line">
                        Used for / Contains: <strong>{med.generic_composition}</strong>
                        {med.category ? ` (${med.category})` : ""}
                      </div>
                    )}
                  </div>
                  <span
                    className={`badge-reliability ${
                      med.agreement === "mismatch"
                        ? "is-flag"
                        : med.agreement === "matched"
                          ? "is-good"
                          : "is-warn"
                    }`}
                  >
                    {med.agreement === "mismatch"
                      ? "Check Spelling"
                      : med.agreement === "matched"
                        ? "Matched"
                        : "Verify"}
                  </span>
                </div>

                {/* Clear 3-Column Visual Dose Schedule */}
                <div className="med-schedule-grid">
                  <div className="med-schedule-cell">
                    <span className="med-cell-label">How Much (Dose)</span>
                    <strong className="med-cell-val">
                      {med.dosage || "Confirm with doctor"}
                    </strong>
                  </div>
                  <div className="med-schedule-cell">
                    <span className="med-cell-label">
                      <Clock size={12} /> When to Take
                    </span>
                    <strong className="med-cell-val">{timingFriendly}</strong>
                  </div>
                  <div className="med-schedule-cell">
                    <span className="med-cell-label">How Many Days</span>
                    <strong className="med-cell-val">
                      {med.duration || "As advised by doctor"}
                    </strong>
                  </div>
                </div>

                {(med.instructions || med.abbreviation_notes?.length > 0 || medTranslation) && (
                  <div className="med-notes-strip">
                    {med.instructions && (
                      <div>
                        <strong>Special Note:</strong> {med.instructions}
                      </div>
                    )}
                    {medTranslation && (
                      <div style={{ marginTop: 3 }}>{medTranslation}</div>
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
                  </div>
                )}

                {med.agreement === "mismatch" && (med.pass1_reading || med.pass2_reading) && (
                  <p className="finding-row-meta" style={{ marginTop: 8 }}>
                    Unclear handwriting — Pass 1 read:{" "}
                    <code>{med.pass1_reading || "—"}</code> vs Pass 2 read:{" "}
                    <code>{med.pass2_reading || "—"}</code>
                  </p>
                )}
              </div>
            );
          })}

          {compact && medicines.length > 3 && (
            <div className="selected-lang-chip">
              <CheckCircle2 size={14} />
              <span>
                Showing first 3 of {medicines.length} medicines. Click{" "}
                <strong>Full Report &amp; Chat</strong> above to view all{" "}
                {medicines.length}.
              </span>
            </div>
          )}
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
