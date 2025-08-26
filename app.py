from flask import Flask, render_template, request, redirect, url_for, session, abort, flash
from flask_socketio import SocketIO, emit, join_room, leave_room, disconnect
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.orm import sessionmaker, scoped_session
from models import Base, User, ChatRoom, UserRoom, engine
from datetime import datetime
import os, random

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret")
socketio = SocketIO(app, cors_allowed_origins="*")  # serves /socket.io/socket.io.js to the client

SessionLocal = scoped_session(sessionmaker(bind=engine))

COLORS = [
    "#e6194b", "#3cb44b", "#ffe119", "#0082c8", "#f58230", "#911eb4", "#46f0f0", "#f032e6",
    "#d2f53c", "#fabebe", "#008080", "#e6beff", "#aa6e28", "#fffac8", "#800000", "#aaffc3",
    "#808000", "#ffd8b1", "#000080", "#808080", "#000000"
]

def get_db():
    return SessionLocal

def get_or_set_color():
    if "color" not in session:
        session["color"] = random.choice(COLORS)
    return session["color"]

def ensure_logged_in():
    if "username" not in session:
        abort(401)

def log_message(room_name: str, username: str, text: str):
    os.makedirs("logs", exist_ok=True)
    path = os.path.join("logs", f"{room_name}.log")
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] {username}: {text}\n")

def log_system(room_name: str, text: str):
    os.makedirs("logs", exist_ok=True)
    path = os.path.join("logs", f"{room_name}.log")
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"[{ts}] [SYSTEM]: {text}\n")

def user_in_room(db, username: str, room_name: str) -> bool:
    room = db.query(ChatRoom).filter_by(name=room_name).first()
    if not room:
        return False
    user = db.query(User).filter_by(username=username).first()
    if not user:
        return False
    return db.query(UserRoom).filter_by(user_id=user.id, room_id=room.id).first() is not None

@app.route("/", methods=["GET", "POST"])
def index():
    db = get_db()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        mode = request.form.get("mode")

        if not username or not password or mode not in {"login", "register"}:
            flash("Введите имя и пароль.")
            return redirect(url_for("index"))

        user = db.query(User).filter_by(username=username).first()

        if mode == "register":
            if user:
                flash("Такой пользователь уже существует.")
                return redirect(url_for("index"))
            pwd_hash = generate_password_hash(password)
            user = User(username=username, password_hash=pwd_hash)
            db.add(user)
            db.commit()
        else:
            if not user or not check_password_hash(user.password_hash, password):
                flash("Неверные имя или пароль.")
                return redirect(url_for("index"))

        session["username"] = username
        get_or_set_color()
        return redirect(url_for("rooms"))

    return render_template("index.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/rooms", methods=["GET", "POST"])
def rooms():
    ensure_logged_in()
    db = get_db()
    user = db.query(User).filter_by(username=session["username"]).first()
    user_rooms = [ur.room for ur in user.rooms]

    return render_template("rooms.html", username=user.username, rooms=user_rooms)

@app.route("/create_room", methods=["POST"])
def create_room():
    ensure_logged_in()
    db = get_db()
    name = request.form.get("room_name", "").strip()
    if not name:
        return redirect(url_for("rooms"))

    existing = db.query(ChatRoom).filter_by(name=name).first()
    if existing:
        flash("Комната с таким именем уже существует.")
        return redirect(url_for("rooms"))

    room = ChatRoom(name=name)
    db.add(room)
    db.commit()

    user = db.query(User).filter_by(username=session["username"]).first()
    link = UserRoom(user_id=user.id, room_id=room.id)
    db.add(link)
    db.commit()
    log_system(room.name, f"{user.username} создал(а) комнату")
    return redirect(url_for("room_chat", room_name=room.name))

@app.route("/invite", methods=["POST"])
def invite():
    ensure_logged_in()
    db = get_db()
    room_name = request.form.get("room_name", "").strip()
    username = request.form.get("username", "").strip()

    room = db.query(ChatRoom).filter_by(name=room_name).first()
    user = db.query(User).filter_by(username=username).first()
    if not room or not user:
        flash("Проверьте имя комнаты и пользователя.")
        return redirect(url_for("rooms"))

    if db.query(UserRoom).filter_by(user_id=user.id, room_id=room.id).first():
        flash("Пользователь уже в комнате.")
        return redirect(url_for("rooms"))

    db.add(UserRoom(user_id=user.id, room_id=room.id))
    db.commit()
    log_system(room.name, f"{session['username']} пригласил(а) {username}")
    flash(f"Пользователь {username} приглашён в {room.name}.")
    return redirect(url_for("rooms"))

@app.route("/chat/<room_name>")
def room_chat(room_name):
    ensure_logged_in()
    db = get_db()
    if not user_in_room(db, session["username"], room_name):
        abort(403)
    return render_template("chat.html", room_name=room_name, username=session["username"], color=session["color"])

sid_state = {}

@socketio.on("connect")
def handle_connect():
    emit("connected", {"ok": True})

@socketio.on("join")
def on_join(data):
    db = get_db()
    username = session.get("username")
    room = data.get("room")
    if not username or not room or not user_in_room(db, username, room):
        return disconnect()

    join_room(room)
    sid_state[request.sid] = {"room": room, "username": username}

    color = get_or_set_color()
    emit("system", {"text": f"{username} зашёл(ла) в комнату."}, to=room)
    log_system(room, f"{username} вошёл(ла)")

@socketio.on("leave")
def on_leave(data):
    username = session.get("username")
    room = data.get("room")
    if not username or not room:
        return
    leave_room(room)
    emit("system", {"text": f"{username} покинул(а) комнату."}, to=room)
    log_system(room, f"{username} вышел(ла)")

@socketio.on("chat_message")
def handle_chat_message(data):
    db = get_db()
    username = session.get("username")
    room = data.get("room")
    text = (data.get("text") or "").strip()
    if not username or not room or not text:
        return
    if not user_in_room(db, username, room):
        return

    color = get_or_set_color()
    payload = {"username": username, "text": text, "color": color}
    emit("chat_message", payload, to=room)
    log_message(room, username, text)

@socketio.on("disconnect")
def on_disconnect():
    state = sid_state.pop(request.sid, None)
    if state:
        emit("system", {"text": f"{state['username']} отключился(ась)."}, to=state["room"])
        log_system(state["room"], f"{state['username']} отключился(ась)")

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
