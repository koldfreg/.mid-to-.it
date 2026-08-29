"""XP-style PySide6 GUI for MIDI ↔ IT converter."""
from pathlib import Path
from typing import Optional
import sys

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QFileDialog, QProgressBar,
    QGroupBox, QCheckBox, QStatusBar, QMessageBox, QFrame, QLineEdit
)
from PySide6.QtCore import Qt, QThread, Signal, Slot
from PySide6.QtGui import QFont, QIcon, QPixmap

from .converter import MidiToItConverter, ItToMidiConverter, auto_output_path, get_downloads_folder
from .midi_parser import parse_midi


def get_asset_path(name: str) -> Path:
    """Return a bundled asset path in source and frozen builds."""
    bundle_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return bundle_dir / name


def get_app_icon() -> QIcon:
    """Load the bundled application icon in source and frozen builds."""
    icon_path = get_asset_path("midtoit.png")
    return QIcon(str(icon_path)) if icon_path.exists() else QIcon()


class ConversionWorker(QThread):
    """Worker thread for running conversions without blocking GUI."""
    progress_updated = Signal(str, float)
    conversion_finished = Signal(object)  # ConversionResult

    def __init__(self, converter, input_path: Path, output_path: Path, song_name: str = "Converted MIDI"):
        super().__init__()
        self.converter = converter
        self.input_path = input_path
        self.output_path = output_path
        self.song_name = song_name

    def run(self):
        self.converter.set_progress_callback(self._progress_callback)
        result = self.converter.convert(self.input_path, self.output_path, self.song_name)
        self.conversion_finished.emit(result)

    def _progress_callback(self, message: str, progress: float):
        self.progress_updated.emit(message, progress)


