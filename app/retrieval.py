import faiss
import os
from sentence_transformers import SentenceTransformer
import numpy as np
from collections import defaultdict

class Retriever:
    def __init__(self, kb_path="knowledge_base"):
        self.kb_path = kb_path
        self.model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        self.docs = []
        self.doc_weights = defaultdict(lambda: 1.0)  
        self.index = None
        self._load_documents()

    def _load_documents(self):
        self.docs = []
        for file in os.listdir(self.kb_path):
            with open(os.path.join(self.kb_path, file), "r", encoding="utf-8") as f:
                self.docs.append(f.read())
        self._build_index()

    def _build_index(self):
        embeddings = self.model.encode(self.docs, convert_to_numpy=True)
        dimension = embeddings.shape[1]
        self.index = faiss.IndexFlatL2(dimension)
        self.index.add(embeddings)

    def retrieve(self, query, top_k=3, exclude_doc_ids=None):
        if exclude_doc_ids is None:
         exclude_doc_ids = set()
        else:
         exclude_doc_ids = set(exclude_doc_ids)

        q_vec = self.model.encode([query], convert_to_numpy=True)
        distances, indices = self.index.search(q_vec, top_k * 5)
       

        candidates = []
        for j, i in enumerate(indices[0]):
            if i in exclude_doc_ids:
                continue
            score = float(distances[0][j])
            weight = self.doc_weights[i]
            adjusted_score = score / weight  
            candidates.append((self.docs[i], adjusted_score, i))

            if len(candidates) >= top_k:
                break

        results = sorted(candidates, key=lambda x: x[1])[:top_k]
        return [(doc, score) for doc, score, _ in results]
        

    def update_doc_weight(self, doc_id: int, rating: float):
        """
        Update document weight based on feedback rating (1-5).
        """
        if rating >= 3:
            self.doc_weights[doc_id] *= 1.1  
        else:
            self.doc_weights[doc_id] *= 0.9  
        # Clamp to avoid extreme values
        self.doc_weights[doc_id] = min(max(self.doc_weights[doc_id], 0.5), 3.0)

