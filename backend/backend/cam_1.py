import cv2
import time
import threading
import torch
import sqlite3
from datetime import datetime
from ultralytics import YOLO
from collections import defaultdict, deque

# ================= FLASK =================
from flask import Flask, Response, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# ================= SQLITE =================
conn = sqlite3.connect("production_hourly.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS cameraInfo(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cameraName TEXT,
    count INTEGER,
    timestamp TEXT
)
''')

conn.commit()

# ================= CONFIG =================
CAMERAS = {
    "cam9": {
        "ip": "192.168.1.191",
        "name": "CORE RIVETTING"
    },
    "cam10": {
        "ip": "192.168.1.201",
        "name": "BOBBIN PRESSING"
    }
}

USERNAME = "admin"
PASSWORD = "Admin%40123"

MODEL_PATH = r"D:\ai cam final\runs\detect\train\weights\best.pt"

FRAME_W, FRAME_H = 640, 384

DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

# ================= MODEL =================
print("🔄 Loading YOLO model...")
model = YOLO(MODEL_PATH)
model.to(DEVICE)
print("✅ Model Loaded")

# ================= STORAGE =================
latest_frames = {}
processed_frames = {}
locks = {}

counts = defaultdict(int)
counted_ids = defaultdict(set)

# DB save control
last_saved = defaultdict(int)
SAVE_INTERVAL = 10   # save every 10 counts

# ================= INIT =================
for cam_id in CAMERAS:
    latest_frames[cam_id] = None
    processed_frames[cam_id] = None
    locks[cam_id] = threading.Lock()

# ================= DB SAVE =================
def save_to_db(cam_id):
    cam_name = CAMERAS[cam_id]["name"]
    count = counts[cam_id]
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute("""
        INSERT INTO cameraInfo (cameraName, count, timestamp)
        VALUES (?, ?, ?)
    """, (cam_name, count, timestamp))

    conn.commit()

# ================= CAPTURE =================
def capture(cam_id, cam):
    rtsp = f"rtsp://{USERNAME}:{PASSWORD}@{cam['ip']}:554/video/live?channel=1&subtype=1"

    while True:
        cap = cv2.VideoCapture(rtsp, cv2.CAP_FFMPEG)

        if not cap.isOpened():
            print(f"❌ {cam['name']} connection failed. Retrying...")
            time.sleep(2)
            continue

        print(f"✅ {cam['name']} connected")

        while True:
            ret, frame = cap.read()

            if not ret:
                print(f"⚠️ {cam['name']} disconnected. Reconnecting...")
                break

            frame = cv2.resize(frame, (FRAME_W, FRAME_H))

            with locks[cam_id]:
                latest_frames[cam_id] = frame

        cap.release()
        time.sleep(1)

# ================= INFERENCE =================
def inference():
    while True:
        for cam_id in CAMERAS:
            with locks[cam_id]:
                frame = latest_frames[cam_id]

            if frame is None:
                continue

            try:
                results = model.track(frame, persist=True, conf=0.3)[0]

                if results.boxes and results.boxes.id is not None:
                    ids = results.boxes.id.cpu().numpy()

                    for tid in ids:
                        if tid not in counted_ids[cam_id]:
                            counts[cam_id] += 1
                            counted_ids[cam_id].add(tid)

                # SAVE TO DB
                if counts[cam_id] - last_saved[cam_id] >= SAVE_INTERVAL:
                    save_to_db(cam_id)
                    last_saved[cam_id] = counts[cam_id]

                # Draw
                frame = results.plot()

            except Exception as e:
                print(f"⚠️ Inference error: {e}")
                continue

            # Overlay count
            cv2.putText(frame, f"{cam_id} Count: {counts[cam_id]}",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                        (0, 255, 0), 2)

            with locks[cam_id]:
                processed_frames[cam_id] = frame

        time.sleep(0.01)

# ================= VIDEO STREAM =================
def generate_frames(cam_id):
    while True:
        with locks[cam_id]:
            frame = processed_frames.get(cam_id)

        if frame is None:
            time.sleep(0.05)
            continue

        ret, buffer = cv2.imencode('.jpg', frame)
        frame_bytes = buffer.tobytes()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

# ================= ROUTES =================

# Live video
@app.route('/video/<cam_id>')
def video_feed(cam_id):
    return Response(generate_frames(cam_id),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# Live counts
@app.route('/counts')
def get_counts():
    return jsonify(counts)

# DB data
@app.route('/data')
def get_data():
    cursor.execute("SELECT * FROM cameraInfo ORDER BY id DESC LIMIT 100")
    rows = cursor.fetchall()

    data = []
    for row in rows:
        data.append({
            "id": row[0],
            "cameraName": row[1],
            "count": row[2],
            "timestamp": row[3]
        })

    return jsonify(data)

# Health check
@app.route('/')
def home():
    return "🚀 AI Camera Backend Running"

# ================= MAIN =================
if __name__ == "__main__":

    # Start camera threads
    for cam_id, cam in CAMERAS.items():
        threading.Thread(target=capture, args=(cam_id, cam), daemon=True).start()

    # Start inference thread
    threading.Thread(target=inference, daemon=True).start()

    print("🚀 Server Running: http://localhost:5000")

    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)