from flask import Flask, render_template, request, redirect, session
import sqlite3, hashlib, os
from datetime import datetime

app = Flask(__name__)
app.secret_key = "ironcore_secret_123"

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "gym_data", "gym_management.db")

def hash_password(p):
    return hashlib.sha256(p.encode()).hexdigest()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/", methods=["GET", "POST"])
def login():
    error = ""
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        conn = get_db()
        user = conn.execute(
            "SELECT * FROM players WHERE username=? AND password=?",
            (username, hash_password(password))
        ).fetchone()
        conn.close()
        if user:
            session["player_id"] = user["id"]
            session["player_name"] = user["name"]
            return redirect("/dashboard")
        else:
            error = "اسم المستخدم او الرمز غلط"
    return render_template("login.html", error=error)

@app.route("/dashboard")
def dashboard():
    if "player_id" not in session:
        return redirect("/")
    conn = get_db()
    player = conn.execute("SELECT * FROM players WHERE id=?", (session["player_id"],)).fetchone()
    if not player:
        conn.close()
        session.clear()
        return redirect("/")

    # 1. الكورس ماله بس
    course = conn.execute("SELECT * FROM courses WHERE id=?", (player["course_id"],)).fetchone()

    # 2. احسب كم يوم باقي
    days_left = 0
    is_expired = False
    try:
        end = datetime.fromisoformat(player["subscription_end"])
        days_left = (end - datetime.now()).days
        if days_left < 0:
            is_expired = True
            days_left = 0
    except:
        days_left = 0

    # 3. اذا خلص الاشتراك - سوي اشعار
    if is_expired:
        exists = conn.execute(
            "SELECT * FROM notifications WHERE player_id=? AND message LIKE '%انتهى اشتراكك%' ORDER BY id DESC LIMIT 1",
            (player["id"],)
        ).fetchone()
        if not exists:
            conn.execute(
                "INSERT INTO notifications(player_id, message, created_at, is_sent) VALUES (?,?,?,1)",
                (player["id"], f"انتهى اشتراكك في كورس {course['name'] if course else ''} - جدد اشتراكك", datetime.now().isoformat())
            )
            conn.commit()

    plans = conn.execute(
        "SELECT day_number, exercise_name FROM plans WHERE player_id=? ORDER BY day_number, slot_number",
        (session["player_id"],)
    ).fetchall()

    exercises = {}
    for row in conn.execute("SELECT name, video_url FROM exercises").fetchall():
        exercises[row["name"]] = row["video_url"]

    notifs = conn.execute(
        "SELECT * FROM notifications WHERE player_id=? ORDER BY id DESC LIMIT 5",
        (player["id"],)
    ).fetchall()
    conn.close()

    days = {1:[], 2:[], 3:[], 4:[], 5:[], 6:[]}
    for p in plans:
        days[p["day_number"]].append({
            "name": p["exercise_name"],
            "video": exercises.get(p["exercise_name"], "")
        })

    return render_template("dashboard.html", player=player, days=days, course=course, days_left=days_left, is_expired=is_expired, notifs=notifs)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)