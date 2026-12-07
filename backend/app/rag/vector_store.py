import json
import threading
from pathlib import Path
import numpy as np
import faiss
from google import genai

from app.config import settings


class FaissVectorStore:
    """Thread-safe FAISS vector store persisted on disk using Gemini embeddings."""

    def __init__(self, store_dir: Path, model_name: str):
        self.store_dir = store_dir
        self.index_path = store_dir / "index.faiss"
        self.meta_path = store_dir / "metadata.json"
        # Ensure lightweight cloud embedding model even if env still has legacy local model name
        self.model_name = (
            model_name if model_name.startswith("gemini-") else "gemini-embedding-001"
        )

        self._lock = threading.Lock()
        self._client: genai.Client | None = None
        self._index: faiss.IndexFlatIP | None = None
        self._metadata: list[dict] = []

        self._load_from_disk()

    def _get_client(self) -> genai.Client:
        if self._client is None:
            if not settings.GEMINI_API_KEY:
                raise RuntimeError("GEMINI_API_KEY is required for generating vector embeddings.")
            self._client = genai.Client(api_key=settings.GEMINI_API_KEY)
        return self._client

    def _embed_texts(self, texts: list[str]) -> np.ndarray:
        client = self._get_client()
        all_vectors: list[list[float]] = []

        # Batch requests cleanly for multi-page brochures
        batch_size = 32
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            response = client.models.embed_content(
                model=self.model_name,
                contents=batch,
            )
            for emb in response.embeddings:
                all_vectors.append(emb.values)

        arr = np.asarray(all_vectors, dtype="float32")
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return arr / norms

    def _load_from_disk(self) -> None:
        if self.index_path.exists() and self.meta_path.exists():
            try:
                self._index = faiss.read_index(str(self.index_path))
                with open(self.meta_path, "r", encoding="utf-8") as f:
                    self._metadata = json.load(f)
            except Exception:
                self._index = None
                self._metadata = []

    def _save_to_disk(self) -> None:
        self.store_dir.mkdir(parents=True, exist_ok=True)
        if self._index is not None and len(self._metadata) > 0:
            faiss.write_index(self._index, str(self.index_path))
            with open(self.meta_path, "w", encoding="utf-8") as f:
                json.dump(self._metadata, f, ensure_ascii=False, indent=2)
        else:
            if self.index_path.exists():
                self.index_path.unlink()
            if self.meta_path.exists():
                self.meta_path.unlink()

    def add_chunks(self, chunks: list[dict]) -> int:
        """Embed and add document chunks to the persistent FAISS index."""
        if not chunks:
            return 0

        texts = [c["text"] for c in chunks]
        vectors = self._embed_texts(texts)
        dim = vectors.shape[1]

        with self._lock:
            if self._index is None or self._index.d != dim:
                if self._metadata and self._index is not None and self._index.d != dim:
                    # Rebuild existing chunks with new embedding dimension
                    old_vecs = self._embed_texts([c["text"] for c in self._metadata])
                    self._index = faiss.IndexFlatIP(dim)
                    self._index.add(old_vecs)
                else:
                    self._index = faiss.IndexFlatIP(dim)
            self._index.add(vectors)
            self._metadata.extend(chunks)
            self._save_to_disk()

        return len(chunks)

    def remove_document(self, document_id: str) -> None:
        """Remove all chunks belonging to a deleted document and rebuild index."""
        with self._lock:
            remaining = [c for c in self._metadata if c.get("document_id") != document_id]
            if len(remaining) == len(self._metadata):
                return

            self._metadata = remaining
            if remaining:
                vectors = self._embed_texts([c["text"] for c in remaining])
                dim = vectors.shape[1]
                self._index = faiss.IndexFlatIP(dim)
                self._index.add(vectors)
            else:
                self._index = None

            self._save_to_disk()

    def search(
        self,
        query: str,
        top_k: int = 6,
        user_id: str | None = None,
        vehicle_model: str | None = None,
        allowed_doc_ids: set[str] | None = None,
    ) -> list[dict]:
        """Search FAISS index with optional filtering by user, vehicle model, or doc IDs."""
        with self._lock:
            if self._index is None or len(self._metadata) == 0:
                return []

            total_items = len(self._metadata)
            fetch_k = min(total_items, max(top_k * 6, 30))
            query_vec = self._embed_texts([query])
            if query_vec.shape[1] != self._index.d:
                return []
            scores, indices = self._index.search(query_vec, fetch_k)

            results: list[dict] = []
            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= total_items:
                    continue
                item = self._metadata[idx]

                if user_id and item.get("user_id") != user_id:
                    continue
                if allowed_doc_ids is not None and item.get("document_id") not in allowed_doc_ids:
                    continue
                if vehicle_model:
                    model_lower = vehicle_model.strip().lower()
                    if model_lower and model_lower not in item.get("vehicle_model", "").lower():
                        continue

                enriched = dict(item)
                enriched["score"] = float(score)
                results.append(enriched)
                if len(results) >= top_k:
                    break

            return results


vector_store = FaissVectorStore(
    store_dir=settings.VECTOR_STORE_DIR,
    model_name=settings.EMBEDDING_MODEL,
)
