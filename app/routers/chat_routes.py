from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session
from typing import List
from .. import models, schemas, auth, ws_manager
from ..database import SessionLocal

router = APIRouter(tags=["chat"])

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(token: str = Depends(auth.oauth2_scheme), db: Session = Depends(get_db)):
    username = auth.decode_token(token)
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

def gym_bot_response(text: str) -> str:
    text_lower = text.lower()
    rules = {
        "привет": "Привет! Я фитнес-бот. Спроси про тренировку, упражнения или абонемент.",
        "здравствуй": "Здравствуй! Готов помочь с вопросами о тренажёрном зале.",
        "пока": "До встречи! Хорошей тренировки!",
        "тренировк": "Рекомендую 3-4 тренировки в неделю по 60 минут. Чередуй силовые и кардио.",
        "жим": "Жим лёжа: 4 подхода по 8-10 повторений. Следи за техникой и не забывай про разминку.",
        "присед": "Приседания: 4 подхода по 10-12 повторений. Колени не должны выходить за носки.",
        "становая": "Становая тяга: 3-4 подхода по 6-8 повторений. Держи спину прямой.",
        "кардио": "Кардио: 20-30 минут на беговой дорожке или эллипсе в конце тренировки.",
        "разминк": "Разминка обязательна: 5-10 минут лёгкого кардио и суставная гимнастика.",
        "заминк": "Заминка: 5 минут растяжки и глубокое дыхание.",
        "белок": "Для роста мышц нужно 1.6-2.2 г белка на кг веса в день.",
        "питани": "Питание: белок + сложные углеводы до и после тренировки, минимум сахара.",
        "абонемент": "Абонементы: месяц — 3000 руб, полгода — 15000 руб, год — 25000 руб.",
        "цена": "Стоимость: разовое занятие — 500 руб, месяц — 3000 руб.",
        "тренер": "Наши тренеры: Иван (силовые), Мария (фитнес), Алексей (бокс). Запись на ресепшене.",
        "зал": "Зал открыт с 7:00 до 23:00 без выходных. Есть раздевалки и душевые.",
        "помощь": "Я могу рассказать про упражнения, питание, абонементы, тренеров и режим работы.",
        "болит": "Если есть боль — прекрати упражнение и обратись к врачу. Не тренируйся через боль.",
    }
    for key, value in rules.items():
        if key in text_lower:
            return value
    return "Не понял вопрос. Напиши 'помощь', чтобы увидеть, что я умею."

@router.post("/chat/session", response_model=schemas.SessionOut)
@router.post("/chat/sessions", response_model=schemas.SessionOut, include_in_schema=False)
async def create_session(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = models.Session(user_id=current_user.id)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session

@router.get("/chat/sessions", response_model=List[schemas.SessionOut])
async def get_sessions(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return db.query(models.Session).filter(models.Session.user_id == current_user.id).all()

@router.post("/chat/message", response_model=schemas.MessageOut)
async def send_message(msg: schemas.MessageCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = db.query(models.Session).filter(
        models.Session.id == msg.session_id,
        models.Session.user_id == current_user.id
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    user_msg = models.Message(session_id=msg.session_id, sender="user", text=msg.text)
    db.add(user_msg)
    db.commit()
    db.refresh(user_msg)

    bot_text = gym_bot_response(msg.text)
    bot_msg = models.Message(session_id=msg.session_id, sender="bot", text=bot_text)
    db.add(bot_msg)
    db.commit()
    db.refresh(bot_msg)

    await ws_manager.manager.send_to_session(msg.session_id, {"sender": "user", "text": msg.text})
    await ws_manager.manager.send_to_session(msg.session_id, {"sender": "bot", "text": bot_text})

    return user_msg

@router.post("/chat/simple")
async def chat_simple(data: dict, db: Session = Depends(get_db)):
    text = (data.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Empty message")
    if len(text) > 2000:
        raise HTTPException(status_code=400, detail="Message too long")

    user_msg = models.Message(session_id=1, sender="user", text=text)
    db.add(user_msg)
    db.commit()

    reply = gym_bot_response(text)
    bot_msg = models.Message(session_id=1, sender="bot", text=reply)
    db.add(bot_msg)
    db.commit()

    return {"reply": reply}

@router.get("/chat/history/{session_id}", response_model=List[schemas.MessageOut])
async def get_history(session_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    session = db.query(models.Session).filter(
        models.Session.id == session_id,
        models.Session.user_id == current_user.id
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return db.query(models.Message).filter(models.Message.session_id == session_id).order_by(models.Message.created_at).all()

@router.websocket("/chat/ws/{session_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    session_id: int,
    token: str = Query(...),
    db: Session = Depends(get_db)
):
    username = auth.decode_token(token)
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        await websocket.close(code=1008)
        return

    session = db.query(models.Session).filter(
        models.Session.id == session_id,
        models.Session.user_id == user.id
    ).first()
    if not session:
        await websocket.close(code=1008)
        return

    await ws_manager.manager.connect(session_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            user_msg = models.Message(session_id=session_id, sender="user", text=data)
            db.add(user_msg)
            db.commit()

            bot_text = gym_bot_response(data)
            bot_msg = models.Message(session_id=session_id, sender="bot", text=bot_text)
            db.add(bot_msg)
            db.commit()

            await ws_manager.manager.send_to_session(session_id, {"sender": "user", "text": data})
            await ws_manager.manager.send_to_session(session_id, {"sender": "bot", "text": bot_text})
    except WebSocketDisconnect:
        ws_manager.manager.disconnect(session_id, websocket)

