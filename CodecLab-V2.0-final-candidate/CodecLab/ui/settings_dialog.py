from PySide6.QtWidgets import QDialog,QVBoxLayout,QFormLayout,QComboBox,QCheckBox,QDialogButtonBox
from core.settings import CAPACITIES,MODES
class SettingsDialog(QDialog):
    def __init__(self,parent,values):
        super().__init__(parent); self.setWindowTitle('CodecLab Settings'); layout=QVBoxLayout(self); form=QFormLayout(); layout.addLayout(form); self.fields={}
        for key,label,options in [('theme','Theme',('System','Dark','Light')),('rgb_cache_mib','Image cache (MiB)',CAPACITIES),('raw_cache_mib','Raw YUV cache (MiB)',CAPACITIES),('default_overlay','Default overlay',MODES)]:
            w=QComboBox(); w.addItems(list(map(str,options))); w.setCurrentText(str(values[key])); form.addRow(label,w); self.fields[key]=w
        for key,label in [('restore_layout','Restore dock/window layout'),('remember_recent','Remember recent files'),('auto_analysis','Auto-run HM after opening bitstream')]:
            w=QCheckBox(); w.setChecked(values[key]); form.addRow(label,w); self.fields[key]=w
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
    def values(self):return {k:w.isChecked() if isinstance(w,QCheckBox) else w.currentText() for k,w in self.fields.items()}
