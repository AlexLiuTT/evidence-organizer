import os
import sys
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QListWidget, QListWidgetItem, QFileDialog, 
                             QLabel, QComboBox, QMessageBox, QAbstractItemView, QCheckBox)
from PyQt6.QtGui import QIcon, QPixmap, QImage
from PyQt6.QtCore import Qt, QSize, QThread, pyqtSignal

from PIL import Image, ImageQt
import image_processor
import document_exporter

class WorkerThread(QThread):
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, image_paths):
        super().__init__()
        self.image_paths = image_paths

    def run(self):
        results = []
        total = len(self.image_paths)
        for i, path in enumerate(self.image_paths):
            try:
                # This returns a PIL Image and the rotation angle
                img, angle = image_processor.detect_and_fix_orientation(path)
                results.append({'path': path, 'image_obj': img, 'angle': angle})
                self.progress.emit(i + 1, total)
            except Exception as e:
                self.error.emit(f"Error processing {os.path.basename(path)}: {str(e)}")
        self.finished.emit(results)

class ImageListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setIconSize(QSize(150, 150))
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setSpacing(10)
        self.setAcceptDrops(True)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.accept()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            event.accept()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
            paths = []
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    path = url.toLocalFile()
                    if path.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.gif')):
                        paths.append(path)
                    elif os.path.isdir(path):
                        # Add all images from folder
                        for file in os.listdir(path):
                            if file.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.gif')):
                                paths.append(os.path.join(path, file))
            if paths:
                self.parent().parent().add_images(paths)
        else:
            super().dropEvent(event)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("证据整理助手")
        self.setGeometry(100, 100, 800, 600)
        self.image_data = [] # List to keep track of processed PIL images
        self.init_ui()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # Toolbar
        toolbar_layout = QHBoxLayout()
        
        btn_add = QPushButton("添加图片/文件夹")
        btn_add.clicked.connect(self.select_files)
        
        btn_clear = QPushButton("清空")
        btn_clear.clicked.connect(self.clear_images)
        
        self.btn_auto_rotate = QPushButton("一键自动纠正方向")
        self.btn_auto_rotate.clicked.connect(self.auto_rotate)
        
        btn_rotate_left = QPushButton("左转 90°")
        btn_rotate_left.clicked.connect(lambda: self.manual_rotate(90))
        
        btn_rotate_right = QPushButton("右转 90°")
        btn_rotate_right.clicked.connect(lambda: self.manual_rotate(-90))
        
        lbl_layout = QLabel("排版模式:")
        self.combo_layout = QComboBox()
        self.combo_layout.addItems(["一页1图", "一页2图", "一页3图", "一页4图"])
        self.combo_layout.setCurrentIndex(1) # Default 2 images per page
        
        lbl_orient = QLabel("纸张:")
        self.combo_orient = QComboBox()
        self.combo_orient.addItems(["纵向", "横向"])
        self.combo_orient.setCurrentIndex(0)
        
        lbl_mixed = QLabel("混合:")
        self.combo_mixed = QComboBox()
        self.combo_mixed.addItems(["横竖混合:上下排", "横竖混合:左右排"])
        self.combo_mixed.setCurrentIndex(0)
        
        self.chk_compress = QCheckBox("压缩体积")
        self.chk_compress.setChecked(True)
        
        btn_export_pdf = QPushButton("导出 PDF")
        btn_export_pdf.clicked.connect(lambda: self.export_document("pdf"))
        
        btn_export_docx = QPushButton("导出 Word")
        btn_export_docx.clicked.connect(lambda: self.export_document("docx"))

        toolbar_layout.addWidget(btn_add)
        toolbar_layout.addWidget(btn_clear)
        toolbar_layout.addWidget(self.btn_auto_rotate)
        toolbar_layout.addWidget(btn_rotate_left)
        toolbar_layout.addWidget(btn_rotate_right)
        toolbar_layout.addStretch()
        toolbar_layout.addWidget(lbl_layout)
        toolbar_layout.addWidget(self.combo_layout)
        toolbar_layout.addWidget(lbl_orient)
        toolbar_layout.addWidget(self.combo_orient)
        toolbar_layout.addWidget(lbl_mixed)
        toolbar_layout.addWidget(self.combo_mixed)
        toolbar_layout.addWidget(self.chk_compress)
        toolbar_layout.addWidget(btn_export_pdf)
        toolbar_layout.addWidget(btn_export_docx)

        # Image List
        self.list_widget = ImageListWidget(self)

        # Status Bar
        self.statusBar().showMessage("准备就绪。请拖拽图片或文件夹到窗口中。")

        main_layout.addLayout(toolbar_layout)
        main_layout.addWidget(self.list_widget)

    def select_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "选择图片", "", "Images (*.png *.xpm *.jpg *.jpeg *.bmp)")
        if paths:
            self.add_images(paths)

    def add_images(self, paths):
        # Initial load without auto-rotation (just display)
        for path in paths:
            try:
                img = Image.open(path)
                # Keep a reference
                self.image_data.append({'path': path, 'image_obj': img})
                self.add_thumbnail_to_list(img, path)
            except Exception as e:
                print(f"Failed to load {path}: {e}")
        self.statusBar().showMessage(f"已加载 {len(self.image_data)} 张图片")

    def add_thumbnail_to_list(self, pil_image, path):
        # Create thumbnail for display
        import io
        thumb = pil_image.copy()
        thumb.thumbnail((150, 150))
        
        # 修复缩略图花屏问题：先转换为 RGB，然后通过二进制数据加载，避免 ImageQt 的内存释放 bug
        if thumb.mode != 'RGB':
            thumb = thumb.convert('RGB')
            
        byte_io = io.BytesIO()
        thumb.save(byte_io, format='PNG')
        
        pixmap = QPixmap()
        pixmap.loadFromData(byte_io.getvalue())
        
        item = QListWidgetItem(os.path.basename(path))
        item.setIcon(QIcon(pixmap))
        item.setData(Qt.ItemDataRole.UserRole, path) # Store original path to link with data
        self.list_widget.addItem(item)

    def clear_images(self):
        self.list_widget.clear()
        self.image_data.clear()
        self.statusBar().showMessage("已清空")

    def manual_rotate(self, angle):
        selected_items = self.list_widget.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "提示", "请先在列表中点击选中要旋转的图片")
            return
            
        for item in selected_items:
            path = item.data(Qt.ItemDataRole.UserRole)
            for data in self.image_data:
                if data['path'] == path:
                    # PIL rotate is counter-clockwise.
                    data['image_obj'] = data['image_obj'].rotate(angle, expand=True)
                    # Update thumbnail
                    import io
                    thumb = data['image_obj'].copy()
                    thumb.thumbnail((150, 150))
                    if thumb.mode != 'RGB':
                        thumb = thumb.convert('RGB')
                    byte_io = io.BytesIO()
                    thumb.save(byte_io, format='PNG')
                    pixmap = QPixmap()
                    pixmap.loadFromData(byte_io.getvalue())
                    item.setIcon(QIcon(pixmap))
                    break
                    
        # 强制刷新UI渲染，消除残影
        QApplication.processEvents()
        self.list_widget.viewport().update()

    def auto_rotate(self):
        if not self.image_data:
            return
            
        self.btn_auto_rotate.setEnabled(False)
        self.statusBar().showMessage("正在使用 Tesseract 分析文字方向，请稍候...")
        
        # We need to process based on the current order in the list widget
        current_paths = []
        for i in range(self.list_widget.count()):
            current_paths.append(self.list_widget.item(i).data(Qt.ItemDataRole.UserRole))
            
        self.worker = WorkerThread(current_paths)
        self.worker.progress.connect(self.update_progress)
        self.worker.finished.connect(self.on_auto_rotate_finished)
        self.worker.error.connect(self.show_error)
        self.worker.start()

    def update_progress(self, current, total):
        self.statusBar().showMessage(f"处理中: {current}/{total}")

    def on_auto_rotate_finished(self, results):
        self.list_widget.clear()
        self.image_data = results # Update data with rotated images
        
        for item in self.image_data:
            self.add_thumbnail_to_list(item['image_obj'], item['path'])
            
        self.btn_auto_rotate.setEnabled(True)
        self.statusBar().showMessage("方向纠正完成！")

    def show_error(self, err_msg):
        QMessageBox.warning(self, "错误", err_msg)

    def get_current_ordered_data(self):
        ordered_data = []
        # Match current UI list order with our internal data
        for i in range(self.list_widget.count()):
            path = self.list_widget.item(i).data(Qt.ItemDataRole.UserRole)
            for data in self.image_data:
                if data['path'] == path:
                    ordered_data.append(data)
                    break
        return ordered_data

    def export_document(self, doc_type):
        if self.list_widget.count() == 0:
            QMessageBox.warning(self, "警告", "没有可导出的图片。")
            return
            
        ordered_data = self.get_current_ordered_data()
        layout_num = self.combo_layout.currentIndex() + 1
        orient_str = "landscape" if self.combo_orient.currentIndex() == 1 else "portrait"
        mixed_policy = "top_bottom" if self.combo_mixed.currentIndex() == 0 else "side_by_side"
        compress_img = self.chk_compress.isChecked()
        
        if doc_type == "pdf":
            save_path, _ = QFileDialog.getSaveFileName(self, "保存 PDF", "证据整理.pdf", "PDF Files (*.pdf)")
            if save_path:
                try:
                    self.statusBar().showMessage("正在生成 PDF...")
                    document_exporter.export_to_pdf(ordered_data, save_path, layout_num, orient_str, compress_img, mixed_policy)
                    self.statusBar().showMessage("PDF 导出成功！")
                    QMessageBox.information(self, "成功", f"成功导出到:\n{save_path}")
                except Exception as e:
                    QMessageBox.critical(self, "错误", f"导出 PDF 失败:\n{str(e)}")
                    
        elif doc_type == "docx":
            save_path, _ = QFileDialog.getSaveFileName(self, "保存 Word", "证据整理.docx", "Word Documents (*.docx)")
            if save_path:
                try:
                    self.statusBar().showMessage("正在生成 Word 文档...")
                    document_exporter.export_to_docx(ordered_data, save_path, layout_num, orient_str, compress_img, mixed_policy)
                    self.statusBar().showMessage("Word 导出成功！")
                    QMessageBox.information(self, "成功", f"成功导出到:\n{save_path}")
                except Exception as e:
                    QMessageBox.critical(self, "错误", f"导出 Word 失败:\n{str(e)}")

def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
