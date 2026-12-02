# AI Medical Assistant — FastAPI Backend

Clean-scratch **Python 3.12 + FastAPI** backend for the **AI-Based Medical Report and Prescription Understanding & Simplification System** (without a separate traditional OCR stage).

## Features Implemented
- **Magic-Byte Upload Security (`upload_validator.py`):** Validates PDF, JPG, PNG, and WebP via binary signatures, enforces `10 MB` size & `10` PDF-page limits, rejects encrypted/corrupt files, and processes in controlled temp workspaces.
- **PDF & Image Processing (`pdf_processor.py`, `image_processor.py`):** PyMuPDF page rendering preserving page numbers + Pillow EXIF orientation + OpenCV blur/brightness scoring without destructive binarization.
- **Provider-Independent Vision AI Adapter (`vision_adapter.py`):** Supports Google GenAI SDK (`GEMINI_API_KEY`) and local Ollama (`qwen3-vl:4b`) with strict Pydantic JSON schemas.
- **Two-Pass Handwriting Verification (`handwriting_service.py`):** Compares independent readings and returns `null` for unconfirmed medication fields while requiring professional verification.
- **Deterministic Medical Validation & Reliability (`medical_validator.py`, `confidence_service.py`):** Pure Python reference-range comparison and transparent quality/agreement reliability indicators.
- **Grounded Translation, Diagrams & Chatbot (`translation_service.py`, `diagram_service.py`, `chat_service.py`, `safety_service.py`):** Plain-language explanations in English, Hindi, Bengali, prompt-injection defense, and zero-diagnosis guardrails.

## Quick Local Setup (Windows PowerShell)

```powershell
cd "c:\Users\ACER\Downloads\AI Medical\AI Medical\backend"
copy .env.example .env
# Edit .env and add GEMINI_API_KEY (for synthetic prototype testing) OR set VISION_PROVIDER=ollama

.\venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/health`

## Run Automated Tests

```powershell
cd "c:\Users\ACER\Downloads\AI Medical\AI Medical\backend"
.\venv\Scripts\pytest.exe -v
```
