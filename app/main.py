from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm, HTTPBearer, HTTPAuthorizationCredentials
from .database import Base, engine, SessionLocal
from .retrieval import Retriever
from .generator import AnswerGenerator
from .feedback import save_feedback, get_feedback_stats, get_bad_docs_for_user_question
from .memory import ChatMemory
from .models import User
from .auth import get_db, get_password_hash, create_access_token, authenticate_user, get_current_user, create_refresh_token, add_to_blacklist
from .schemas import (RegisterRequest, TokenResponse, AskRequest, AskResponse, FeedbackRequest)

Base.metadata.create_all(bind=engine)

app = FastAPI()
retriever = Retriever()
generator = AnswerGenerator()
memory = ChatMemory()
security = HTTPBearer()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@app.on_event("startup")
def load_chat_memory():
    db = SessionLocal()
    memory.load_from_db(db)
    db.close()

@app.get("/")
def read_root():
    return {"message": "Welcome to the AI Bot API!"}


@app.post("/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    existing_user = db.query(User).filter(User.username == payload.username).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Username already exists")

    user = User(username=payload.username, hashed_password=get_password_hash(payload.password))
    db.add(user)
    db.commit()
    return {"message": "User registered successfully"}


@app.post("/login", response_model=TokenResponse)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = create_access_token(data={"sub": user.username})
    refresh_token = create_refresh_token(data={"sub": user.username})
    # Save refresh token in DB
    user.refresh_token = refresh_token
    db.add(user)
    db.commit()

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)



@app.post("/refresh", response_model=TokenResponse)
def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    user = verify_refresh_token(refresh_token, db)
    
    # Issue new tokens
    new_access_token = create_access_token(data={"sub": user.username})
    new_refresh_token = create_refresh_token(data={"sub": user.username})

    # Update refresh token in DB
    user.refresh_token = new_refresh_token
    db.add(user)
    db.commit()

    return TokenResponse(access_token=new_access_token, refresh_token=new_refresh_token)




@app.post("/ask", response_model=AskResponse)
def ask_question(payload: AskRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
     user_id = str(current_user.id)

     bad_doc_ids = get_bad_docs_for_user_question(db, user_id, payload.question)
     history_context = memory.retrieve_context(user_id, payload.question)

     docs = retriever.retrieve(payload.question, exclude_doc_ids=bad_doc_ids)

     context = "\n".join([d[0] for d in docs])
     full_context = history_context + "\n" + context

     answer = generator.generate(payload.question, full_context)

     memory.save_message(db, user_id, payload.question, answer)

     doc_ids = list(range(len(docs)))  
     memory.store_doc_ids(user_id, payload.question, doc_ids)

     return AskResponse(
        answer=answer,
        retrieved_docs=[{"doc": d[0], "score": d[1]} for d in docs],
        chat_history_used=history_context
    )



@app.post("/feedback")
def feedback(payload: FeedbackRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    user_id = str(current_user.id)

    fb = save_feedback(
        db=db,
        memory=memory,
        retriever=retriever,
        user_id=user_id,
        question=payload.question,
        answer=payload.answer,
        rating=payload.rating)
    return {"message": "Feedback saved", "id": fb.id}


@app.get("/stats")
def stats(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return get_feedback_stats(db)


@app.get("/history")
def get_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Return the current user's chat history."""
    history = memory.get_user_history(db, str(current_user.id))
    return {"user": current_user.username, "history": history}


@app.delete("/history")
def clear_history(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Clear the current user's chat history."""
    memory.clear_user_history(db, str(current_user.id))
    return {"message": "Chat history cleared successfully"}


@app.post("/logout")
def logout(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    add_to_blacklist(token)
    return {"message": "Successfully logged out"}
    
