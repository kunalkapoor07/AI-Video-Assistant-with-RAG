# 🎬 AI Video Assistant

> **Transcribe · Summarise · Extract Meeting Intelligence · Chat with Your Meeting**

AI Video Assistant is an AI-powered meeting/video analysis application that converts YouTube videos or local audio/video files into useful, searchable meeting intelligence.

## Hosted workspace

The Vercel entry point is `asgi.py`, which serves `web_app.py` using the lightweight dependencies in `requirements.txt`. The hosted app opens with a fictional team meeting and an interactive brief. Visitors can also paste plain text, SRT, or VTT and search the transcript without a model key. Results cite original timestamps when the transcript contains them.

To run the hosted version locally, install `requirements.txt` and start `streamlit run web_app.py`. To deploy it, import this repository into Vercel with the repository root as the project root. The checked-in `vercel.json` selects the Python framework preset. No provider settings are required for the example or transcript search. The health endpoint is `/_stcore/health`.

| Optional environment variable | Purpose |
| --- | --- |
| `VIDEO_ASSISTANT_ACCESS_CODE` | Protect paid provider actions. Use a long, unique code. |
| `MISTRAL_API_KEY` | Generate a meeting brief from a loaded transcript. |
| `OPENAI_API_KEY` | Transcribe an authorized recording of up to 4 MB. |

An access code is required to enable either provider. Transcription uploads go to OpenAI and generated briefs send the transcript to Mistral. Use recordings you have permission to share. The hosted app keeps working data in the current browser session. It handles small uploads and transcripts. The local workflow below supports longer media and its original processing stack.

The system combines speech-to-text, LLM-based summarisation, structured information extraction, embeddings, vector search, and Retrieval-Augmented Generation (RAG) to let users analyse a meeting and ask questions about its transcript.

---

## ✨ Features

- 🎥 **YouTube / Local File Input**
  - Accepts a YouTube URL or a local audio/video file path.
  - Extracts and prepares audio automatically.

- 🎙️ **Speech-to-Text**
  - Uses **OpenAI Whisper** for English transcription.
  - Uses **Sarvam AI Speech-to-Text Translate API** for Hinglish input and English translation.

- 🏷️ **Automatic Meeting Title**
  - Generates a short professional title from the transcript.

- 📋 **Meeting Summarisation**
  - Splits long transcripts into chunks.
  - Summarises each chunk.
  - Combines the partial summaries into a final meeting summary.

- ✅ **Action Item Extraction**
  - Identifies tasks.
  - Extracts the responsible owner when available.
  - Extracts deadlines when mentioned.

- 🔑 **Key Decision Extraction**
  - Identifies important decisions made during the meeting.

- ❓ **Open Question Extraction**
  - Finds unresolved questions and topics requiring follow-up.

- 🧠 **RAG-Powered Meeting Chat**
  - Converts the transcript into embeddings.
  - Stores transcript chunks in a local Chroma vector database.
  - Retrieves relevant context for each user question.
  - Answers questions using the meeting transcript as the knowledge source.

- 💻 **Streamlit Web Interface**
  - Dark-themed dashboard.
  - Pipeline status indicators.
  - Transcript viewer.
  - Summary, action items, decisions and questions.
  - Interactive chat with the analysed meeting.

---

## 🏗️ System Architecture

```text
                 ┌──────────────────────────────┐
                 │        User Input             │
                 │ YouTube URL / Local File      │
                 └──────────────┬───────────────┘
                                │
                                ▼
                 ┌──────────────────────────────┐
                 │      Audio Processing         │
                 │ yt-dlp / pydub / FFmpeg       │
                 └──────────────┬───────────────┘
                                │
                                ▼
                 ┌──────────────────────────────┐
                 │       Audio Chunking          │
                 │        10-minute chunks       │
                 └──────────────┬───────────────┘
                                │
                                ▼
              ┌─────────────────────────────────────┐
              │          Transcription              │
              │                                     │
              │ English  → OpenAI Whisper            │
              │ Hinglish → Sarvam AI                │
              └──────────────────┬──────────────────┘
                                 │
                                 ▼
                    ┌────────────────────────┐
                    │      Transcript         │
                    └────────────┬───────────┘
                                 │
              ┌──────────────────┼──────────────────┐
              │                  │                  │
              ▼                  ▼                  ▼
      ┌───────────────┐  ┌────────────────┐  ┌────────────────┐
      │ Title         │  │ Summarisation  │  │ Information    │
      │ Generation    │  │                │  │ Extraction     │
      └───────────────┘  └────────────────┘  │ • Actions      │
                                             │ • Decisions    │
                                             │ • Questions    │
                                             └────────────────┘
                                 │
                                 ▼
                    ┌────────────────────────┐
                    │     RAG Pipeline       │
                    │                        │
                    │ Transcript chunks      │
                    │        ↓               │
                    │ HuggingFace Embeddings │
                    │        ↓               │
                    │ Chroma Vector Store    │
                    │        ↓               │
                    │ Similarity Retrieval   │
                    │        ↓               │
                    │ Mistral LLM            │
                    └────────────┬───────────┘
                                 │
                                 ▼
                    ┌────────────────────────┐
                    │    Streamlit UI        │
                    │                        │
                    │ Summary / Transcript   │
                    │ Actions / Decisions    │
                    │ Questions / RAG Chat   │
                    └────────────────────────┘
```

