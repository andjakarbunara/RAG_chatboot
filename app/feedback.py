from sqlalchemy.orm import Session
from .models import Feedback
from .memory import ChatMemory
import json

def save_feedback(db: Session, retriever, memory: ChatMemory, user_id: str, question: str, answer: str, rating: float):
    existing = db.query(Feedback).filter_by(user_id=user_id, question=question, answer=answer).first()
    if existing:
        raise Exception("Feedback already exists for this answer.")
        
    doc_ids = memory.get_last_doc_ids(user_id, question)
    doc_ids_str = json.dumps(doc_ids)
   
    fb = Feedback(user_id=user_id, question=question, answer=answer, rating=rating, doc_ids=doc_ids_str)
    db.add(fb)
    db.commit()
    db.refresh(fb)

     # Update document weights
    for doc_id in doc_ids:
        retriever.update_doc_weight(doc_id, rating)

    return fb

def get_feedback_stats(db: Session):
    feedbacks = db.query(Feedback).all()
    if not feedbacks:
        return {"average_rating": None, "count": 0}
    avg = sum([f.rating for f in feedbacks]) / len(feedbacks)
    return {"average_rating": avg, "count": len(feedbacks)}


def get_bad_docs_for_user_question(db: Session, user_id: str, question: str):
    feedbacks = db.query(Feedback).filter(
        Feedback.user_id == user_id,
        Feedback.question == question,
        Feedback.rating <= 2
    ).all()

    bad_doc_ids = set()
    for fb in feedbacks:
        try:
            doc_ids = json.loads(fb.doc_ids) if fb.doc_ids else []
        except Exception:
            doc_ids = []
        bad_doc_ids.update(doc_ids)

    return bad_doc_ids