class MidiToItGui(QMainWindow):
    """Main application window with a polished desktop-retro appearance."""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MIDI ↔ IT Converter")
        self.setWindowIcon(get_app_icon())
        self.setFixedSize(560, 510)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowCloseButtonHint)
        
        checkmark_url = get_asset_path("checkmark.svg").as_posix()
        self.setStyleSheet("""
            QMainWindow {
                background-color: #D7D4C8;
            }
            QWidget {
                color: #1A2433;
                font-family: "DejaVu Sans", "Trebuchet MS", sans-serif;
                font-size: 12px;
            }
            QFrame#titlePanel {
                background-color: #173E78;
                border: 2px solid #0B2754;
                border-bottom-color: #7EADDF;
            }
            QLabel#titleLabel {
                color: #FFFFFF;
                font-family: "Bitstream Charter", "DejaVu Serif", serif;
                font-size: 20px;
                font-weight: bold;
            }
            QLabel#subtitleLabel {
                color: #D7E7FA;
                font-size: 11px;
            }
            QLabel#fieldLabel {
                color: #34445A;
                font-weight: bold;
            }
            QGroupBox {
                font-weight: bold;
                color: #173E78;
                background-color: #E9E7DE;
                border: 1px solid #8D938F;
                border-radius: 3px;
                margin-top: 10px;
                padding: 12px 10px 10px 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 5px;
                left: 8px;
                background-color: #D7D4C8;
            }
            QPushButton {
                background-color: #F6F5F0;
                border: 1px solid #66717D;
                border-top-color: #FFFFFF;
                border-left-color: #FFFFFF;
                border-radius: 2px;
                padding: 6px 14px;
                min-width: 92px;
            }
            QPushButton:hover {
                background-color: #FFFFFF;
                border-color: #24558F;
            }
            QPushButton:pressed {
                background-color: #D9D9D4;
                border-top-color: #66717D;
                border-left-color: #66717D;
                border-bottom-color: #FFFFFF;
                border-right-color: #FFFFFF;
            }
            QPushButton:disabled {
                background-color: #E1E0DB;
                color: #8B8B86;
                border-color: #A6A6A1;
            }
            QPushButton#convertButton {
                background-color: #1E5799;
                color: #FFFFFF;
                border-color: #0C356B;
                border-top-color: #6FA4D9;
                font-weight: bold;
                font-size: 13px;
            }
            QPushButton#convertButton:hover {
                background-color: #2866AA;
            }
            QComboBox {
                background-color: #FFFFFF;
                border: 1px solid #77818B;
                border-radius: 2px;
                padding: 6px 28px 6px 8px;
                min-width: 150px;
            }
            QComboBox:hover, QComboBox:focus {
                border-color: #24558F;
            }
            QLineEdit {
                background-color: #FFFFFF;
                color: #000000;
                border: 1px solid #77818B;
                border-radius: 2px;
                padding: 6px 8px;
                selection-background-color: #2B66A4;
                selection-color: #FFFFFF;
            }
            QLineEdit:hover, QLineEdit:focus {
                border-color: #24558F;
            }
            QComboBox::drop-down {
                width: 22px;
                border-left: 1px solid #A9AFB4;
                background-color: #E3E5E3;
            }
            QComboBox QAbstractItemView {
                background-color: #FFFFFF;
                border: 1px solid #64717F;
                selection-background-color: #2B66A4;
                selection-color: #FFFFFF;
            }
            QCheckBox {
                color: #263544;
                spacing: 7px;
                padding: 2px 0;
            }
            QCheckBox::indicator {
                width: 14px;
                height: 14px;
            }
            QCheckBox::indicator:unchecked {
                border: 1px solid #697682;
                border-top-color: #4F5B66;
                background-color: #FFFFFF;
            }
            QCheckBox::indicator:checked {
                border: 1px solid #315982;
                background-color: #FFFFFF;
                image: url(__CHECKMARK__);
            }
            QProgressBar {
                border: 1px solid #78838B;
                border-radius: 2px;
                text-align: center;
                background-color: #F8F8F6;
                color: #1D3557;
                min-height: 18px;
            }
            QProgressBar::chunk {
                background-color: #3B78B4;
                width: 8px;
            }
            QLabel {
                color: #1A2433;
            }
            QLabel#inputValue {
                background-color: #FFFFFF;
                border: 1px solid #8C969E;
                border-radius: 2px;
                padding: 7px 8px;
                color: #25384A;
            }
            QLabel#outputValue {
                color: #21603C;
                padding: 5px 2px;
                font-style: italic;
            }
            QStatusBar {
                background-color: #E7E5DD;
                border-top: 1px solid #A9AAA4;
                color: #485461;
            }
            QToolTip {
                background-color: #FFF8C8;
                color: #202A35;
                border: 1px solid #8D7B35;
            }
            QMessageBox, QDialog {
                background-color: #E9E7DE;
                color: #172B4D;
            }
            QMessageBox QLabel, QMessageBox QLabel#qt_msgbox_label,
            QMessageBox QLabel#qt_msgboxex_icon_label {
                background-color: transparent;
                color: #172B4D;
                font-family: "DejaVu Sans", "Trebuchet MS", sans-serif;
            }
            QMessageBox QPushButton {
                background-color: #F6F5F0;
                color: #173E78;
                border: 1px solid #607080;
                border-top-color: #FFFFFF;
                border-left-color: #FFFFFF;
                min-width: 88px;
                padding: 6px 16px;
            }
            QMessageBox QPushButton:hover {
                background-color: #FFFFFF;
                color: #0B356B;
                border-color: #24558F;
            }
        """.replace("__CHECKMARK__", checkmark_url))
        # QMessageBox instances are top-level windows, so also apply the
        # palette globally to keep their text readable under dark system themes.
        QApplication.instance().setStyleSheet(self.styleSheet())
        
        self._setup_ui()
        self._worker: Optional[ConversionWorker] = None
    
    def _setup_ui(self):
        """Set up the user interface."""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 14)
        
        # Title banner
        title_panel = QFrame()
        title_panel.setObjectName("titlePanel")
        title_layout = QVBoxLayout(title_panel)
        title_layout.setContentsMargins(16, 10, 16, 10)
        title_layout.setSpacing(1)
        title_label = QLabel("MIDI ↔ IT Converter")
        title_label.setObjectName("titleLabel")
        title_font = QFont("Bitstream Charter", 18, QFont.Weight.Bold)
        title_label.setFont(title_font)
        subtitle_label = QLabel("Classic tracker modules, from your MIDI files")
        subtitle_label.setObjectName("subtitleLabel")
        title_layout.addWidget(title_label)
        title_layout.addWidget(subtitle_label)
        layout.addWidget(title_panel)
        
        # Direction selection
        direction_layout = QHBoxLayout()
        direction_label = QLabel("Conversion direction")
        direction_label.setObjectName("fieldLabel")
        direction_layout.addWidget(direction_label)
        self.direction_combo = QComboBox()
        self.direction_combo.addItems(["MIDI → IT", "IT → MIDI"])
        self.direction_combo.setCurrentIndex(0)
        self.direction_combo.currentIndexChanged.connect(self._on_direction_changed)
        direction_layout.addWidget(self.direction_combo)
        direction_layout.addStretch()
        layout.addLayout(direction_layout)
        
        # File selection
        file_group = QGroupBox("File Selection")
        file_layout = QVBoxLayout()
        
        # Input file
        input_layout = QHBoxLayout()
        input_field_label = QLabel("Input file")
        input_field_label.setObjectName("fieldLabel")
        input_layout.addWidget(input_field_label)
        self.input_label = QLabel("No file selected")
        self.input_label.setObjectName("inputValue")
        self.input_label.setMinimumWidth(255)
        self.input_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.browse_input_btn = QPushButton("Browse...")
        self.browse_input_btn.clicked.connect(self._browse_input)
        input_layout.addWidget(self.input_label, 1)
        input_layout.addWidget(self.browse_input_btn)
        file_layout.addLayout(input_layout)
        
        # Output info (auto-generated)
        output_layout = QHBoxLayout()
        output_field_label = QLabel("Output")
        output_field_label.setObjectName("fieldLabel")
        output_layout.addWidget(output_field_label)
        self.output_label = QLabel("Will be saved to Downloads folder")
        self.output_label.setObjectName("outputValue")
        output_layout.addWidget(self.output_label, 1)
        file_layout.addLayout(output_layout)

        # Custom output filename
        custom_output_layout = QHBoxLayout()
        custom_output_label = QLabel("Filename")
        custom_output_label.setObjectName("fieldLabel")
        custom_output_layout.addWidget(custom_output_label)
        self.custom_output_edit = QLineEdit()
        self.custom_output_edit.setPlaceholderText("Leave empty for auto-generated name")
        self.custom_output_edit.setStyleSheet("background-color: #FFFFFF; color: #000000;")
        self.custom_output_edit.textChanged.connect(self._update_output_label)
        custom_output_layout.addWidget(self.custom_output_edit, 1)
        file_layout.addLayout(custom_output_layout)

        file_group.setLayout(file_layout)
        layout.addWidget(file_group)

        # Options
        options_group = QGroupBox("Options")
        options_layout = QVBoxLayout()

        self.auto_detect_cb = QCheckBox("Auto-detect programs used")
        self.auto_detect_cb.setChecked(True)
        options_layout.addWidget(self.auto_detect_cb)

        self.quantize_cb = QCheckBox("Quantize to 64 rows/pattern")
        self.quantize_cb.setChecked(True)
        options_layout.addWidget(self.quantize_cb)

        # Song name
        song_name_layout = QHBoxLayout()
        song_name_label = QLabel("Song name")
        song_name_label.setObjectName("fieldLabel")
        song_name_layout.addWidget(song_name_label)
        self.song_name_edit = QLineEdit()
        self.song_name_edit.setPlaceholderText("Converted MIDI")
        self.song_name_edit.setStyleSheet("background-color: #FFFFFF; color: #000000;")
        song_name_layout.addWidget(self.song_name_edit, 1)
        options_layout.addLayout(song_name_layout)

        options_group.setLayout(options_layout)
        layout.addWidget(options_group)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Convert button
        self.convert_btn = QPushButton("Convert")
        self.convert_btn.setObjectName("convertButton")
        self.convert_btn.setFixedHeight(35)
        self.convert_btn.setFont(QFont("Tahoma", 10, QFont.Weight.Bold))
        self.convert_btn.clicked.connect(self._on_convert)
        layout.addWidget(self.convert_btn)
        
        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")
        
        # Initialize converters
        self._converter = MidiToItConverter()
        self._it_converter = ItToMidiConverter()
        
        # Update output label initially
        self._on_direction_changed()
    
    def _on_direction_changed(self):
        """Handle direction change."""
        direction = self.direction_combo.currentText()
        if direction == "MIDI → IT":
            self.browse_input_btn.setText("Browse MIDI...")
            self.input_label.setText("No MIDI file selected")
            self.status_bar.showMessage("Select a MIDI file to convert to IT format")
        else:
            self.browse_input_btn.setText("Browse IT...")
            self.input_label.setText("No IT file selected")
            self.status_bar.showMessage("Select an IT file to convert to MIDI format")
        
        self._update_output_label()
    
    def _browse_input(self):
        """Browse for input file."""
        direction = self.direction_combo.currentText()
        if direction == "MIDI → IT":
            file_filter = "MIDI Files (*.mid *.midi);;All Files (*)"
            start_dir = str(Path.home())
        else:
            file_filter = "IT Files (*.it);;All Files (*)"
            start_dir = str(Path.home())
        
        dialog = QFileDialog(
            self,
            f"Select {'MIDI' if direction == 'MIDI → IT' else 'IT'} File",
            start_dir,
            file_filter,
        )
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        dialog.setStyleSheet("""
            QFileDialog {
                background-color: #ECE9D8;
                color: #000000;
            }
            QFileDialog QLabel, QFileDialog QCheckBox {
                color: #000000;
            }
            QFileDialog QLineEdit, QFileDialog QComboBox {
                background-color: #FFFFFF;
                color: #000000;
                border: 1px solid #808080;
                padding: 3px;
            }
            QFileDialog QPushButton {
                min-width: 75px;
                padding: 4px 10px;
                background-color: #F0F0F0;
                color: #000000;
                border: 1px solid #808080;
                border-radius: 2px;
            }
            QFileDialog QPushButton:hover {
                background-color: #FFFFFF;
            }
            QFileDialog QListView, QFileDialog QTreeView {
                background-color: #FFFFFF;
                color: #000000;
                selection-background-color: #316AC5;
                selection-color: #FFFFFF;
            }
        """)

        file_path = ""
        if dialog.exec() == QFileDialog.DialogCode.Accepted:
            selected_files = dialog.selectedFiles()
            if selected_files:
                file_path = selected_files[0]
        
        if file_path:
            self.input_label.setText(file_path)
            self.input_label.setToolTip(file_path)
            self._update_output_label()
            self.status_bar.showMessage(f"Selected: {Path(file_path).name}")
    
    def _update_output_label(self):
        """Update output file label based on input."""
        input_text = self.input_label.text()
        if input_text in ["No file selected", "No MIDI file selected", "No IT file selected"]:
            self.output_label.setText("Will be saved to Downloads folder")
            return

        input_path = Path(input_text)
        direction = self.direction_combo.currentText()
        custom_name = self.custom_output_edit.text().strip()

        if custom_name:
            if direction == "MIDI → IT":
                output_path = get_downloads_folder() / f"{custom_name}.it"
            else:
                output_path = get_downloads_folder() / f"{custom_name}.mid"
        else:
            if direction == "MIDI → IT":
                output_path = auto_output_path(input_path, "midi_to_it")
            else:
                output_path = auto_output_path(input_path, "it_to_midi")

        self.output_label.setText(f"→ {output_path.name}")
        self.output_label.setToolTip(str(output_path))
    
    def _on_convert(self):
        """Handle convert button click."""
        input_text = self.input_label.text()
        if input_text in ["No file selected", "No MIDI file selected", "No IT file selected"]:
            QMessageBox.warning(self, "No File Selected", "Please select an input file first.")
            return

        input_path = Path(input_text)
        if not input_path.exists():
            QMessageBox.critical(self, "File Not Found", f"Input file not found:\n{input_path}")
            return

        direction = self.direction_combo.currentText()
        custom_name = self.custom_output_edit.text().strip()

        if custom_name:
            if direction == "MIDI → IT":
                output_path = get_downloads_folder() / f"{custom_name}.it"
            else:
                output_path = get_downloads_folder() / f"{custom_name}.mid"
        else:
            if direction == "MIDI → IT":
                output_path = auto_output_path(input_path, "midi_to_it")
            else:
                output_path = auto_output_path(input_path, "it_to_midi")

        song_name = self.song_name_edit.text().strip() or "Converted MIDI"

        if direction == "MIDI → IT":
            converter = self._converter
        else:
            converter = self._it_converter

        # Disable UI during conversion
        self.setEnabled(False)
        self.convert_btn.setText("Converting...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_bar.showMessage("Starting conversion...")

        # Start worker thread
        self._worker = ConversionWorker(converter, input_path, output_path, song_name)
        self._worker.progress_updated.connect(self._on_progress_updated)
        self._worker.conversion_finished.connect(self._on_conversion_finished)
        self._worker.start()
    
    @Slot(str, float)
    def _on_progress_updated(self, message: str, progress: float):
        """Update progress bar and status."""
        self.progress_bar.setValue(int(progress * 100))
        self.status_bar.showMessage(message)
    
    @Slot(object)
    def _on_conversion_finished(self, result):
        """Handle conversion completion."""
        # Re-enable UI
        self.setEnabled(True)
        self.convert_btn.setText("Convert")
        self.progress_bar.setVisible(False)
        
        if result.success:
            self.status_bar.showMessage(f"Conversion successful! Saved to: {result.output_path.name}")
            QMessageBox.information(
                self,
                "Conversion Complete",
                f"Successfully converted file!\n\n"
                f"Output: {result.output_path.name}\n"
                f"Location: {result.output_path.parent}\n\n"
                f"Stats:\n"
                f"  Notes: {result.stats.get('notes', 0)}\n"
                f"  Programs: {result.stats.get('programs', 0)}\n"
                f"  Samples: {result.stats.get('samples', 0)}\n"
                f"  Patterns: {result.stats.get('patterns', 0)}"
            )
        else:
            self.status_bar.showMessage(f"Conversion failed: {result.error_message}")
            QMessageBox.critical(
                self,
                "Conversion Failed",
                f"Conversion failed:\n\n{result.error_message}"
            )


def main():
    """Run the GUI application."""
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    
    # Set application properties for XP feel
    app.setApplicationName("MIDI ↔ IT Converter")
    app.setApplicationVersion("1.0")
    app.setOrganizationName("TrackerTools")
    app.setWindowIcon(get_app_icon())
    
    window = MidiToItGui()
    window.show()
    
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