---

## 🧰 Tech Stack

| Category | Technology |
|---|---|
| Language | Python |
| UI | Streamlit |
| Video / Audio Download | yt-dlp |
| Audio Processing | Pydub, FFmpeg |
| Speech Recognition | OpenAI Whisper |
| Hinglish STT / Translation | Sarvam AI |
| LLM | Mistral AI |
| LLM Orchestration | LangChain / LCEL |
| Text Splitting | RecursiveCharacterTextSplitter |
| Embeddings | HuggingFace `all-MiniLM-L6-v2` |
| Vector Database | ChromaDB |
| RAG | LangChain + Chroma |
| Environment Variables | python-dotenv |

---

## 📁 Project Structure

```text
AI-Video-Assistant/
│
├── app.py
├── main.py
├── test.py
├── requirements-local.txt
├── .gitignore
│
├── core/
│   ├── extractor.py
│   ├── rag_engine.py
│   ├── summarizer.py
│   ├── transcriber.py
│   └── vector_store.py
│
└── utils/
    └── audio_processor.py
```

### Main Components

#### `app.py`
Streamlit frontend and complete analysis workflow.

#### `main.py`
CLI entry point for running the pipeline from a terminal.

#### `core/transcriber.py`
Handles:
- Whisper transcription for English.
- Sarvam AI transcription/translation for Hinglish.
- Audio-piece processing for Sarvam's short-audio API limit.

#### `core/summarizer.py`
Handles:
- Transcript splitting.
- Chunk-level summarisation.
- Final combined summary.
- Meeting title generation.

#### `core/extractor.py`
Uses Mistral to extract:
- Action items.
- Key decisions.
- Open questions.

#### `core/vector_store.py`
Creates and loads the local Chroma vector store using HuggingFace embeddings.

#### `core/rag_engine.py`
Builds the RAG pipeline:
1. Retrieve relevant transcript chunks.
2. Add retrieved context to the prompt.
3. Ask Mistral to answer using only the retrieved meeting context.

#### `utils/audio_processor.py`
Handles:
- YouTube audio download.
- Local media conversion.
- Audio normalisation.
- 10-minute audio chunking.

---

## ⚙️ How the Pipeline Works

### 1. Input

The user provides either:

```text
https://www.youtube.com/watch?v=...
```

or a local file such as:

```text
/path/to/meeting.mp4
```

### 2. Audio Processing

For a YouTube URL, `yt-dlp` downloads the best available audio.

For a local media file, Pydub converts the media into WAV audio and normalises it to:

- Mono channel
- 16 kHz sample rate

The audio is then split into 10-minute chunks.

### 3. Transcription

The application supports two language modes:

| Mode | Engine |
|---|---|
| English | OpenAI Whisper |
| Hinglish | Sarvam AI Speech-to-Text Translate |

For Hinglish, longer chunks are further divided into 25-second pieces before being sent to Sarvam's synchronous API.

### 4. Meeting Intelligence

The transcript is sent to Mistral-powered chains to generate:

- Professional meeting title
- Summary
- Action items
- Key decisions
- Open questions

### 5. RAG

The transcript is split into smaller chunks and embedded using:

```text
all-MiniLM-L6-v2
```

The embeddings are stored locally using ChromaDB.

When the user asks a question:

```text
Question
   ↓
Vector similarity search
   ↓
Top relevant transcript chunks
   ↓
Context + question
   ↓
Mistral
   ↓
Answer
```

