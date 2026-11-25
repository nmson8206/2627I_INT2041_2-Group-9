Thư mục chứa model đã train.

- `posture6.joblib`: model tư thế app đang dùng (main.py, AI_ML/posture6_service.py).
  GOOD và 4 tư thế xấu: cúi / gù người về trước, nghiêng đầu, lệch người, ngả ra sau.
  Train lại bằng `python train_posture_model.py` (đọc data/posture_landmarks_6/*.csv),
  báo cáo ở reports/posture6_cv.txt. File này được đưa lên git; các model khác bị .gitignore.
