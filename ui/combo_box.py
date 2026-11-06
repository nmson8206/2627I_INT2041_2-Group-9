"""ComboBox cập nhật bố cục danh sách trước khi Qt tính kích thước popup."""

from PySide6.QtWidgets import QComboBox


class StyledComboBox(QComboBox):
    def showPopup(self) -> None:  # noqa: N802 - Qt override
        # Khôi phục lựa chọn trước khi nạp QSS có thể cache chiều cao dòng
        # của font mặc định. Polish rồi layout lại ngay trước khi mở để cả
        # hàng và container dùng cùng kích thước (kể cả lần đầu sau startup).
        view = self.view()
        view.ensurePolished()
        view.doItemsLayout()
        super().showPopup()