The RAG prompt instructs the model to answer only from the meeting transcript context.

---

## 🚀 Installation

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd AI-Video-Assistant
```

### 2. Create a virtual environment

Windows:

```bash
python -m venv .venv
.venv\Scripts\activate
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install Python dependencies

```bash
pip install -r requirements-local.txt
```

### 4. Install FFmpeg

FFmpeg is required for audio/video conversion.

Verify the installation:

```bash
ffmpeg -version
```

Make sure FFmpeg is available in your system `PATH`.

---

## 🔐 Environment Variables

Create a `.env` file in the project root.

Example:

```env
MISTRAL_API_KEY=your_mistral_api_key
SARVAM_API_KEY=your_sarvam_api_key

# Optional
WHISPER_MODEL=small
SARVAM_STT_MODEL=saaras:v2.5
```

### Required API Keys

**Mistral API key**

Used for:
- Title generation
- Summarisation
- Action-item extraction
- Decision extraction
- Question extraction
- RAG answers

**Sarvam API key**

Required when using:

```text
hinglish
```

mode.

> Never commit `.env` or API keys to GitHub.

---

## ▶️ Run the Application

### Streamlit UI

Run:

```bash
streamlit run app.py
```

Then open the local Streamlit URL shown in the terminal.

In the sidebar:

1. Enter a YouTube URL or upload a local audio/video file (up to 100 MiB; up to two hours). The CLI retains local path support.
2. Select `english` or `hinglish`.
3. Click **Analyse**.
4. Wait for the pipeline to finish.
5. Review the generated meeting intelligence.
6. Ask questions in the RAG chat section.

---

## 🖥️ CLI Usage

You can also run the application through:

```bash
python main.py
```

The CLI asks for:

```text
Enter YouTube URL or local file path:
Language (english/hinglish):
```

After processing, it displays:

- Meeting title
- Summary
- Action items
- Key decisions
- Open questions

It then starts an interactive RAG chat.

Type:

```text
exit
```

to leave the chat.

---

## 💬 Example Questions

After analysing a meeting, you can ask:

```text
What were the main decisions?
```

```text
What action items were assigned?
```

```text
Who was responsible for the marketing task?
```

```text
What deadlines were mentioned?
```

```text
What issues are still unresolved?
```

```text
What did the team decide about the project timeline?
```

The RAG system retrieves relevant transcript context before generating the answer.

---

## 🧠 LLM Design

The application uses **Mistral** through LangChain.

Different prompt chains are used for different tasks:

```text
Transcript
   │
   ├──► Title Generation
   │
   ├──► Map-Reduce Summarisation
   │
   ├──► Action Item Extraction
   │
   ├──► Key Decision Extraction
   │
   ├──► Open Question Extraction
   │
   └──► RAG Question Answering
```

This separates the meeting-analysis tasks instead of relying on one large prompt.

---

## 🔎 RAG Design

The RAG system uses:

```text
Transcript
    ↓
Recursive Character Text Splitter
    ↓
Transcript Chunks
    ↓
HuggingFace Embeddings
    ↓
ChromaDB
    ↓
Similarity Retriever
    ↓
Relevant Context
    ↓
Mistral
    ↓
Answer
```

Every transcript receives a unique in-memory Chroma collection; user sessions never reuse the old shared `meeting_transcript` collection. Transcript chat cites numbered evidence excerpts with available source-time ranges. Whisper uses model segment timing; Sarvam translation uses known input-window ranges (up to 25 seconds). The ranges are approximate evidence locations, not word-level times. Persistence is opt-in at the Python API level: pass `persist_directory` to `build_vector_store` and provide the exact collection name and directory when loading. Delete old `vector_db/` data locally if no longer needed. In-memory collections are retained until the app process exits; no persistence/retention guarantees for provider services are implied.

---

## 📊 Output

For every analysed meeting, the application produces:

```text
Meeting Title
      ↓
Professional Summary
      ↓
Action Items
      ↓
Key Decisions
      ↓
Open Questions
      ↓
Full Transcript
      ↓
Interactive RAG Chat
```

---

## 🔒 Privacy & Security

- API keys should be stored in environment variables.
- Do not upload `.env` to GitHub.
- Only analyze recordings you have permission to process. Audio/transcript data can be sent to external providers.
- The browser accepts uploaded media rather than arbitrary server file paths and limits URL input to YouTube.
- Temporary processing audio is removed on success/failure in the app and CLI.
- Avoid committing downloaded meeting recordings or audio.
- Avoid committing generated vector databases.
- Review your `.gitignore` before publishing the repository.

