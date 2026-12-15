from app.ui.crop_dialog import CropDialog


class RegionDialog(CropDialog):
    """Reuse V1's original-pixel rectangular selection without cropping the map."""
    def __init__(self, asset, parent=None):
        super().__init__(asset, parent)
        self.setWindowTitle("区域检测 · 拖出需要重新分析的区域")
        self.description.setText("左键拖出检测区域；滚轮缩放，中键平移。\n保留地图和已接受墙体，生成此区域的待审核候选。")

    def update_description(self):
        x1, y1, x2, y2 = self.box
        self.description.setText(f"检测区域：X {x1} / Y {y1} / 宽 {x2-x1} / 高 {y2-y1} px\n采用当前检测设置，区域外的待审核候选保留。")
