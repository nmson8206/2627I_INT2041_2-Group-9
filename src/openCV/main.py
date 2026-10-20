import cv2

cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("loi 0")
    exit()

while True:
    ret, frame = cap.read()
    if not ret:
        print("khong nhan duoc tin hieu hinh anh")
        break

    cv2.imshow('frame',frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
