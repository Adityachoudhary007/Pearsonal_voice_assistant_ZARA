import os

import cv2
import numpy as np
from PIL import Image


def train_model() -> None:
    samples_path = os.path.join("engine", "auth", "samples")
    cascade_path = os.path.join("engine", "auth", "haarcascade_frontalface_default.xml")
    trainer_dir = os.path.join("engine", "auth", "trainer")
    os.makedirs(trainer_dir, exist_ok=True)

    if not hasattr(cv2, "face"):
        raise RuntimeError("cv2.face missing. Install 'opencv-contrib-python'.")

    recognizer = cv2.face.LBPHFaceRecognizer_create()
    detector = cv2.CascadeClassifier(cascade_path)

    image_paths = [
        os.path.join(samples_path, f)
        for f in os.listdir(samples_path)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    ]
    face_samples = []
    ids = []

    for image_path in image_paths:
        gray_img = Image.open(image_path).convert("L")
        img_arr = np.array(gray_img, "uint8")

        parts = os.path.basename(image_path).split(".")
        if len(parts) < 3 or not parts[1].isdigit():
            continue
        face_id = int(parts[1])

        faces = detector.detectMultiScale(img_arr)
        for x, y, w, h in faces:
            face_samples.append(img_arr[y : y + h, x : x + w])
            ids.append(face_id)

    if not face_samples:
        raise RuntimeError(f"No face samples found in {samples_path}.")

    print("Training faces. Please wait...")
    recognizer.train(face_samples, np.array(ids))
    trainer_path = os.path.join(trainer_dir, "trainer.yml")
    recognizer.write(trainer_path)
    print(f"Model trained and saved to {trainer_path}.")


if __name__ == "__main__":
    train_model()
