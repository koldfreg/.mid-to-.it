"""XP-style PySide6 GUI for MIDI ↔ IT converter."""
from pathlib import Path
from typing import Optional
import sys

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QFileDialog, QProgressBar,
    QGroupBox, QCheckBox, QStatusBar, QMessageBox, QFrame, QLineEdit,
    QListWidget, QListWidgetItem, QMenuBar, QMenu, QSizePolicy,
    QDialog, QDialogButtonBox, QFormLayout, QSpinBox
)
from PySide6.QtCore import Qt, QThread, Signal, Slot, QTimer, QPropertyAnimation, QEasingCurve, QRect
from PySide6.QtGui import QFont, QIcon, QPixmap, QAction, QColor, QPalette

from .converter import MidiToItConverter, ItToMidiConverter, auto_output_path, get_downloads_folder
from .midi_parser import parse_midi


THEMES = {
    "Windows 95/98 Classic": {
        "background": "#008080",
        "window_bg": "#C0C0C0",
        "text": "#000000",
        "button_bg": "#C0C0C0",
        "button_text": "#000000",
        "input_bg": "#FFFFFF",
        "border": "#808080",
        "title_bg": "#000080",
        "title_text": "#FFFFFF",
        "accent": "#000080",
        "font": "MS Sans Serif",
        "font_size": 11,
    },
    "Frutiger Aero": {
        "background": "#E0F7FA",
        "window_bg": "#F0F8FF",
        "text": "#1A237E",
        "button_bg": "#4DD0E1",
        "button_text": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "border": "#80DEEA",
        "title_bg": "#00BCD4",
        "title_text": "#FFFFFF",
        "accent": "#00E5FF",
        "font": "Segoe UI",
        "font_size": 10,
    },
    "Cyber-Y2K (Matrix)": {
        "background": "#000000",
        "window_bg": "#0D0D0D",
        "text": "#00FF00",
        "button_bg": "#001100",
        "button_text": "#00FF00",
        "input_bg": "#0A0A0A",
        "border": "#00FF00",
        "title_bg": "#000000",
        "title_text": "#00FF00",
        "accent": "#00FF41",
        "font": "Courier New",
        "font_size": 11,
    },
    "Vaporwave & Future Funk": {
        "background": "#FF71CE",
        "window_bg": "#FFFB96",
        "text": "#01CDFE",
        "button_bg": "#05FFA1",
        "button_text": "#FFFB96",
        "input_bg": "#FFFFFF",
        "border": "#B967FF",
        "title_bg": "#FF71CE",
        "title_text": "#FFFFFF",
        "accent": "#B967FF",
        "font": "Comic Sans MS",
        "font_size": 10,
    },
    "Retro Anime / City Pop": {
        "background": "#FFB6C1",
        "window_bg": "#FFF0F5",
        "text": "#4B0082",
        "button_bg": "#FF69B4",
        "button_text": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "border": "#FF1493",
        "title_bg": "#FF69B4",
        "title_text": "#FFFFFF",
        "accent": "#FF1493",
        "font": "Trebuchet MS",
        "font_size": 10,
    },
    "Neumorphism / Liquid Metal": {
        "background": "#E0E5EC",
        "window_bg": "#E0E5EC",
        "text": "#4A4A4A",
        "button_bg": "#E0E5EC",
        "button_text": "#4A4A4A",
        "input_bg": "#E0E5EC",
        "border": "#E0E5EC",
        "title_bg": "#C0C5CE",
        "title_text": "#2D3436",
        "accent": "#6C5CE7",
        "font": "Segoe UI",
        "font_size": 10,
    },
    "Glitch Art & VHS": {
        "background": "#1A1A1A",
        "window_bg": "#2D2D2D",
        "text": "#FF0055",
        "button_bg": "#330011",
        "button_text": "#FF0055",
        "input_bg": "#1A1A1A",
        "border": "#FF0055",
        "title_bg": "#000000",
        "title_text": "#00FFAA",
        "accent": "#FFFF00",
        "font": "VT323",
        "font_size": 12,
    },
    "Windows XP Nostalgia": {
        "background": "#5A9E5A",
        "window_bg": "#ECE9D8",
        "text": "#000000",
        "button_bg": "#ECE9D8",
        "button_text": "#000000",
        "input_bg": "#FFFFFF",
        "border": "#7F9DB9",
        "title_bg": "#0054E3",
        "title_text": "#FFFFFF",
        "accent": "#0054E3",
        "font": "Tahoma",
        "font_size": 11,
    },
    "Early Web / GeoCities": {
        "background": "#000080",
        "window_bg": "#FFFF00",
        "text": "#FF0000",
        "button_bg": "#FF00FF",
        "button_text": "#FFFFFF",
        "input_bg": "#FFFFFF",
        "border": "#00FF00",
        "title_bg": "#FF0000",
        "title_text": "#FFFF00",
        "accent": "#00FF00",
        "font": "Comic Sans MS",
        "font_size": 11,
    },
    "Hardware Transparent": {
        "background": "#B3E5FC",
        "window_bg": "rgba(224, 247, 250, 180)",
        "text": "#37474F",
        "button_bg": "rgba(255, 255, 255, 100)",
        "button_text": "#37474F",
        "input_bg": "rgba(255, 255, 255, 200)",
        "border": "rgba(77, 208, 225, 150)",
        "title_bg": "rgba(0, 188, 212, 150)",
        "title_text": "#FFFFFF",
        "accent": "#00BCD4",
        "font": "Segoe UI",
        "font_size": 10,
    },
}

