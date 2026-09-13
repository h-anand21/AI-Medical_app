import { useMemo, useState } from "react";
import languages from "./languages";
import "./App.css";

function App() {
  // =========================
  // STATE
  // =========================

  const [file, setFile] = useState(null);

  const [documentType, setDocumentType] =
    useState("Medical Report");

  // Actual selected language
  const [language, setLanguage] = useState("en");

  // Search text only
  const [languageSearch, setLanguageSearch] =
    useState("");

  const [message, setMessage] = useState("");

  const [isAnalyzing, setIsAnalyzing] =
    useState(false);

  const [analysisStarted, setAnalysisStarted] =
    useState(false);

  // =========================
  // FILTER LANGUAGES
  // =========================

  const filteredLanguages = useMemo(() => {
    const search = languageSearch.toLowerCase().trim();

    if (!search) {
      return languages;
    }

    const filtered = languages.filter((item) => {
      return (
        item.name.toLowerCase().includes(search) ||
        item.nativeName.toLowerCase().includes(search) ||
        item.code.toLowerCase().includes(search)
      );
    });

    // Always keep the currently selected language inside the dropdown.
    const selected = languages.find(
      (item) => item.code === language
    );

    if (
      selected &&
      !filtered.some((item) => item.code === selected.code)
    ) {
      return [selected, ...filtered];
    }

    return filtered;
  }, [languageSearch, language]);

  // =========================
  // SELECTED LANGUAGE
  // =========================

  const selectedLanguage = languages.find(
    (item) => item.code === language
  );

  // =========================
  // FILE UPLOAD
  // =========================

  const handleFileChange = (event) => {
    const selectedFile =
      event.target.files[0];

    setMessage("");
    setAnalysisStarted(false);

    if (!selectedFile) {
      setFile(null);
      return;
    }

    const allowedTypes = [
      "image/jpeg",
      "image/png",
      "image/webp",
      "application/pdf",
    ];

    const maxSize =
      10 * 1024 * 1024; // 10 MB

    // File type validation
    if (
      !allowedTypes.includes(
        selectedFile.type
      )
    ) {
      setFile(null);

      setMessage(
        "Please upload JPG, PNG, WEBP or PDF."
      );

      return;
    }

    // File size validation
    if (selectedFile.size > maxSize) {
      setFile(null);

      setMessage(
        "File size must be less than 10 MB."
      );

      return;
    }

    setFile(selectedFile);
  };

  // =========================
  // REMOVE FILE
  // =========================

  const removeFile = () => {
    setFile(null);
    setMessage("");
    setAnalysisStarted(false);
  };

  // =========================
  // LANGUAGE CHANGE
  // =========================

  const handleLanguageChange = (event) => {
    const selectedCode =
      event.target.value;

    // Update actual selected language
    setLanguage(selectedCode);

    // Clear search after selection
    setLanguageSearch("");

    // Remove previous messages
    setMessage("");
  };

  // =========================
  // CLEAR LANGUAGE SEARCH
  // =========================

  const clearLanguageSearch = () => {
    setLanguageSearch("");
  };

  // =========================
  // ANALYZE DOCUMENT
  // =========================

  const handleAnalyze = async () => {
    if (!file) {
      setMessage(
        "Please upload a medical document first."
      );

      return;
    }

    setMessage("");
    setIsAnalyzing(true);
    setAnalysisStarted(false);

    /*
      ==========================================
      FUTURE FASTAPI CONNECTION
      ==========================================

      Later we will replace the demo code below
      with the real backend request.

      const formData = new FormData();

      formData.append("file", file);

      formData.append(
        "document_type",
        documentType
      );

      formData.append(
        "language",
        language
      );

      const response = await fetch(
        "http://localhost:8000/analyze",
        {
          method: "POST",
          body: formData
        }
      );

      const result = await response.json();

      ==========================================
    */

    // Temporary demonstration
    setTimeout(() => {
      setIsAnalyzing(false);
      setAnalysisStarted(true);
    }, 1500);
  };

  // =========================
  // JSX
  // =========================

  return (
    <div className="app">

      {/* ================= HEADER ================= */}

      <header className="header">

        <div className="logo" aria-label="AI Medical logo">
          <svg
            className="logo-mark"
            viewBox="0 0 64 64"
            role="img"
            aria-hidden="true"
          >
            <defs>
              <linearGradient
                id="logoGradient"
                x1="8"
                y1="8"
                x2="56"
                y2="56"
                gradientUnits="userSpaceOnUse"
              >
                <stop stopColor="#dffaff" />
                <stop offset="1" stopColor="#67e8f9" />
              </linearGradient>
            </defs>
            <circle className="logo-orbit" cx="32" cy="32" r="24" />
            <path
              className="logo-heart"
              d="M32 47.5S15.5 37.6 15.5 25.4A8.4 8.4 0 0 1 32 22.2a8.4 8.4 0 0 1 16.5 3.2C48.5 37.6 32 47.5 32 47.5Z"
            />
            <path
              className="logo-pulse"
              d="M16 31.5h7.2l3.1-6.2 5.2 13.4 3.5-7.2H48"
            />
            <path
              className="logo-cross"
              d="M32 14v8M28 18h8"
            />
          </svg>
        </div>

        <div>
          <h1>
            AI Medical
          </h1>

          <p>
            Medical Report & Prescription
            Understanding System
          </p>
        </div>

      </header>

      {/* ================= MAIN ================= */}

      <main className="main">

        {/* ================= HERO ================= */}

        <section className="hero">

          <div className="ai-badge">
            ✨ Vision AI Powered
          </div>

          <h2>
            Understand Your Medical Documents
          </h2>

          <p>
            Upload a medical report or prescription
            and get the information explained in
            simple language.
          </p>

        </section>

        {/* ================= UPLOAD CARD ================= */}

        <section className="upload-card">

          <h2>
            Upload Medical Document
          </h2>

          <p className="description">
            Upload your medical report or doctor's
            prescription as an image or PDF.
          </p>

          {/* ================= FILE UPLOAD ================= */}

          <label className="upload-box">

            <div className="upload-icon">
              📄
            </div>

            <h3>
              {file
                ? file.name
                : "Choose a medical document"}
            </h3>

            <p>
              JPG, PNG, WEBP or PDF •
              Maximum 10 MB
            </p>

            <input
              type="file"
              accept=".jpg,.jpeg,.png,.webp,.pdf"
              onChange={handleFileChange}
            />

          </label>

          {/* ================= IMAGE PREVIEW ================= */}

          {file &&
            file.type.startsWith("image/") && (
              <div className="preview-container">

                <h3>
                  Document Preview
                </h3>

                <img
                  src={URL.createObjectURL(file)}
                  alt="Medical document preview"
                  className="document-preview"
                />

              </div>
            )}

          {/* ================= PDF PREVIEW ================= */}

          {file &&
            file.type ===
              "application/pdf" && (
              <div className="pdf-preview">

                <span>
                  📕
                </span>

                <div>

                  <strong>
                    PDF document selected
                  </strong>

                  <p>
                    {file.name}
                  </p>

                </div>

              </div>
            )}

          {/* ================= REMOVE FILE ================= */}

          {file && (
            <button
              type="button"
              className="remove-btn"
              onClick={removeFile}
            >
              Remove Document
            </button>
          )}

          {/* ================= DOCUMENT TYPE ================= */}

          <div className="form-group">

            <label>
              Document Type
            </label>

            <select
              value={documentType}
              onChange={(event) =>
                setDocumentType(
                  event.target.value
                )
              }
            >

              <option value="Medical Report">
                Medical Report
              </option>

              <option value="Prescription">
                Prescription
              </option>

            </select>

          </div>

          {/* ================= LANGUAGE ================= */}

          <div className="form-group">

            <label>
              Explanation Language
            </label>

            {/* SEARCH */}

            <div className="language-search">

              <span className="search-icon">
                🔍
              </span>

              <input
                type="text"
                placeholder="Search language..."
                value={languageSearch}
                onChange={(event) =>
                  setLanguageSearch(
                    event.target.value
                  )
                }
              />

              {languageSearch && (
                <button
                  type="button"
                  className="clear-search"
                  onClick={
                    clearLanguageSearch
                  }
                  aria-label="Clear language search"
                >
                  ✕
                </button>
              )}

            </div>

            {/* LANGUAGE DROPDOWN */}

            <select
              value={language}
              onChange={
                handleLanguageChange
              }
            >

              {filteredLanguages.length >
              0 ? (
                filteredLanguages.map(
                  (item) => (
                    <option
                      key={item.code}
                      value={item.code}
                    >
                      {item.name} —{" "}
                      {item.nativeName}
                    </option>
                  )
                )
              ) : (
                <option disabled>
                  No language found
                </option>
              )}

            </select>

            {/* =================
                SELECTED LANGUAGE
                ================= */}

            {selectedLanguage && (
              <div className="selected-language">

                <span className="selected-check">
                  ✓
                </span>

                <span>
                  Selected Language:
                </span>

                <strong>
                  {selectedLanguage.name}
                </strong>

                <span>
                  —
                </span>

                <strong>
                  {selectedLanguage.nativeName}
                </strong>

              </div>
            )}

          </div>

          {/* ================= MESSAGE ================= */}

          {message && (
            <div className="message">
              ⚠️ {message}
            </div>
          )}

          {/* ================= ANALYZE ================= */}

          <button
            type="button"
            className="analyze-btn"
            onClick={handleAnalyze}
            disabled={isAnalyzing}
          >

            {isAnalyzing
              ? "⏳ Preparing AI Analysis..."
              : "🔍 Analyze Document"}

          </button>

        </section>

        {/* ================= RESULT ================= */}

        {analysisStarted && (
          <section className="result-card">

            <div className="result-header">

              <span>
                ✨
              </span>

              <div>

                <h2>
                  Analysis Ready
                </h2>

                <p>
                  Your document has been
                  prepared for Vision AI
                  processing.
                </p>

              </div>

            </div>

            <div className="result-grid">

              {/* DOCUMENT */}

              <div>

                <span>
                  Document
                </span>

                <strong>
                  {documentType}
                </strong>

              </div>

              {/* LANGUAGE */}

              <div>

                <span>
                  Language
                </span>

                <strong>
                  {selectedLanguage?.name}
                  {" — "}
                  {selectedLanguage?.nativeName}
                </strong>

              </div>

              {/* FILE */}

              <div>

                <span>
                  File
                </span>

                <strong>
                  {file?.name}
                </strong>

              </div>

              {/* STATUS */}

              <div>

                <span>
                  AI Status
                </span>

                <strong className="pending">
                  Backend Required
                </strong>

              </div>

            </div>

            <div className="next-step">

              <strong>
                Next step:
              </strong>

              <p>
                Connect this React application
                to the FastAPI backend and
                Vision AI model.
              </p>

            </div>

          </section>
        )}

        {/* ================= WORKFLOW ================= */}

        <section className="workflow">

          <h2>
            How AI Medical Works
          </h2>

          <div className="workflow-grid">

            <div className="workflow-card">

              <span>
                1
              </span>

              <h3>
                Upload
              </h3>

              <p>
                Upload your medical report
                or prescription.
              </p>

            </div>

            <div className="workflow-card">

              <span>
                2
              </span>

              <h3>
                Vision AI
              </h3>

              <p>
                Analyze the visual content
                of the document.
              </p>

            </div>

            <div className="workflow-card">

              <span>
                3
              </span>

              <h3>
                Validation
              </h3>

              <p>
                Check extracted values
                and information.
              </p>

            </div>

            <div className="workflow-card">

              <span>
                4
              </span>

              <h3>
                Explanation
              </h3>

              <p>
                Explain accepted information
                in the selected language.
              </p>

            </div>

          </div>

        </section>

        {/* ================= SAFETY ================= */}

        <section className="safety">

          <h3>
            ⚠️ Important Medical Safety Notice
          </h3>

          <p>
            This system is designed for
            informational assistance only.
            It does not diagnose diseases,
            prescribe new medicines, change
            medication dosage, or tell users
            to stop or start medication.
          </p>

          <p>
            If information is unclear or
            uncertain, it should be verified
            with a qualified healthcare
            professional.
          </p>

        </section>

      </main>

      {/* ================= FOOTER ================= */}

      <footer className="footer">

        <h3>
          AI Medical
        </h3>

        <p>
          Medical Report & Prescription
          Understanding System
        </p>

        <p>
          Academic Project • Vision AI •
          Multimodal AI
        </p>

      </footer>

    </div>
  );
}

export default App;