import os

import cv2


def capture_samples() -> None:
    cascade_path = os.path.join("engine", "auth", "haarcascade_frontalface_default.xml")
    samples_dir = os.path.join("engine", "auth", "samples")
    os.makedirs(samples_dir, exist_ok=True)

    cam = cv2.VideoCapture(0, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(0)
    if not cam.isOpened():
        raise RuntimeError("Could not open webcam.")

    cam.set(3, 640)
    cam.set(4, 480)
    detector = cv2.CascadeClassifier(cascade_path)

    face_id = input("Enter a Numeric user ID here: ").strip()
    if not face_id.isdigit():
        cam.release()
        raise ValueError("User ID must be a positive integer.")

    print("Taking samples, look at camera...")
    count = 0

    try:
        while True:
            ret, img = cam.read()
            if not ret or img is None:
                break

            converted_image = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            faces = detector.detectMultiScale(converted_image, 1.3, 5)

            for x, y, w, h in faces:
                cv2.rectangle(img, (x, y), (x + w, y + h), (255, 0, 0), 2)
                count += 1
                sample_path = os.path.join(samples_dir, f"face.{face_id}.{count}.jpg")
                cv2.imwrite(sample_path, converted_image[y : y + h, x : x + w])
                cv2.imshow("image", img)

            k = cv2.waitKey(100) & 0xFF
            if k == 27 or count >= 100:
                break
    finally:
        print("Samples taken, closing program...")
        cam.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    capture_samples()