DEFAULT_THEME = "Windows XP Nostalgia"


def get_asset_path(name: str) -> Path:
    """Return a bundled asset path in source and frozen builds."""
    bundle_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return bundle_dir / name


def get_app_icon() -> QIcon:
    """Load the bundled application icon in source and frozen builds."""
    icon_path = get_asset_path("MID2IT_logo.png")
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
        self.setMinimumSize(720, 780)
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowCloseButtonHint)
        self.setAcceptDrops(True)
        
        # Apply default theme
        self._current_theme = DEFAULT_THEME
        self._apply_theme(DEFAULT_THEME)
        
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
        self.input_label.setMinimumWidth(300)
        self.input_label.setMinimumHeight(24)
        self.input_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.input_label.setWordWrap(True)
        self.browse_input_btn = QPushButton("Browse...")
        self.browse_input_btn.clicked.connect(self._browse_input)
        self.preview_btn = QPushButton("Preview")
        self.preview_btn.clicked.connect(self._preview_input)
        self.preview_btn.setEnabled(False)
        input_layout.addWidget(self.input_label, 1)
        input_layout.addWidget(self.browse_input_btn)
        input_layout.addWidget(self.preview_btn)
        file_layout.addLayout(input_layout)
        
        # Output info (auto-generated)
        output_layout = QHBoxLayout()
        output_field_label = QLabel("Output")
        output_field_label.setObjectName("fieldLabel")
        output_layout.addWidget(output_field_label)
        self.output_label = QLabel("Will be saved to Downloads folder")
        self.output_label.setObjectName("outputValue")
        self.output_label.setWordWrap(True)
        self.output_label.setMinimumHeight(20)
        output_layout.addWidget(self.output_label, 1)
        file_layout.addLayout(output_layout)

        # Custom output filename
        custom_output_layout = QHBoxLayout()
        custom_output_label = QLabel("Filename")
        custom_output_label.setObjectName("fieldLabel")
        custom_output_layout.addWidget(custom_output_label)
        self.custom_output_edit = QLineEdit()
        self.custom_output_edit.setPlaceholderText("Leave empty for auto-generated name")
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
        song_name_layout.addWidget(self.song_name_edit, 1)
        options_layout.addLayout(song_name_layout)

        options_group.setLayout(options_layout)
        layout.addWidget(options_group)
        
        # Convert buttons
        self.convert_btn = QPushButton("Convert")
        self.convert_btn.setObjectName("convertButton")
        self.convert_btn.setFixedHeight(35)
        self.convert_btn.setFont(QFont("Tahoma", 10, QFont.Weight.Bold))
        self.convert_btn.clicked.connect(self._on_convert)
        layout.addWidget(self.convert_btn)
        
        self.convert_multiple_btn = QPushButton("Convert Multiple Files...")
        self.convert_multiple_btn.setFixedHeight(30)
        self.convert_multiple_btn.clicked.connect(self._on_convert_multiple)
        layout.addWidget(self.convert_multiple_btn)
        
        layout.addStretch(1)
        
        # Progress bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")
        
        # Initialize converters
        self._converter = MidiToItConverter()
        self._it_converter = ItToMidiConverter()
        
        # Batch conversion state
        self._batch_files = []
        self._batch_index = 0
        self._batch_mode = False
        
        # Animation state
        self._animating = False
        self._anim_frame = 0
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(50)
        self._anim_timer.timeout.connect(self._animation_tick)
        self._title_timer = QTimer(self)
        self._title_timer.setInterval(200)
        self._title_timer.timeout.connect(self._title_animation_tick)
        self._original_window_title = self.windowTitle()
        self._title_emoji_index = 0
        self._title_emojis = ["🎵", "🎶", "🎧", "🎤", "🎸", "🥁", "🎹", "🎼", "💿", "📻"]
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("animatedProgress")
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Create menu bar
        self._create_menu_bar()
        
        # Update output label initially
        self._on_direction_changed()
    
    def _create_menu_bar(self):
        """Create the menu bar with Help and Settings menus."""
        menubar = self.menuBar()
        
        settings_menu = menubar.addMenu("Settings")
        theme_action = QAction("Themes...", self)
        theme_action.triggered.connect(self._show_theme_dialog)
        settings_menu.addAction(theme_action)
        
        help_menu = menubar.addMenu("Help")
        
        about_action = QAction("About", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
        
        help_action = QAction("Documentation", self)
        help_action.triggered.connect(self._show_help)
        help_menu.addAction(help_action)
    
    def _animation_tick(self):
        """Animation frame tick during conversion."""
        if not self._animating:
            return
        
        self._anim_frame += 1
        
        # Pulse the active button only
        hue = (self._anim_frame * 8) % 360
        color = QColor.fromHsv(hue, 200, 180)
        target_btn = self.convert_multiple_btn if self._batch_mode else self.convert_btn
        target_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {color.name()};
                color: #FFFFFF;
                border: 1px solid #0C356B;
                font-weight: bold;
            }}
        """)
    
    def _title_animation_tick(self):
        """Animate window title with music emojis during conversion."""
        if not self._animating:
            return
        
        emoji = self._title_emojis[self._title_emoji_index % len(self._title_emojis)]
        self._title_emoji_index += 1
        self.setWindowTitle(f"{emoji} {self._original_window_title} {emoji}")
    
    def _start_animations(self):
        """Start conversion animations."""
        self._animating = True
        self._anim_frame = 0
        self._title_emoji_index = 0
        self._anim_timer.start()
        self._title_timer.start()
    
    def _stop_animations(self):
        """Stop conversion animations."""
        self._animating = False
        self._anim_timer.stop()
        self._title_timer.stop()
        self.setWindowTitle(self._original_window_title)
        
        # Reset only the active button
        target_btn = self.convert_multiple_btn if self._batch_mode else self.convert_btn
        if target_btn == self.convert_btn:
            target_btn.setStyleSheet("""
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
            """)
        else:
            target_btn.setStyleSheet("""
                QPushButton {
                    background-color: #F6F5F0;
                    color: #000000;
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
                    color: #000000;
                }
            """)
    
    def _show_about(self):
        """Show about dialog."""
        QMessageBox.about(self, "About MIDI ↔ IT Converter",
            "MIDI ↔ IT Converter v1.0\n\n"
            "A tool to convert MIDI files to Impulse Tracker (.IT) modules "
            "and back, preserving musical content through SoundFont extraction.\n\n"
            "GitHub: https://github.com/koldfreg/.mid-to-.it"
        )
    
    def _show_help(self):
        """Show help documentation."""
        help_text = """
        <h2>MIDI ↔ IT Converter Help</h2>
        
        <h3>Basic Usage</h3>
        <ol>
        <li>Select conversion direction (MIDI → IT or IT → MIDI)</li>
        <li>Browse for an input file or drag & drop it onto the window</li>
        <li>Optionally set a custom filename and song name</li>
        <li>Click Convert</li>
        </ol>
        
        <h3>Batch Conversion</h3>
        <p>Click "Convert Multiple Files..." to select multiple files at once (use CTRL+click to select several files). The converter will process them all with the same settings.</p>
        
        <h3>Tips</h3>
        <ul>
        <li>Output files are saved to your Downloads folder by default</li>
        <li>Use custom filenames to avoid overwriting existing files</li>
        <li>SchismTracker and MilkyTracker are recommended for playing .IT files</li>
        <li>If MilkyTracker won't open a file, try renaming it to remove special characters</li>
        </ul>
        
        <h3>Troubleshooting</h3>
        <ul>
        <li><b>fluidsynth not found:</b> Install fluidsynth via your package manager</li>
        <li><b>Conversion fails:</b> Check write permissions to Downloads folder</li>
        <li><b>No sound in IT:</b> Ensure your tracker uses embedded samples</li>
        <li><b>Wrong BPM:</b> The converter preserves the original MIDI tempo</li>
        </ul>
        """
        
        msg = QMessageBox(self)
        msg.setWindowTitle("Help")
        msg.setText(help_text)
        msg.exec()
    
    def _show_theme_dialog(self):
        """Show theme selection dialog."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Themes")
        layout = QFormLayout(dialog)
        
        theme_combo = QComboBox()
        theme_combo.addItems(THEMES.keys())
        current_theme = getattr(self, '_current_theme', DEFAULT_THEME)
        theme_combo.setCurrentText(current_theme)
        layout.addRow("Theme:", theme_combo)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            selected_theme = theme_combo.currentText()
            self._current_theme = selected_theme
            self._apply_theme(selected_theme)
            self.status_bar.showMessage(f"Theme changed to: {selected_theme}")
    
    def _show_settings_dialog(self):
        """Show settings dialog."""
        dialog = QDialog(self)
        dialog.setWindowTitle("Settings")
        layout = QFormLayout(dialog)
        
        # Theme selection
        theme_combo = QComboBox()
        theme_combo.addItems(THEMES.keys())
        current_theme = getattr(self, '_current_theme', DEFAULT_THEME)
        theme_combo.setCurrentText(current_theme)
        theme_combo.currentTextChanged.connect(lambda t: self._apply_theme(t))
        layout.addRow("Theme:", theme_combo)
        
        # Rows per pattern
        rows_spin = QSpinBox()
        rows_spin.setRange(32, 256)
        rows_spin.setSingleStep(32)
        rows_spin.setValue(getattr(self, '_rows_per_pattern', 64))
        layout.addRow("Rows per pattern:", rows_spin)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._current_theme = theme_combo.currentText()
            self._rows_per_pattern = rows_spin.value()
            self.status_bar.showMessage(f"Settings saved: {self._current_theme}")
    
    def _apply_theme(self, theme_name: str):
        """Apply the selected theme to the application."""
        if theme_name not in THEMES:
            theme_name = DEFAULT_THEME
        theme = THEMES[theme_name]
        
        qapp = QApplication.instance()
        qapp.setProperty("midi2it_theme", theme_name)
        
        # Update window palette
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, QColor(theme["window_bg"]))
        palette.setColor(QPalette.ColorRole.WindowText, QColor(theme["text"]))
        palette.setColor(QPalette.ColorRole.Base, QColor(theme["input_bg"]))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor(theme["background"]))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(theme["window_bg"]))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor(theme["text"]))
        palette.setColor(QPalette.ColorRole.Text, QColor(theme["text"]))
        palette.setColor(QPalette.ColorRole.Button, QColor(theme["button_bg"]))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor(theme["button_text"]))
        palette.setColor(QPalette.ColorRole.BrightText, QColor(theme["accent"]))
        palette.setColor(QPalette.ColorRole.Link, QColor(theme["accent"]))
        palette.setColor(QPalette.ColorRole.Highlight, QColor(theme["accent"]))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor(theme["window_bg"]))
        qapp.setPalette(palette)
        
        # Update application font
        font = QFont(theme["font"], theme["font_size"])
        qapp.setFont(font)
        
        # Update stylesheet for custom widgets
        self._update_stylesheet_for_theme(theme)
    
    def _update_stylesheet_for_theme(self, theme: dict):
        """Update the stylesheet based on the current theme."""
        bg = theme["background"]
        window_bg = theme["window_bg"]
        text = theme["text"]
        button_bg = theme["button_bg"]
        button_text = theme["button_text"]
        input_bg = theme["input_bg"]
        border = theme["border"]
        title_bg = theme["title_bg"]
        title_text = theme["title_text"]
        accent = theme["accent"]
        
        # Determine if we need light or dark text for buttons based on background
        def contrast_color(hex_color):
            c = QColor(hex_color)
            luminance = (0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()) / 255
            return "#FFFFFF" if luminance < 0.5 else "#000000"
        
        btn_text = contrast_color(button_bg)
        title_btn_text = contrast_color(title_bg)
        
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {bg};
            }}
            QWidget {{
                color: {text};
                font-family: "{theme['font']}";
                font-size: {theme['font_size']}px;
            }}
            QFrame#titlePanel {{
                background-color: {title_bg};
                border: 2px solid {border};
                border-bottom-color: {accent};
            }}
            QLabel#titleLabel {{
                color: {title_text};
                font-family: "{theme['font']}";
                font-size: 20px;
                font-weight: bold;
            }}
            QLabel#subtitleLabel {{
                color: {text};
                font-size: 11px;
            }}
            QLabel#fieldLabel {{
                color: {text};
                font-weight: bold;
            }}
            QGroupBox {{
                font-weight: bold;
                color: {text};
                background-color: {window_bg};
                border: 1px solid {border};
                border-radius: 3px;
                margin-top: 10px;
                padding: 12px 10px 10px 10px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                padding: 0 5px;
                left: 8px;
                background-color: {bg};
                color: {text};
            }}
            QPushButton {{
                background-color: {button_bg};
                color: {btn_text};
                border: 1px solid {border};
                border-top-color: {contrast_color(button_bg)};
                border-left-color: {contrast_color(button_bg)};
                border-radius: 2px;
                padding: 6px 14px;
                min-width: 92px;
            }}
            QPushButton:hover {{
                background-color: {accent};
                color: {contrast_color(accent)};
            }}
            QPushButton:pressed {{
                background-color: {theme['background']};
                color: {text};
            }}
            QPushButton:disabled {{
                background-color: {theme['background']};
                color: {border};
            }}
            QPushButton#convertButton {{
                background-color: {accent};
                color: {contrast_color(accent)};
                border-color: {border};
                font-weight: bold;
                font-size: 13px;
            }}
            QPushButton#convertButton:hover {{
                background-color: {text};
                color: {window_bg};
            }}
            QComboBox {{
                background-color: {input_bg};
                color: {text};
                border: 1px solid {border};
                border-radius: 2px;
                padding: 6px 28px 6px 8px;
                min-width: 150px;
            }}
            QComboBox:hover, QComboBox:focus {{
                border-color: {accent};
            }}
            QComboBox::drop-down {{
                width: 22px;
                border-left: 1px solid {border};
                background-color: {button_bg};
            }}
            QComboBox QAbstractItemView {{
                background-color: {input_bg};
                color: {text};
                border: 1px solid {border};
                selection-background-color: {accent};
                selection-color: {contrast_color(accent)};
            }}
            QLineEdit {{
                background-color: {input_bg};
                color: {text};
                border: 1px solid {border};
                border-radius: 2px;
                padding: 6px 8px;
                selection-background-color: {accent};
                selection-color: {contrast_color(accent)};
            }}
            QLineEdit:hover, QLineEdit:focus {{
                border-color: {accent};
            }}
            QCheckBox {{
                color: {text};
                spacing: 7px;
                padding: 2px 0;
            }}
            QCheckBox::indicator {{
                width: 14px;
                height: 14px;
            }}
            QCheckBox::indicator:unchecked {{
                border: 1px solid {border};
                background-color: {input_bg};
            }}
            QCheckBox::indicator:checked {{
                border: 1px solid {accent};
                background-color: {input_bg};
                image: url(__CHECKMARK__);
            }}
            QProgressBar {{
                border: 1px solid {border};
                border-radius: 2px;
                text-align: center;
                background-color: {input_bg};
                color: {text};
                min-height: 18px;
            }}
            QProgressBar::chunk {{
                background-color: {accent};
                width: 8px;
            }}
            QProgressBar#animatedProgress::chunk {{
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #FF0000, stop:0.2 #FF7F00, stop:0.4 #FFFF00,
                    stop:0.6 #00FF00, stop:0.8 #0000FF, stop:1 #8B00FF);
                width: 12px;
                margin: 1px;
            }}
            QLabel {{
                color: {text};
            }}
            QLabel#inputValue {{
                background-color: {input_bg};
                border: 1px solid {border};
                border-radius: 2px;
                padding: 7px 8px;
                color: {text};
                min-height: 20px;
            }}
            QLabel#outputValue {{
                background-color: {input_bg};
                color: {text};
                padding: 5px 2px;
                font-style: italic;
                min-height: 20px;
                border-radius: 2px;
            }}
            QListWidget {{
                background-color: {input_bg};
                color: {text};
                border: 1px solid {border};
                border-radius: 2px;
            }}
            QListWidget::item {{
                padding: 4px;
            }}
            QListWidget::item:selected {{
                background-color: {accent};
                color: {contrast_color(accent)};
            }}
            QMenuBar {{
                background-color: {window_bg};
                color: {text};
            }}
            QMenuBar::item:selected {{
                background-color: {accent};
                color: {contrast_color(accent)};
            }}
            QMenu {{
                background-color: {window_bg};
                color: {text};
                border: 1px solid {border};
            }}
            QMenu::item:selected {{
                background-color: {accent};
                color: {contrast_color(accent)};
            }}
            QStatusBar {{
                background-color: {window_bg};
                border-top: 1px solid {border};
                color: {text};
            }}
            QToolTip {{
                background-color: {window_bg};
                color: {text};
                border: 1px solid {border};
            }}
            QMessageBox, QDialog {{
                background-color: {window_bg};
                color: {text};
            }}
            QMessageBox QLabel, QMessageBox QLabel#qt_msgbox_label,
            QMessageBox QLabel#qt_msgboxex_icon_label {{
                background-color: transparent;
                color: {text};
                font-family: "{theme['font']}";
                font-size: {theme['font_size']}px;
            }}
            QMessageBox QPushButton {{
                background-color: {button_bg};
                color: {btn_text};
                border: 1px solid {border};
                border-top-color: {contrast_color(button_bg)};
                border-left-color: {contrast_color(button_bg)};
                min-width: 88px;
                padding: 6px 16px;
            }}
            QMessageBox QPushButton:hover {{
                background-color: {accent};
                color: {contrast_color(accent)};
            }}
            QFileDialog {{
                background-color: {window_bg};
                color: {text};
            }}
            QFileDialog QLabel, QFileDialog QCheckBox {{
                color: {text};
            }}
            QFileDialog QLineEdit, QFileDialog QComboBox {{
                background-color: {input_bg};
                color: {text};
                border: 1px solid {border};
                padding: 3px;
            }}
            QFileDialog QPushButton {{
                min-width: 75px;
                padding: 4px 10px;
                background-color: {button_bg};
                color: {btn_text};
                border: 1px solid {border};
                border-radius: 2px;
            }}
            QFileDialog QPushButton:hover {{
                background-color: {accent};
                color: {contrast_color(accent)};
            }}
            QFileDialog QListView, QFileDialog QTreeView {{
                background-color: {input_bg};
                color: {text};
                selection-background-color: {accent};
                selection-color: {contrast_color(accent)};
            }}
        """.replace("__CHECKMARK__", get_asset_path("checkmark.svg").as_posix()))
    
    def dragEnterEvent(self, event):
        """Handle drag enter events."""
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event):
        """Handle file drop events."""
        files = [u.toLocalFile() for u in event.mimeData().urls()]
        if not files:
            return
        
        file_path = files[0]
        direction = self.direction_combo.currentText()
        
        if direction == "MIDI → IT" and not file_path.lower().endswith(('.mid', '.midi')):
            QMessageBox.warning(self, "Wrong File Type", "Please drop a MIDI file (.mid/.midi).")
            return
        elif direction == "IT → MIDI" and not file_path.lower().endswith('.it'):
            QMessageBox.warning(self, "Wrong File Type", "Please drop an IT file (.it).")
            return
        
        self.input_label.setText(file_path)
        self.input_label.setToolTip(file_path)
        self._update_output_label()
        self.status_bar.showMessage(f"Dropped: {Path(file_path).name}")
    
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
    
    def _preview_input(self):
        """Preview the input file by rendering a short audio sample."""
        input_text = self.input_label.text()
        if input_text in ["No file selected", "No MIDI file selected", "No IT file selected"]:
            QMessageBox.warning(self, "No File Selected", "Please select an input file first.")
            return
        
        input_path = Path(input_text)
        if not input_path.exists():
            QMessageBox.critical(self, "File Not Found", f"Input file not found:\n{input_path}")
            return
        
        direction = self.direction_combo.currentText()
        
        if direction == "MIDI → IT":
            self._preview_midi(input_path)
        else:
            QMessageBox.information(self, "Preview",
                "IT → MIDI preview is not yet supported. Convert the file first.")
    
    def _preview_midi(self, midi_path: Path):
        """Render a short preview of a MIDI file using FluidSynth."""
        import tempfile
        import subprocess
        import os
        
        # Check if fluidsynth is available
        try:
            subprocess.run(['fluidsynth', '--version'], capture_output=True, check=True)
        except (subprocess.CalledProcessError, FileNotFoundError):
            QMessageBox.critical(self, "FluidSynth Not Found",
                "FluidSynth is required for audio preview. Please install it via your package manager.")
            return
        
        # Create temporary WAV file
        temp_dir = tempfile.gettempdir()
        preview_path = Path(temp_dir) / f"preview_{midi_path.stem}.wav"
        
        soundfont = self._converter.soundfont_path
        if not soundfont.exists():
            QMessageBox.information(self, "SoundFont Missing",
                "SoundFont not found. Please convert a file first to download it.")
            return
        
        self.status_bar.showMessage("Generating preview...")
        QApplication.processEvents()
        
        try:
            # Render first 30 seconds of MIDI to WAV
            cmd = [
                'fluidsynth', '-ni', str(soundfont),
                '-F', str(preview_path),
                '-r', '44100',
                '-g', '1.0',
                str(midi_path)
            ]
            
            # Use a timeout to prevent hanging on long files
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode != 0:
                error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                QMessageBox.critical(self, "Preview Failed",
                    f"Failed to generate preview:\n{error_msg}")
                self.status_bar.showMessage("Preview failed")
                return
            
            if not preview_path.exists() or preview_path.stat().st_size < 1000:
                QMessageBox.warning(self, "Preview Failed",
                    "Generated preview file is too small or empty.")
                self.status_bar.showMessage("Preview failed")
                return
            
            # Play the preview using system default
            self._play_audio(preview_path)
            self.status_bar.showMessage("Playing preview...")
            
        except subprocess.TimeoutExpired:
            QMessageBox.warning(self, "Preview Timeout",
                "Preview generation timed out. The MIDI file may be too long.")
            self.status_bar.showMessage("Preview timed out")
        except Exception as e:
            QMessageBox.critical(self, "Preview Error",
                f"Failed to generate preview:\n{str(e)}")
            self.status_bar.showMessage("Preview error")
    
    def _play_audio(self, wav_path: Path):
        """Play an audio file using the system's default player."""
        import subprocess
        import os
        
        try:
            if os.name == 'nt':  # Windows
                os.startfile(str(wav_path))
            elif os.name == 'posix':  # Linux/macOS
                if sys.platform == 'darwin':  # macOS
                    subprocess.Popen(['open', str(wav_path)])
                else:  # Linux
                    subprocess.Popen(['xdg-open', str(wav_path)])
        except Exception as e:
            QMessageBox.information(self, "Preview Generated",
                f"Preview saved to:\n{wav_path}\n\nCould not auto-play. Please open manually.")
    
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
    
    def _on_convert_multiple(self):
        """Convert multiple files using multi-file selection dialog (CTRL+click supported)."""
        direction = self.direction_combo.currentText()
        if direction == "MIDI → IT":
            file_filter = "MIDI Files (*.mid *.midi);;All Files (*)"
        else:
            file_filter = "IT Files (*.it);;All Files (*)"
        
        dialog = QFileDialog(
            self,
            "Select Files to Convert",
            str(Path.home()),
            file_filter,
        )
        dialog.setOption(QFileDialog.Option.DontUseNativeDialog, True)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)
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

        selected_files = []
        if dialog.exec() == QFileDialog.DialogCode.Accepted:
            selected_files = dialog.selectedFiles()
        
        if not selected_files:
            return
        
        # Get common settings
        custom_name = self.custom_output_edit.text().strip()
        song_name = self.song_name_edit.text().strip() or "Converted MIDI"
        
        if direction == "MIDI → IT":
            converter = self._converter
        else:
            converter = self._it_converter
        
        # Start batch conversion
        self._batch_files = [
            {
                'input': Path(f),
                'custom_name': custom_name,
                'song_name': song_name,
                'converter': converter,
                'direction': direction
            }
            for f in selected_files
        ]
        self._batch_index = 0
        self._batch_mode = True
        self._process_next_batch_file()
    
    def _process_next_batch_file(self):
        """Process the next file in the batch."""
        if self._batch_index >= len(self._batch_files):
            self._stop_animations()
            self._batch_files.clear()
            self._batch_mode = False
            self.setEnabled(True)
            self.convert_btn.setText("Convert")
            self.progress_bar.setVisible(False)
            QMessageBox.information(self, "Batch Complete", 
                "All files have been processed!")
            return
        
        item = self._batch_files[self._batch_index]
        self._batch_index += 1
        
        input_path = item['input']
        direction = item['direction']
        custom_name = item['custom_name']
        song_name = item['song_name']
        converter = item['converter']
        
        if custom_name:
            if direction == "MIDI → IT":
                output_path = get_downloads_folder() / f"{custom_name}_{self._batch_index}.it"
            else:
                output_path = get_downloads_folder() / f"{custom_name}_{self._batch_index}.mid"
        else:
            if direction == "MIDI → IT":
                output_path = auto_output_path(input_path, "midi_to_it")
            else:
                output_path = auto_output_path(input_path, "it_to_midi")
        
        self.setEnabled(False)
        self.convert_btn.setText(f"Converting ({self._batch_index}/{len(self._batch_files)})...")
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.status_bar.showMessage(f"Processing: {input_path.name}")
        
        self._start_animations()
        
        self._worker = ConversionWorker(converter, input_path, output_path, song_name)
        self._worker.progress_updated.connect(self._on_progress_updated)
        self._worker.conversion_finished.connect(self._on_batch_file_finished)
        self._worker.start()
    
    @Slot(object)
    def _on_batch_file_finished(self, result):
        """Handle completion of a batch file."""
        if result.success:
            self.status_bar.showMessage(f"Done: {result.output_path.name}")
        else:
            self.status_bar.showMessage(f"Failed: {result.error_message}")
            QMessageBox.warning(self, "Batch Item Failed",
                f"Failed to convert:\n{result.error_message}")
        
        # Process next file
        self._process_next_batch_file()
    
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
        self._batch_mode = False
        
        # Start animations
        self._start_animations()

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
        was_batch = bool(self._batch_files)
        if was_batch:
            self._on_batch_file_finished(result)
            return
        
        # Stop animations
        self._stop_animations()
        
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
