# AI Video Assistant

Turn a meeting transcript into action items, decisions and answers, each linked to the moment it came from.

**[Open the live demo](https://kunalkapoor07.github.io/AI-Video-Assistant-with-RAG/)** (runs in your browser, no account or key)

![The demo answering "When is the launch?" and highlighting the lines it quotes](images/demo.png)

## What it does

| | Browser demo (`docs/`) | Hosted app (`web_app.py`) | Local app (`app.py`) |
|---|---|---|---|
| Input | Text, SRT or VTT | Text, SRT or VTT, or a recording up to 4 MB* | YouTube, or a recording up to 100 MB |
| Notes | Actions with owner and due date, decisions, open questions | The same, or written by a model* | Written by a model |
| Questions | Quotes the matching lines, found by words or by meaning | Quotes, or a model answer that must cite lines* | Vector search and a model answer with citations |
| Export | Markdown, calendar | Markdown, calendar | Transcript |
| Needs keys | No | Only for items marked * | Yes |

- Click a time to jump to that line. In the browser demo, add a YouTube link and the time opens the video there.
- In the browser demo, tick **Search by meaning** to find lines that use different words from your question. It downloads a 38 MB model once and runs on your device.
- Speaker names are kept when the transcript has them. The apps do not work out who is speaking from audio.
- In the hosted app, a model answer is shown only if it cites a line that was given to it. Otherwise you see the matching lines.

## Run it

**Browser demo:** open `docs/index.html`. Search by meaning needs a web address, so for that run `python -m http.server -d docs` and open <http://localhost:8000>.

**Hosted app:**

```bash
pip install -r requirements.txt
streamlit run web_app.py
```

To deploy on Vercel, import the repository. `asgi.py` is the entry point and `/_stcore/health` is the health check. Three optional settings turn on the features marked *:

| Setting | Purpose |
|---|---|
| `VIDEO_ASSISTANT_ACCESS_CODE` | Required before any provider is used. Choose a long code. |
| `MISTRAL_API_KEY` | Summaries, notes and answers |
| `OPENAI_API_KEY` | Transcription |

**Local app:** install [FFmpeg](https://ffmpeg.org/), then:

```bash
pip install -r requirements-local.txt
streamlit run app.py        # or: python main.py
```

Put `MISTRAL_API_KEY` in a `.env` file. Hinglish recordings also need `SARVAM_API_KEY`. English uses Whisper on your computer. `WHISPER_MODEL` and `SARVAM_STT_MODEL` are optional. A `Dockerfile` for the local app is included but has not been built recently.

## How it works

```text
recording → transcribe with times → split into passages → find passages for a question → answer with citations
```

- `core/meeting.py` reads transcripts, finds notes with sentence patterns, and ranks passages with BM25. `docs/meeting.js` repeats it for the browser. Both read `core/rules.json`, and a test checks that they agree.
- `core/embedder.py` and `docs/search.mjs` turn lines into vectors with the open MiniLM model, for search by meaning. The search adds that likeness to the word score.
- `core/transcriber.py`, `core/vector_store.py` and `core/rag_engine.py` are the local pipeline: Whisper or Sarvam, MiniLM embeddings in Chroma, and Mistral. Each meeting gets its own in-memory index.
- `hosted_providers.py` makes the hosted model calls and checks what comes back.

## How well do the patterns work?

`python -m evaluation.score` scores five short invented meetings that were labelled by hand. Two were used while writing the patterns. These are the other three:

| | Right | Given | Expected |
|---|---:|---:|---:|
| Action items | 10 | 10 | 11 |
| Owner and due date both right | 10 | 11 | 11 |
| Decisions | 2 | 2 | 4 |
| Open questions | 3 | 6 | 4 |
| Best passage ranked first, by words | 11 | 17 | 17 |
| Best passage ranked first, by meaning | 14 | 17 | 17 |
| Best passage in the top three, either way | 14 | 17 | 17 |

Action items are found well here, decisions are often missed, and questions answered a moment later are still listed as open. This is a small test written by the project, so expect lower scores on real meetings. After the first run, one change was made: "when" and "how much" questions now prefer lines with a time or an amount. It moved the first-ranked score from 10 to 11.

### On real meetings

`python -m evaluation.real_meetings` uses [QMSum](https://github.com/Yale-LILY/QMSum), real committee, research and product meetings in which people marked the lines that answer each question. These are 35 meetings with 244 questions that played no part in choosing the settings:

| | By words | By meaning | Difference, 95% range |
|---|---:|---:|---:|
| The first line shown is right | 46% | 50% | −3 to +10 points |
| At least one of three is right | 66% | 68% | −5 to +7 points |
| Share of the three that are right | 40% | 46% | +3 to +11 points |

Searching by meaning gives more right lines. It is not clearly better at the very first one. On 81 more meetings the pattern was the same. Either way, about one question in three gets no right line, so check the transcript when it matters.

Model answers, speech recognition and the local app's own vector search have not been scored, because that needs paid keys and real recordings.

## Privacy

- The browser demo sends nothing.
- The hosted app sends a recording to OpenAI, or a transcript or question with its passages to Mistral, only after the access code is entered.
- The local app sends the transcript to Mistral, and Hinglish audio to Sarvam. Temporary audio is deleted after each run.
- Process only recordings you have permission to use.

## Tests

```bash
pip install -r requirements-dev.txt
python -m unittest discover -s tests -v     # needs Google Chrome
```

They use invented meetings and stand-ins for every provider, so no key is needed.

## 👨‍💻 Author

**Gopal**

B.Tech Student | AI / ML & Generative AI Enthusiast
