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
  Stethoscope,
  User,
} from "lucide-react";
import {
  formatTimingLocalized,
  getMedicineFormLocalized,
  getReportLabels,
  normalizeReportLangCode,
} from "../i18n/reportLabels";
import { askDocumentChat } from "../services/api";

const RANGE_CLASSES = {
  within_report_range: "is-good",
  below_report_range: "is-flag",
  above_report_range: "is-flag",
  range_not_provided: "is-neutral",
  invalid_range: "is-warn",
  unknown: "is-warn",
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
  uiLabelsOverride = null,
}) {
  if (!analysis) return null;

  const activeLang = normalizeReportLangCode(
    translatedResult?.target_language_code ||
      translatedResult?.target_language ||
      analysis.language ||
      targetLanguageCode ||
      "en"
  );
  const uiOverride =
    translatedResult?.ui_labels || analysis.ui_labels || uiLabelsOverride || null;
  const labels = getReportLabels(activeLang, uiOverride);

  const summaryText =
    translatedResult?.translated_summary || analysis.summary || labels.noSummaryReturned;
  const meta = analysis.metadata || {};
  const tests = analysis.tests || [];
  const medicines = analysis.medicines || [];
  const diagrams = analysis.diagrams || [];
  const advisedTests =
    (translatedResult?.translated_advised_tests?.length
      ? translatedResult.translated_advised_tests
      : meta.advised_tests) || [];
  const complaints =
    (translatedResult?.translated_complaints?.length
      ? translatedResult.translated_complaints
      : meta.chief_complaints) || [];
  const rawDisclaimer =
    translatedResult?.translated_disclaimer || analysis.disclaimer || "";
  const disclaimerText =
    activeLang !== "en" && /^Informational assistance only\./i.test(rawDisclaimer)
      ? labels.verifiedDisclaimer
      : rawDisclaimer;
  const docTypeLabel =
    labels.documentTypes?.[analysis.document_type] ||
    analysis.document_type.replace("_", " ");
  const qualityWarnings = analysis.quality_summary?.warnings || [];
  const allWarnings = [...new Set([...(analysis.warnings || []), ...qualityWarnings])];

  const doctorDisplay =
    [meta.doctor_name, meta.clinic_name].filter(Boolean).join(" • ") || null;
  const patientDisplay = meta.patient_name
    ? `${meta.patient_name}${meta.patient_age_sex ? ` (${meta.patient_age_sex})` : ""}`
    : meta.patient_age_sex || null;

  return (
    <div
      dir={labels.isRtl ? "rtl" : "ltr"}
      style={{ display: "flex", flexDirection: "column", gap: 14 }}
    >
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
              {labels.explanationLanguage}
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
            <select
              value={targetLanguageCode}
              onChange={(e) => onChangeTargetLanguage?.(e.target.value)}
              aria-label={labels.explanationLanguage}
              style={{
                padding: "6px 10px",
                borderRadius: 10,
                border: "1px solid var(--border)",
                background: "var(--bg-card)",
                color: "var(--text-primary)",
                fontSize: 13,
              }}
            >
              {availableLanguages.map((lang) => (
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
                  <span>{labels.translating}</span>
                </>
              ) : (
                <span>{labels.translateSafely}</span>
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
          <strong style={{ fontSize: 16 }}>{labels.visitOverviewTitle}</strong>
          <span className="mint-pill">
            {analysis.provider} • {docTypeLabel}
          </span>
        </div>

        {(patientDisplay || doctorDisplay || meta.document_date || complaints.length > 0) && (
          <div className="visit-meta-grid">
            {patientDisplay && (
              <div className="visit-meta-tile">
                <span className="visit-meta-label">
                  <User size={13} /> {labels.patientName}
                </span>
                <strong>{patientDisplay}</strong>
              </div>
            )}
            {doctorDisplay && (
              <div className="visit-meta-tile">
                <span className="visit-meta-label">
                  <Stethoscope size={13} /> {labels.doctorClinic}
                </span>
                <strong>{doctorDisplay}</strong>
              </div>
            )}
            {meta.document_date && (
              <div className="visit-meta-tile">
                <span className="visit-meta-label">
                  <Calendar size={13} /> {labels.visitDate}
                </span>
                <strong>{meta.document_date}</strong>
              </div>
            )}
            {complaints.length > 0 && (
              <div className="visit-meta-tile">
                <span className="visit-meta-label">
                  <ClipboardList size={13} /> {labels.healthReasonSymptoms}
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
              <strong>{labels.advisedTestsTitle(advisedTests.length)}</strong>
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
              <strong>{labels.measuredVitalsTitle(tests.length)}</strong>
            </span>
          </div>

          <div className="vitals-readout-grid">
            {(compact ? tests.slice(0, 4) : tests).map((item, idx) => {
              const key = `test-${idx}`;
              const rangeCls = RANGE_CLASSES[item.range_status] || RANGE_CLASSES.unknown;
              const rangeText =
                labels.rangeLabels?.[item.range_status] || labels.rangeLabels.unknown;
              const valueStr =
                item.value !== null && item.value !== undefined
                  ? `${item.value} ${item.unit || ""}`.trim()
                  : labels.unclearAskDoctor;
              const testExplanation =
                translatedResult?.test_explanations?.[idx] ||
                (activeLang !== "en" ? item.explanation : null);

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
                    <span className={`badge-reliability ${rangeCls}`}>
                      {rangeText}
                    </span>
                    {item.reference_range?.raw_text && (
                      <span className="mint-pill">
                        {labels.refLabel} {item.reference_range.raw_text}
                      </span>
                    )}
                  </div>
                  {testExplanation && (
                    <p className="finding-row-meta" style={{ marginTop: 8 }}>
                      {testExplanation}
                    </p>
                  )}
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
              <strong>{labels.medicinesScheduleTitle(medicines.length)}</strong>
            </span>
          </div>

          {(compact ? medicines.slice(0, 3) : medicines).map((med, idx) => {
            const key = `med-${idx}`;
            const formLabel = getMedicineFormLocalized(med.name || "", activeLang, uiOverride);
            const medInstructions =
              translatedResult?.translated_medicine_instructions?.[idx] ?? med.instructions;
            const timingFriendly = formatTimingLocalized(
              med.frequency,
              medInstructions,
              activeLang,
              uiOverride
            );
            const medCategory =
              translatedResult?.translated_medicine_categories?.[idx] ?? med.category;
            const medNotes =
              (translatedResult?.translated_abbreviation_notes?.[idx]?.length
                ? translatedResult.translated_abbreviation_notes[idx]
                : med.abbreviation_notes) || [];
            const medTranslation =
              translatedResult?.medicine_explanations?.[idx] ||
              (activeLang !== "en" ? med.explanation : null);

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
                        {med.name || labels.medicineNameUnclear}
                      </strong>
                      <span className="mint-pill">{formLabel}</span>
                    </div>
                    {med.generic_composition && (
                      <div className="med-purpose-line">
                        {labels.usedForContains} <strong>{med.generic_composition}</strong>
                        {medCategory ? ` (${medCategory})` : ""}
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
                      ? labels.agreementBadges.mismatch
                      : med.agreement === "matched"
                        ? labels.agreementBadges.matched
                        : labels.agreementBadges.verify}
                  </span>
                </div>

                {/* Clear 3-Column Visual Dose Schedule */}
                <div className="med-schedule-grid">
                  <div className="med-schedule-cell">
                    <span className="med-cell-label">{labels.howMuchDose}</span>
                    <strong className="med-cell-val">
                      {med.dosage || labels.confirmWithDoctor}
                    </strong>
                  </div>
                  <div className="med-schedule-cell">
                    <span className="med-cell-label">
                      <Clock size={12} /> {labels.whenToTake}
                    </span>
                    <strong className="med-cell-val">{timingFriendly}</strong>
                  </div>
                  <div className="med-schedule-cell">
                    <span className="med-cell-label">{labels.howManyDays}</span>
                    <strong className="med-cell-val">
                      {med.duration || labels.asAdvisedByDoctor}
                    </strong>
                  </div>
                </div>

                {(medInstructions || medNotes.length > 0 || medTranslation) && (
                  <div className="med-notes-strip">
                    {medInstructions && (
                      <div>
                        <strong>{labels.specialNote}</strong> {medInstructions}
                      </div>
                    )}
                    {medTranslation && (
                      <div style={{ marginTop: 3 }}>{medTranslation}</div>
                    )}
                    {medNotes.length > 0 && (
                      <div className="tag-cloud" style={{ marginTop: 6 }}>
                        {medNotes.map((note) => (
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
                    {labels.unclearHandwritingPrefix}{" "}
                    <code>{med.pass1_reading || "—"}</code> {labels.vsPass2Read}{" "}
                    <code>{med.pass2_reading || "—"}</code>
                  </p>
                )}
              </div>
            );
          })}

          {compact && medicines.length > 3 && (() => {
            const [beforeBtn, btnText, afterBtn] = labels.getShowingFirstParts(
              3,
              medicines.length
            );
            return (
              <div className="selected-lang-chip">
                <CheckCircle2 size={14} />
                <span>
                  {beforeBtn}
                  {btnText && <strong>{btnText}</strong>}
                  {afterBtn}
                </span>
              </div>
            );
          })()}
        </div>
      )}

      {/* Diagrams */}
      {diagrams.length > 0 && (
        <div className="structured-findings-stack">
          <div className="field-label" style={{ marginBottom: 0 }}>
            <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <ImageIcon size={15} color="var(--coral)" />
              <strong>{labels.diagramsTitle(diagrams.length)}</strong>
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
                    <span className="mint-pill">{labels.pageBadge(diag.page_number)}</span>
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
                      {labels.aiRedrawnCaption}
                    </div>
                    <div
                      className="diagram-redraw-stage"
                      dangerouslySetInnerHTML={{ __html: diag.redrawn_svg }}
                    />
                  </div>
                )}

                {diag.relationships?.length > 0 && (
                  <p className="finding-row-meta" style={{ marginTop: 6 }}>
                    {labels.connectionsLabel} {diag.relationships.join(" • ")}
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
          <strong>{labels.safetyVerificationLabel}</strong> {disclaimerText}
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
  uiLabelsOverride = null,
}) {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [isSending, setIsSending] = useState(false);
  const [chatError, setChatError] = useState("");

  if (!analysis) return null;

  const activeChatLang = normalizeReportLangCode(languageCode || analysis.language || "en");
  const labels = getReportLabels(activeChatLang, uiLabelsOverride || analysis.ui_labels);
  const quickPrompts = labels.quickPrompts;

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
    <div className="clay-card doc-chat-card" dir={labels.isRtl ? "rtl" : "ltr"}>
      <div className="card-header-row" style={{ marginBottom: 6 }}>
        <div className="card-title-group">
          <MessageCircle size={20} color="var(--terracotta)" />
          <h3>{labels.askQuestionsTitle}</h3>
        </div>
        <span className="mint-pill">{labels.groundedOnlyBadge}</span>
      </div>
      <p style={{ fontSize: 13, color: "var(--text-muted)" }}>
        {labels.chatSafetySubtext}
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
                  {labels.groundedIn} {m.groundedFields.join(", ")}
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
            placeholder={labels.chatPlaceholder}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            aria-label={labels.askQuestionsTitle}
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
              <span>{labels.checking}</span>
            </>
          ) : (
            <>
              <Send size={15} />
              <span>{labels.askButton}</span>
            </>
          )}
        </button>
      </form>
    </div>
  );
}
