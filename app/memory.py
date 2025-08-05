import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from sqlalchemy.orm import Session
from .models import ChatHistory

class ChatMemory:
    def __init__(self):
        self.model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        self.indices = {}  # user_id -> FAISS index
        self.messages = {}  # user_id -> list of messages
        self.doc_id_store = {}   # (user_id, question) -> doc_ids

    def _create_index(self):
        return faiss.IndexFlatL2(384) 


    def load_from_db(self, db: Session):
        chats = db.query(ChatHistory).all()
        for chat in chats:
            if chat.user_id not in self.indices:
                self.indices[chat.user_id] = self._create_index()
                self.messages[chat.user_id] = []
            
            embedding = np.frombuffer(chat.vector, dtype=np.float32).reshape(1, -1)
            self.indices[chat.user_id].add(embedding)
            self.messages[chat.user_id].append(f"Q: {chat.question} A: {chat.answer}")



    def save_message(self, db: Session, user_id: str, question: str, answer: str):
         text = f"Q: {question} A: {answer}"
         embedding = self.model.encode([text], convert_to_numpy=True).astype(np.float32)

        # Save to DB
         chat = ChatHistory(user_id=user_id, question=question, answer=answer, vector=embedding.tobytes())
         db.add(chat)
         db.commit()


         if user_id not in self.indices:
            self.indices[user_id] = self._create_index()
            self.messages[user_id] = []

         self.indices[user_id].add(embedding)
         self.messages[user_id].append(text)



    def retrieve_context(self, user_id: str, query: str, top_k=3):
        if user_id not in self.indices or self.indices[user_id].ntotal == 0:
            return ""
        
        q_vec = self.model.encode([query], convert_to_numpy=True)
        distances, indices = self.indices[user_id].search(q_vec, top_k)
        
        results = [self.messages[user_id][i] for i in indices[0]]
        return "\n".join(results)



    def get_user_history(self, db: Session, user_id: str):
        """Fetch all chat history from DB for a user."""
        records = db.query(ChatHistory).filter(ChatHistory.user_id == user_id).all()
        return [
            {
                "question": r.question,
                "answer": r.answer,
                "timestamp": str(r.timestamp)
            }
            for r in records
        ]


    def clear_user_history(self, db: Session, user_id: str):
        """Delete all chat history for a user."""
        from .models import ChatHistory
        db.query(ChatHistory).filter(ChatHistory.user_id == user_id).delete()
        db.commit()
        if user_id in self.histories:
            self.histories[user_id] = []


    def store_doc_ids(self, user_id: str, question: str, doc_ids: list):
        self.doc_id_store[(user_id, question)] = doc_ids


    def get_last_doc_ids(self, user_id: str, question: str) -> list:
        return self.doc_id_store.get((user_id, question), [])
