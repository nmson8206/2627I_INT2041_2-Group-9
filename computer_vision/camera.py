import cv2
import mediapipe as mp


cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("Cannot open camera")
    exit(0)

while True:

    ret, frame = cap.read()
    if not ret:
        break

    edges = cv2.Canny(frame,100,200)
    cv2.imshow("Frame", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