---

## ⚠️ Current Project Notes

This repository is designed as an AI meeting/video intelligence project.

Some dependencies listed in `requirements-local.txt` are broader than the modules imported by the local pipeline.

The project also relies on external services/models:

- Mistral API
- Sarvam AI API for Hinglish mode
- Whisper model download
- HuggingFace embedding model
- FFmpeg for media processing

Internet access may therefore be required during setup or runtime depending on the selected workflow.

---

## 🔮 Future Improvements

Potential extensions include:

- Speaker diarization
- Timestamp-aware transcripts
- Automatic meeting minutes generation
- PDF / DOCX report export
- Downloadable meeting reports
- Persistent multi-meeting knowledge base
- Search across multiple meetings
- Meeting history and session management
- Authentication and user accounts
- Streaming transcription
- Better citation of transcript timestamps
- Calendar and meeting-platform integrations
- Cloud deployment
- Background processing for long videos
- More multilingual transcription support
- Automated follow-up email generation

---

## 🎯 Use Cases

The system can be adapted for:

- Business meetings
- Student project meetings
- Team discussions
- Lectures
- Interviews
- Research discussions
- Client meetings
- Project reviews
- Online conference recordings
- Educational video analysis

---

## 📌 Key AI Concepts Demonstrated

This project demonstrates practical implementation of:

- Generative AI
- Large Language Models (LLMs)
- Prompt engineering
- LangChain LCEL
- Retrieval-Augmented Generation (RAG)
- Vector databases
- Semantic search
- Text embeddings
- Speech-to-text
- AI summarisation
- Information extraction
- Multi-stage AI pipelines
- Streamlit AI application development

---

## 🛠️ Troubleshooting

### FFmpeg not found

Verify:

```bash
ffmpeg -version
```

If the command is not recognised, install FFmpeg and add it to the system `PATH`.

### Mistral API error

Check:

```env
MISTRAL_API_KEY=...
```

and make sure the key is valid.

### Sarvam error

If using Hinglish mode, verify:

```env
SARVAM_API_KEY=...
```

### Whisper model loading

The first Whisper run may take time because the selected model needs to be downloaded and loaded.

The default model is:

```env
WHISPER_MODEL=small
```

You can choose another supported Whisper model through the environment variable.

### Long audio processing

Long videos require more processing time because the application:

1. Downloads/extracts audio.
2. Converts audio.
3. Creates chunks.
4. Transcribes each chunk.
5. Runs multiple LLM calls.
6. Creates embeddings.
7. Builds the RAG index.

---

## 📜 License

Add the license you want to use for this project before publishing the repository.

---

## 👨‍💻 Author

**Gopal**

B.Tech Student | AI / ML & Generative AI Enthusiast

Built as an end-to-end AI application combining speech processing, LLMs, summarisation, information extraction and RAG.

---

## ⭐ If You Find This Project Useful

Consider starring the repository and using the project as a foundation for building more advanced AI-powered meeting assistants.


## Offline regression checks

Run `python -m unittest discover -s tests -v` for mock-based regression checks (no providers, credentials or downloads). Live provider behavior and transcript citation accuracy still require validation.

## Timestamped source evidence and offline demo

The app and CLI preserve Whisper segment start/end times and Sarvam 25-second input
windows. Chunk offsets are derived from actual WAV durations, including a shorter
final chunk. RAG indexes adjacent segments with their source range and instructs
the model to cite retrieved excerpt numbers and provided times. This is not an
independent verification that an LLM claim is true; always inspect the cited text.

Choose **Try synthetic meeting (offline)** in the Streamlit sidebar for an example
report, transcript download and deterministic keyword evidence lookup with no
provider credentials or network calls. Run `python -m core.demo` to reproduce the
five authored fixture queries' top-1 keyword baseline. They are deliberately small,
not an external benchmark or an evaluation of embeddings, speech recognition,
or LLM factual accuracy. Speaker diarization is not implemented.

### Local container build

```sh
docker build -t video-assistant .
docker run --rm -p 8501:8501 --env-file .env video-assistant
```

The Dockerfile provides FFmpeg and dependencies; first live transcription or
embedding use can download models. No paid calls or production deployment are
performed by the offline demo. Container build was not exercised in the audit.
