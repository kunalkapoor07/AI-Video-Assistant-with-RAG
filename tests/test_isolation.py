"""Offline regression tests using stub SDK modules; no API or model calls."""
import importlib
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


class MeetingTests(unittest.TestCase):
    def setUp(self):
        self.chroma = MagicMock()
        self.splitter = MagicMock()
        self.splitter.return_value.split_text.side_effect = lambda text: [text]
        self.doc = lambda **kw: SimpleNamespace(**kw)
        modules = {
            "langchain_chroma": SimpleNamespace(Chroma=self.chroma),
            "langchain_community.embeddings": SimpleNamespace(HuggingFaceEmbeddings=MagicMock()),
            "langchain_text_splitters": SimpleNamespace(RecursiveCharacterTextSplitter=self.splitter),
            "langchain_core.documents": SimpleNamespace(Document=self.doc),
            "langchain_mistralai": SimpleNamespace(ChatMistralAI=MagicMock()),
            "langchain_core.prompts": SimpleNamespace(ChatPromptTemplate=MagicMock()),
            "langchain_core.output_parsers": SimpleNamespace(StrOutputParser=MagicMock()),
            "langchain_core.runnables": SimpleNamespace(
                RunnablePassthrough=MagicMock(), RunnableLambda=MagicMock()
            ),
            "yt_dlp": MagicMock(),
            "pydub": SimpleNamespace(AudioSegment=MagicMock()),
        }
        self.module_patch = patch.dict(sys.modules, modules)
        self.module_patch.start()
        self.addCleanup(self.module_patch.stop)
        for name in ("core.vector_store", "core.rag_engine", "utils.audio_processor"):
            sys.modules.pop(name, None)
        self.store = importlib.import_module("core.vector_store")
        self.rag = importlib.import_module("core.rag_engine")
        self.audio = importlib.import_module("utils.audio_processor")

    def test_meetings_have_distinct_ephemeral_collections(self):
        self.store.build_vector_store("private transcript A")
        self.store.build_vector_store("private transcript B")
        a, b = [call.kwargs for call in self.chroma.from_documents.call_args_list]
        self.assertNotEqual(a["collection_name"], b["collection_name"])
        self.assertIsNone(a["persist_directory"])
        self.assertIsNone(b["persist_directory"])
        self.assertEqual(a["documents"][0].page_content, "private transcript A")
        self.assertEqual(b["documents"][0].page_content, "private transcript B")

    def test_empty_transcript_rejected(self):
        with self.assertRaises(ValueError):
            self.store.build_vector_store("  ")
        self.chroma.from_documents.assert_not_called()

    def test_reload_passes_explicit_store_to_builder(self):
        with patch.object(self.rag, "load_vector_store", return_value="specific-store") as load:
            with patch.object(self.rag, "_chain_for_store", return_value="chain") as build:
                result = self.rag.load_rag_chain(collection_name="meeting_test", persist_directory="db")
        load.assert_called_once_with(collection_name="meeting_test", persist_directory="db")
        build.assert_called_once_with("specific-store")
        self.assertEqual(result, "chain")

    def test_load_does_not_create_missing_collection(self):
        self.store.load_vector_store(collection_name="meeting_test", persist_directory="db")
        self.assertFalse(self.chroma.call_args.kwargs["create_collection_if_not_exists"])

    def test_retrieval_citations_are_numbered_excerpts(self):
        context = self.rag.format_docs([self.doc(page_content="hello", metadata={"chunk_index": 8})])
        self.assertEqual(context, "[Transcript excerpt 9] time unavailable\nhello")

    def test_only_expected_youtube_hosts(self):
        for url in ("https://www.youtube.com/watch?v=x", "https://youtu.be/x"):
            self.assertTrue(self.audio.is_youtube_url(url))
        for url in ("https://youtube.com.evil.test/x", "http://127.0.0.1/x",
                    "https://user@youtube.com/x", "file:///etc/passwd", "https://youtube.com:9999/x"):
            self.assertFalse(self.audio.is_youtube_url(url), url)


if __name__ == "__main__":
    unittest.main()
