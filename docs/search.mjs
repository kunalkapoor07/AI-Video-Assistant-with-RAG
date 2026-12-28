/* Turn sentences into vectors in the browser, with the same model file and steps as core/embedder.py. */
import * as ort from "./onnxruntime/ort.wasm.min.mjs";

ort.env.wasm.wasmPaths = new URL("./onnxruntime/", import.meta.url).href;
ort.env.wasm.numThreads = 1;      // more threads need headers that a static page cannot count on
const MAX_TOKENS = 256, SIZE = 384;
let words, session;

async function download(name, progress) {
  const answer = await fetch(new URL(`./model/${name}`, import.meta.url));
  if (!answer.ok) throw new Error(`${name} could not be downloaded.`);
  const total = Number(answer.headers.get("content-length")) || 23e6, parts = [];
  let done = 0;
  for (const reader = answer.body.getReader(); ;) {
    const { value, done: finished } = await reader.read();
    if (finished) break;
    parts.push(value);
    done += value.length;
    progress(Math.min(1, done / total));
  }
  return new Uint8Array(await new Blob(parts).arrayBuffer());
}

export async function load(progress = () => {}) {
  if (session) return;
  const [vocabulary, model] = await Promise.all([download("vocab.txt", () => {}), download("all-MiniLM-L6-v2-int8.onnx", progress)]);
  words = new Map(new TextDecoder().decode(vocabulary).split("\n").map((word, i) => [word, i]));
  session = await ort.InferenceSession.create(model, { executionProviders: ["wasm"] });
}

export function tokens(text) {
  const ids = [words.get("[CLS]")];
  for (const word of text.toLowerCase().normalize("NFD").replace(/\p{Mn}/gu, "").match(/[\p{L}\p{N}]+|[^\p{L}\p{N}\s]/gu) || []) {
    const letters = [...word], pieces = [];
    for (let start = 0; start < letters.length;) {
      let end = letters.length, piece;
      for (; end > start; end -= 1) {
        piece = words.get((start ? "##" : "") + letters.slice(start, end).join(""));
        if (piece !== undefined) break;
      }
      if (piece === undefined) { pieces.splice(0, pieces.length, words.get("[UNK]")); break; }
      pieces.push(piece);
      start = end;
    }
    ids.push(...pieces);
  }
  return [...ids.slice(0, MAX_TOKENS - 1), words.get("[SEP]")];
}

/* One vector of length 1 for each text. progress is called with the share done. */
export async function embed(texts, progress = () => {}, batch = 8) {
  const lists = texts.map(tokens), vectors = new Array(texts.length);
  const order = lists.map((_, i) => i).sort((a, b) => lists[a].length - lists[b].length);
  for (let at = 0; at < order.length; at += batch) {
    const chosen = order.slice(at, at + batch), width = lists[chosen.at(-1)].length, shape = [chosen.length, width];
    const ids = new BigInt64Array(chosen.length * width), mask = new BigInt64Array(ids.length);
    chosen.forEach((i, row) => lists[i].forEach((id, k) => { ids[row * width + k] = BigInt(id); mask[row * width + k] = 1n; }));
    const tensor = (data) => new ort.Tensor("int64", data, shape);
    const result = await session.run({ input_ids: tensor(ids), attention_mask: tensor(mask), token_type_ids: tensor(new BigInt64Array(ids.length)) });
    const states = result[session.outputNames[0]].data;
    chosen.forEach((i, row) => {
      const total = new Float64Array(SIZE);
      for (let k = 0; k < lists[i].length; k += 1) for (let d = 0; d < SIZE; d += 1) total[d] += states[(row * width + k) * SIZE + d];
      const length = Math.hypot(...total);
      vectors[i] = Array.from(total, (v) => v / length);
    });
    progress(Math.min(1, (at + batch) / order.length));
    await new Promise((resolve) => setTimeout(resolve));      // let the page draw
  }
  return vectors;
}
