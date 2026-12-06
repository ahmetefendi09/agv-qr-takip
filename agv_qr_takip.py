#!/usr/bin/env python3
import glob
import math
import os
import threading
import time
import urllib.request

os.environ["OPENCV_VIDEOIO_PRIORITY_INTEL_MFX"] = "0"
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "hwaccel;none"

import cv2
import numpy as np
import serial
from pyzbar.pyzbar import ZBarSymbol, decode

CAM_URL = "http://127.0.0.1:8080/video"
BAUD_RATE = 115200

MIN_HIZ = 40
MAX_HIZ = 220
UZAK_PX = 50.0
DUR_PX = 220.0
HOLD_SEC = 0.75  # QR anlik kaybolursa son hizi koruma suresi (saniye)


def find_port() -> str:
    ports = sorted(glob.glob("/dev/ttyUSB*")) + sorted(glob.glob("/dev/ttyACM*"))
    if not ports:
        raise RuntimeError("Arduino Mega seri portu bulunamadi!")
    return ports[0]


class ZeroLagStream:
    """Eski kareleri biriktirmeden her zaman en son gelen kamera karesini tutar."""
    def __init__(self, url: str):
        self.url = url
        self.frame = None
        self.running = True
        self.lock = threading.Lock()
        self.thread = threading.Thread(target=self._reader, daemon=True)
        self.thread.start()

    def _reader(self):
        buf = bytearray()
        try:
            resp = urllib.request.urlopen(self.url, timeout=4.0)
            while self.running:
                chunk = resp.read(32768)
                if not chunk:
                    break
                buf.extend(chunk)

                last_end = buf.rfind(b"\xff\xd9")
                if last_end != -1:
                    last_start = buf.rfind(b"\xff\xd8", 0, last_end)
                    if last_start != -1:
                        jpg = bytes(buf[last_start : last_end + 2])
                        del buf[: last_end + 2]
                        arr = np.frombuffer(jpg, dtype=np.uint8)
                        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                        if img is not None:
                            with self.lock:
                                self.frame = img
                    else:
                        del buf[: last_end + 2]
                elif len(buf) > 131072:
                    buf.clear()
        except Exception as e:
            print(f"[HATA] Kamera akisi kesildi: {e}")

    def read(self):
        with self.lock:
            return self.frame.copy() if self.frame is not None else None

    def stop(self):
        self.running = False


def main():
    port = find_port()
    print(f"[BILGI] Baglanilan seri port: {port}")
    ser = serial.Serial(port, BAUD_RATE, timeout=0.05)
    time.sleep(2.0)

    stream = ZeroLagStream(CAM_URL)

    last_valid_left = 0
    last_valid_right = 0
    last_seen_time = 0.0

    try:
        while True:
            frame = stream.read()
            if frame is None:
                time.sleep(0.005)
                continue

            fh, fw = frame.shape[:2]
            scale = 480.0 / fw if fw > 480 else 1.0
            work = (
                cv2.resize(frame, (int(fw * scale), int(fh * scale)), interpolation=cv2.INTER_AREA)
                if scale < 1.0
                else frame
            )
            wh, ww = work.shape[:2]

            gray = cv2.cvtColor(work, cv2.COLOR_BGR2GRAY)
            qr_list = decode(gray, symbols=[ZBarSymbol.QRCODE])

            now = time.time()

            if qr_list:
                obj = qr_list[0]
                data = obj.data.decode("utf-8", errors="ignore")
                poly = obj.polygon

                if len(poly) == 4:
                    pts = np.array([[p.x, p.y] for p in poly], dtype=np.float32)
                    e0 = math.hypot(pts[1][0] - pts[0][0], pts[1][1] - pts[0][1])
                    e1 = math.hypot(pts[2][0] - pts[1][0], pts[2][1] - pts[1][1])
                    e2 = math.hypot(pts[3][0] - pts[2][0], pts[3][1] - pts[2][1])
                    e3 = math.hypot(pts[0][0] - pts[3][0], pts[0][1] - pts[3][1])
                    width_px = (e0 + e1 + e2 + e3) * 0.25
                    cx = (pts[0][0] + pts[1][0] + pts[2][0] + pts[3][0]) * 0.25
                else:
                    r = obj.rect
                    pts = np.array(
                        [
                            [r.left, r.top],
                            [r.left + r.width, r.top],
                            [r.left + r.width, r.top + r.height],
                            [r.left, r.top + r.height],
                        ],
                        dtype=np.float32,
                    )
                    width_px = (r.width + r.height) * 0.5
                    cx = r.left + r.width * 0.5

                offset = max(-1.0, min(1.0, (cx - ww * 0.5) / (ww * 0.40)))

                pts_orig = (pts / scale).astype(np.int32)
                cv2.polylines(frame, [pts_orig], True, (34, 220, 110), 2)

                if width_px >= DUR_PX:
                    left_pwm = 0
                    right_pwm = 0
                    info = f"QR YAKIN ({int(width_px)}px) -> DUR"
                else:
                    oran = max(0.0, min(1.0, (DUR_PX - width_px) / (DUR_PX - UZAK_PX)))
                    base_pwm = int(MIN_HIZ + oran * (MAX_HIZ - MIN_HIZ))

                    turn = int(offset * base_pwm * 0.95)
                    left_pwm = max(0, min(255, base_pwm + turn))
                    right_pwm = max(0, min(255, base_pwm - turn))
                    
                    label = data if data else "QR"
                    info = f"{label} | W:{int(width_px)}px | L:{left_pwm} R:{right_pwm}"
                    print(f"Mesafe W:{int(width_px)}px -> Sol PWM: {left_pwm}, Sag PWM: {right_pwm}")

                last_valid_left = left_pwm
                last_valid_right = right_pwm
                last_seen_time = now
            else:
                if (now - last_seen_time) <= HOLD_SEC and (last_valid_left > 0 or last_valid_right > 0):
                    left_pwm = last_valid_left
                    right_pwm = last_valid_right
                    info = f"TAKIP KORUNUYOR | L:{left_pwm} R:{right_pwm}"
                else:
                    left_pwm = 0
                    right_pwm = 0
                    info = "QR ARANIYOR -> DUR (0, 0)"

            ser.write(f"<{left_pwm},{right_pwm}>\n".encode("utf-8"))

            cv2.rectangle(frame, (8, 8), (fw - 8, 36), (15, 23, 42), -1)
            cv2.putText(frame, info, (14, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (74, 222, 128), 2)
            cv2.imshow("AGV QR Takip (pyzbar)", frame)

            if cv2.waitKey(1) & 0xFF == 27:
                break
    finally:
        stream.stop()
        ser.write(b"<0,0>\n")
        ser.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
