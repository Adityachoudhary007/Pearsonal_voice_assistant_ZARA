import os

import cv2

from engine.config import FACE_CONFIDENCE_THRESHOLD


def AuthenticateFace() -> int:
    """Authenticate user via webcam using trained LBPH model. Returns 1 on match, 0 otherwise."""
    trainer_path = os.path.join("engine", "auth", "trainer", "trainer.yml")
    cascade_path = os.path.join("engine", "auth", "haarcascade_frontalface_default.xml")

    if not hasattr(cv2, "face"):
        print("cv2.face missing. Install 'opencv-contrib-python' instead of 'opencv-python'.")
        return 0
    if not os.path.exists(trainer_path) or not os.path.exists(cascade_path):
        print("Face auth model or cascade file not found.")
        return 0

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(trainer_path)
    face_cascade = cv2.CascadeClassifier(cascade_path)
    font = cv2.FONT_HERSHEY_SIMPLEX

    names = ["", "Digambar", "Raghu", "Rahul"]

    cam = cv2.VideoCapture(0, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(0)
    if not cam.isOpened():
        print("Could not open webcam for face authentication.")
        return 0

    cam.set(3, 640)
    cam.set(4, 480)

    min_w = 0.1 * cam.get(3)
    min_h = 0.1 * cam.get(4)
    flag = 0

    try:
        while True:
            ret, img = cam.read()
            if not ret or img is None:
                break

            converted_image = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            faces = face_cascade.detectMultiScale(
                converted_image,
                scaleFactor=1.2,
                minNeighbors=5,
                minSize=(int(min_w), int(min_h)),
            )

            for x, y, w, h in faces:
                cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 2)
                pred_id, distance = recognizer.predict(converted_image[y : y + h, x : x + w])

                if distance < FACE_CONFIDENCE_THRESHOLD and 0 < pred_id < len(names):
                    label = names[pred_id]
                    confidence = f"  {round(max(0.0, 100 - distance))}%"
                    flag = 1
                else:
                    label = "unknown"
                    confidence = f"  {round(max(0.0, 100 - distance))}%"
                    flag = 0

                cv2.putText(img, str(label), (x + 5, y - 5), font, 1, (255, 255, 255), 2)
                cv2.putText(img, str(confidence), (x + 5, y + h - 5), font, 1, (255, 255, 0), 1)

            cv2.imshow("camera", img)

            k = cv2.waitKey(10) & 0xFF
            if k == 27 or flag == 1:
                break
    finally:
        cam.release()
        cv2.destroyAllWindows()

    return flag
