import json, os, shutil, subprocess, sys
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTextEdit, QFileDialog,
    QProgressBar, QGroupBox, QMessageBox, QGraphicsOpacityEffect, QSizePolicy
)
from PyQt6.QtGui import QPixmap, QIcon, QFont, QDesktopServices, QAction, QTransform, QColor, QPalette, QPainter, QFontMetrics, QTextCursor
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, QUrl, QPropertyAnimation, QEasingCurve, QSettings
from PyQt6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply
from urllib.parse import urlparse
from subprocess import CREATE_NO_WINDOW


def resource_path(relative_path):
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

os.chdir(os.path.dirname(os.path.abspath(__file__)))


class Worker(QThread):
    output = pyqtSignal(str)
    error = pyqtSignal(str)
    def __init__(self, cmd):
        super().__init__()
        self.cmd = cmd
    def run(self):
        creation_flags = CREATE_NO_WINDOW if sys.platform == "win32" else 0
        try:
            out = subprocess.check_output(self.cmd, stderr=subprocess.STDOUT,
                                          creationflags=creation_flags).decode().strip()
            self.output.emit(out)
        except subprocess.CalledProcessError as e:
            self.error.emit(f"Error (code {e.returncode}): {e.output.decode()}")
        except Exception as e:
            self.error.emit(str(e))


class VideoDownloadWorker(QThread):
    progress = pyqtSignal(str)
    finished = pyqtSignal()
    error = pyqtSignal(str)
    def __init__(self, cmd, output_dir):
        super().__init__()
        self.cmd = cmd
        self.output_dir = output_dir
    def run(self):
        creation_flags = CREATE_NO_WINDOW if sys.platform == "win32" else 0
        env = os.environ.copy()
        env['PYTHONUNBUFFERED'] = '1'
        os.chdir(self.output_dir)
        try:
            process = subprocess.Popen(self.cmd, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, creationflags=creation_flags, env=env, bufsize=0)
            buffer = ''
            while process.poll() is None:
                chunk = process.stdout.read(1024)
                if not chunk:
                    continue
                buffer += chunk.decode(errors="ignore")
                lines = buffer.splitlines(True)
                for line in lines[:-1]:
                    msg = line.strip()
                    if msg:
                        self.progress.emit(msg)
                buffer = lines[-1]
            if buffer:
                msg = buffer.strip()
                if msg:
                    self.progress.emit(msg)
            # borrar subtítulos residuales
            for f in os.listdir('.'):
                if f.lower().endswith(('.vtt', '.srt')):
                    try:
                        os.remove(f)
                        self.progress.emit(f"Removed temporary subtitle file: {f}")
                    except Exception:
                        pass
            if process.returncode == 0:
                self.progress.emit("✅ Video downloaded successfully.")
            else:
                self.error.emit(f"yt-dlp exited with code {process.returncode}.")
        except Exception as e:
            self.error.emit(str(e))
        self.finished.emit()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("neura", "VidlyVideoDownloader")
        self.output_dir = self.settings.value("output_dir", os.getcwd())
        self.cookies_file = self.settings.value("cookies_file", None)
        self.bilibili_cookies_file = self.settings.value("bilibili_cookies_file", None)
        self.show_advanced = self.settings.value("show_advanced", True, bool)
        self.show_console = self.settings.value("show_console", True, bool)

        self.setWindowTitle("Vidly - Video Downloader")
        self.is_dark = QApplication.palette().color(QPalette.ColorRole.Window).lightness() < 128
        self.apply_modern_style()

        self.central = QWidget()
        self.setCentralWidget(self.central)
        self.main_layout = QVBoxLayout(self.central)
        self.main_layout.setContentsMargins(16, 16, 16, 16)
        self.main_layout.setSpacing(12)

        # ícono rotatorio
        self.original_icon = QIcon.fromTheme("view-refresh")
        self.rotation_angle = 0
        self.rotation_timer = QTimer(self)
        self.rotation_timer.timeout.connect(self.rotate_icon)

        self.setup_header()

        # --- video info group ---
        self.video_info_group = QGroupBox("Video Information")
        self.video_info_group.setFlat(True)
        self.video_info_group.setFixedHeight(260)
        self.video_info_layout = QVBoxLayout(self.video_info_group)
        self.video_info_layout.setContentsMargins(8, 8, 8, 8)
        self.video_info_layout.setSpacing(6)
        self.setup_video_info()
        self.main_layout.addWidget(self.video_info_group)

        # --- advanced options ---
        self.advanced_group = QGroupBox("Advanced Options")
        self.advanced_group.setFlat(True)
        self.advanced_group.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.advanced_layout = QVBoxLayout(self.advanced_group)
        self.advanced_layout.setContentsMargins(8, 8, 8, 8)
        self.advanced_layout.setSpacing(6)
        self.setup_advanced_options()
        self.main_layout.addWidget(self.advanced_group)

        self.setup_download_button()

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setTextVisible(True)
        self.main_layout.addWidget(self.progress_bar)

        self.logs = QTextEdit()
        self.logs.setReadOnly(True)
        self.logs.setFixedHeight(120)
        self.logs.setVisible(self.show_console)
        self.main_layout.addWidget(self.logs)

        self.open_dir_btn = QPushButton("Open Output Directory")
        self.open_dir_btn.setVisible(False)
        self.open_dir_btn.clicked.connect(self.open_output_dir)
        self.main_layout.addWidget(self.open_dir_btn)

        self.data = None
        self.platform = None
        self.network_manager = QNetworkAccessManager(self)
        self.out_dir_input.setText(self.output_dir)
        if self.cookies_file:
            self.cookies_input.setText(os.path.basename(self.cookies_file))
        if self.bilibili_cookies_file:
            self.bilibili_cookies_input.setText(os.path.basename(self.bilibili_cookies_file))
        self.setup_settings_menu()
        self.apply_theme_styles()

        # Set minimum width based on advanced options shown
        original_visible = self.advanced_group.isVisible()
        self.advanced_group.setVisible(True)
        self.adjustSize()
        min_width = self.width()
        self.advanced_group.setVisible(original_visible)
        self.adjustSize()
        self.setMinimumWidth(min_width)

        QTimer.singleShot(0, self.adjust_and_fix_size)
        self.toggle_show_advanced(self.show_advanced)
        self.toggle_show_console(self.show_console)

    # ----- menu -----
    def setup_settings_menu(self):
        menu_bar = self.menuBar()
        settings_menu = menu_bar.addMenu("Settings")
        self.action_show_advanced = QAction("Show advanced options", self)
        self.action_show_advanced.setCheckable(True)
        self.action_show_advanced.setChecked(self.show_advanced)
        self.action_show_advanced.toggled.connect(self.toggle_show_advanced)
        settings_menu.addAction(self.action_show_advanced)
        self.action_show_console = QAction("Show console", self)
        self.action_show_console.setCheckable(True)
        self.action_show_console.setChecked(self.show_console)
        self.action_show_console.toggled.connect(self.toggle_show_console)
        settings_menu.addAction(self.action_show_console)
    def toggle_show_advanced(self, c): 
        self.show_advanced = c
        self.action_show_advanced.setChecked(c)
        self.advanced_group.setVisible(c)
        self.main_layout.invalidate()
        QTimer.singleShot(0, self.adjust_and_fix_size)
    def toggle_show_console(self, c): 
        self.show_console = c
        self.action_show_console.setChecked(c)
        self.logs.setVisible(c)
        self.main_layout.invalidate()
        QTimer.singleShot(0, self.adjust_and_fix_size)
    def adjust_and_fix_size(self):
        self.adjustSize()
        self.setFixedSize(self.size())

    def apply_modern_style(self):
        # Inspired by Material Design: Adaptive to light/dark system theme
        palette = QPalette()
        if self.is_dark:
            palette.setColor(QPalette.ColorRole.Window, QColor(30, 30, 30))
            palette.setColor(QPalette.ColorRole.WindowText, QColor(221, 221, 221))
            palette.setColor(QPalette.ColorRole.Base, QColor(62, 62, 62))
            palette.setColor(QPalette.ColorRole.AlternateBase, QColor(46, 46, 46))
            palette.setColor(QPalette.ColorRole.Text, QColor(221, 221, 221))
            palette.setColor(QPalette.ColorRole.Button, QColor(0, 123, 255))
            palette.setColor(QPalette.ColorRole.ButtonText, QColor(255, 255, 255))
            palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 86, 179))
            palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
            self.setPalette(palette)

            self.setStyleSheet("""
                QMainWindow { background-color: #1e1e1e; }
                QGroupBox { border: none; background: #2e2e2e; border-radius: 8px; padding-top: 8px; }
                QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; color: #bbb; }
                QLabel { font-family: 'Segoe UI', Arial; color: #ddd; font-size: 14px; }
                QCheckBox { color: #ddd; spacing: 8px; }
                QTextEdit { background: #3e3e3e; border: 1px solid #555; color: #ddd; border-radius: 4px; }
                QListWidget, QTreeWidget { background: #3e3e3e; border: 1px solid #555; color: #ddd; border-radius: 4px; outline: none; }
                QToolButton { background: transparent; border: none; color: #ddd; font-size: 18px; }
                QToolButton:hover { color: #fff; }
            """)
        else:
            palette.setColor(QPalette.ColorRole.Window, QColor(240, 240, 240))
            palette.setColor(QPalette.ColorRole.WindowText, QColor(33, 33, 33))
            palette.setColor(QPalette.ColorRole.Base, QColor(255, 255, 255))
            palette.setColor(QPalette.ColorRole.AlternateBase, QColor(245, 245, 245))
            palette.setColor(QPalette.ColorRole.Text, QColor(33, 33, 33))
            palette.setColor(QPalette.ColorRole.Button, QColor(0, 123, 255))
            palette.setColor(QPalette.ColorRole.ButtonText, QColor(255, 255, 255))
            palette.setColor(QPalette.ColorRole.Highlight, QColor(0, 105, 217))
            palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
            self.setPalette(palette)

            self.setStyleSheet("""
                QMainWindow { background-color: #f0f0f0; }
                QGroupBox { border: none; background: #ffffff; border-radius: 8px; padding-top: 8px; }
                QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; color: #666; }
                QLabel { font-family: 'Segoe UI', Arial; color: #333; font-size: 14px; }
                QCheckBox { color: #333; spacing: 8px; }
                QTextEdit { background: #ffffff; border: 1px solid #ccc; color: #333; border-radius: 4px; }
                QListWidget, QTreeWidget { background: #ffffff; border: 1px solid #ccc; color: #333; border-radius: 4px; outline: none; }
                QToolButton { background: transparent; border: none; color: #333; font-size: 18px; }
                QToolButton:hover { color: #000; }
            """)
        # Add subtle shadow effects for elevation
        self.setGraphicsEffect(None)  # Placeholder for actual shadow if needed

    def apply_theme_styles(self):
        if self.is_dark:
            self.progress_bar.setStyleSheet("QProgressBar { background-color: #3e3e3e; color: #ddd; border: 1px solid #555; border-radius: 4px; text-align: center; } QProgressBar::chunk { background-color: #007bff; }")
            self.logs.setStyleSheet("QTextEdit { background: #2e2e2e; border: none; color: #ddd; }")
            self.thumb_label.setStyleSheet("border: 1px solid #555; border-radius: 4px; background: transparent;")
            self.text_color = "#ddd"
        else:
            self.progress_bar.setStyleSheet("QProgressBar { background-color: #e0e0e0; color: #333; border: 1px solid #ccc; border-radius: 4px; text-align: center; } QProgressBar::chunk { background-color: #007bff; }")
            self.logs.setStyleSheet("QTextEdit { background: #f0f0f0; border: none; color: #333; }")
            self.thumb_label.setStyleSheet("border: 1px solid #ccc; border-radius: 4px; background: transparent;")
            self.text_color = "#333"

    # ----- header -----
    def setup_header(self):
        header_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("Enter YouTube or Bilibili video URL")
        self.url_input.setClearButtonEnabled(True)
        self.url_input.returnPressed.connect(self.fetch_metadata)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.fetch_metadata)
        self.url_input.textChanged.connect(self.debounce_fetch)
        header_layout.addWidget(self.url_input)
        self.fetch_btn = QPushButton("Fetch")
        self.fetch_btn.clicked.connect(self.fetch_metadata)
        self.fetch_btn.setIcon(self.original_icon)
        header_layout.addWidget(self.fetch_btn)
        self.main_layout.addLayout(header_layout)

    # ----- video info -----
    def setup_video_info(self):
        # miniatura con fade-in
        self.thumb_label = QLabel()
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb_label.setFixedSize(320, 180)
        self.thumb_label.setMinimumSize(320, 180)
        self.thumb_label.setMaximumSize(320, 180)
        self.thumb_label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        # Dummy pixmap to reserve space
        dummy_pix = QPixmap(320, 180)
        dummy_pix.fill(Qt.GlobalColor.transparent)
        self.thumb_label.setPixmap(dummy_pix)
        self.video_info_layout.addWidget(self.thumb_label)

        # título
        self.title_label = QLabel("Title: N/A")
        self.title_label.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        self.title_label.setWordWrap(False)
        self.video_info_layout.addWidget(self.title_label)

        info_layout = QHBoxLayout()
        self.channel_label = QLabel("Channel: N/A")
        self.channel_label.setWordWrap(True)
        info_layout.addWidget(self.channel_label)
        self.duration_label = QLabel("Duration: N/A")
        info_layout.addWidget(self.duration_label, alignment=Qt.AlignmentFlag.AlignRight)
        self.video_info_layout.addLayout(info_layout)

    # ----- advanced options -----
    def setup_advanced_options(self):
        out_layout = QHBoxLayout()
        self.out_dir_input = QLineEdit(self.output_dir)
        out_layout.addWidget(QLabel("Output Directory:"))
        out_layout.addWidget(self.out_dir_input)
        browse_btn = QPushButton("Browse")
        browse_btn.clicked.connect(self.browse_output_dir)
        out_layout.addWidget(browse_btn)
        self.advanced_layout.addLayout(out_layout)
        youtube_cookies_layout = QHBoxLayout()
        self.cookies_input = QLineEdit()
        self.cookies_input.setPlaceholderText("No YouTube cookies file selected")
        youtube_cookies_layout.addWidget(QLabel("YouTube Cookies:"))
        youtube_cookies_layout.addWidget(self.cookies_input)
        youtube_cookies_btn = QPushButton("Load")
        youtube_cookies_btn.clicked.connect(self.load_youtube_cookies)
        youtube_cookies_layout.addWidget(youtube_cookies_btn)
        self.advanced_layout.addLayout(youtube_cookies_layout)
        bilibili_cookies_layout = QHBoxLayout()
        self.bilibili_cookies_input = QLineEdit()
        self.bilibili_cookies_input.setPlaceholderText("No Bilibili cookies file selected")
        bilibili_cookies_layout.addWidget(QLabel("Bilibili Cookies:"))
        bilibili_cookies_layout.addWidget(self.bilibili_cookies_input)
        bilibili_cookies_btn = QPushButton("Load")
        bilibili_cookies_btn.clicked.connect(self.load_bilibili_cookies)
        bilibili_cookies_layout.addWidget(bilibili_cookies_btn)
        self.advanced_layout.addLayout(bilibili_cookies_layout)
        update_btn = QPushButton("Update yt-dlp")
        update_btn.clicked.connect(self.update_ytdlp)
        self.advanced_layout.addWidget(update_btn)

    # ----- download -----
    def setup_download_button(self):
        action_layout = QHBoxLayout()
        self.download_btn = QPushButton("Download Video")
        self.download_btn.clicked.connect(self.download_video)
        self.download_btn.setEnabled(False)
        self.download_btn.setSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        action_layout.addStretch()
        action_layout.addWidget(self.download_btn)
        self.main_layout.addLayout(action_layout)

    # ----- lógica -----
    def debounce_fetch(self): self.timer.start(500)
    def fetch_metadata(self):
        url = self.url_input.text().strip().strip('"')
        if not url: return
        parsed = urlparse(url)
        self.platform = self.determine_platform(url)
        if self.platform is None:
            self.log("Invalid URL. Only YouTube and Bilibili supported.", True)
            return
        self.log("Fetching metadata...")
        self.fetch_btn.setEnabled(False)
        self.rotation_timer.start(50)
        cmd = ["yt-dlp", "--no-warnings", "--dump-json", url]
        if self.platform == 'youtube' and self.cookies_file:
            cmd += ["--cookies", self.cookies_file]
        elif self.platform == 'bilibili' and self.bilibili_cookies_file:
            cmd += ["--cookies", self.bilibili_cookies_file]
        self.worker = Worker(cmd)
        self.worker.output.connect(self.on_metadata_received)
        self.worker.error.connect(self.on_error)
        self.worker.start()
    def on_metadata_received(self, output):
        self.rotation_timer.stop()
        self.fetch_btn.setIcon(self.original_icon)
        self.fetch_btn.setEnabled(True)
        try:
            self.data = json.loads(output)
            self.update_video_info()
            self.download_btn.setEnabled(True)
            self.log("Metadata fetched successfully.")
        except json.JSONDecodeError:
            self.log("Failed to parse metadata.", True)
    def update_video_info(self):
        title = self.data.get('title', 'Unknown')
        metrics = QFontMetrics(self.title_label.font())
        elided_text = metrics.elidedText(title, Qt.TextElideMode.ElideRight, 320)
        self.title_label.setText(elided_text)
        self.channel_label.setText(f"Channel: {self.data.get('uploader', 'Unknown')}")
        duration = self.data.get('duration', 0)
        minutes = int(duration // 60)
        seconds = int(duration % 60)
        self.duration_label.setText(f"Duration: {minutes}:{seconds:02d}")
        thumbnails = self.data.get('thumbnails', [])
        thumb_url = ''
        for t in reversed(thumbnails):
            url = t.get('url', '')
            if url.endswith(('.jpg', '.jpeg', '.png')):
                thumb_url = url
                break
        if not thumb_url and thumbnails:
            thumb_url = thumbnails[-1].get('url', '')
        if thumb_url:
            self.log(f"Loading thumbnail: {thumb_url}")
            request = QNetworkRequest(QUrl(thumb_url))
            reply = self.network_manager.get(request)
            reply.finished.connect(lambda: self.on_thumb_received(reply))
    def on_thumb_received(self, reply):
        if reply.error() != QNetworkReply.NetworkError.NoError:
            self.log(f"Thumbnail load error: {reply.errorString()}", True); return
        data = reply.readAll()
        self.log(f"Thumbnail data size: {len(data)} bytes")
        pix = QPixmap()
        if not pix.loadFromData(data):
            self.log("Failed to load thumbnail image.", True); return
        # Scale keeping aspect ratio
        scaled = pix.scaled(320, 180, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        # Create letterboxed pixmap
        letterboxed = QPixmap(320, 180)
        letterboxed.fill(Qt.GlobalColor.transparent)
        painter = QPainter(letterboxed)
        x = (320 - scaled.width()) // 2
        y = (180 - scaled.height()) // 2
        painter.drawPixmap(x, y, scaled)
        painter.end()
        self.opacity_effect = QGraphicsOpacityEffect()
        self.opacity_effect.setOpacity(0.0)
        self.thumb_label.setGraphicsEffect(self.opacity_effect)
        self.thumb_label.setPixmap(letterboxed)
        self.thumb_label.update()
        self.animation = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.animation.setDuration(500)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.animation.start()
    def download_video(self):
        if not self.data: self.log("No video metadata loaded.", True); return
        url = self.data['webpage_url']
        if self.platform == 'youtube':
            cmd = ["yt-dlp",
                   "-f","bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]",
                   "--merge-output-format","mp4",
                   "--embed-subs","--sub-langs","en,es,zh-Hans",
                   "--write-sub","--write-auto-sub",
                   "-o","%(title)s [%(id)s].%(ext)s", url]
            if self.cookies_file: cmd += ["--cookies", self.cookies_file]
        elif self.platform == 'bilibili':
            cmd = ["yt-dlp",
                   "-f","bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best",
                   "--merge-output-format","mp4",
                   "-o","%(title)s [%(id)s].%(ext)s", url]
            if self.bilibili_cookies_file: cmd += ["--cookies", self.bilibili_cookies_file]
        self.open_dir_btn.setVisible(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.downloader = VideoDownloadWorker(cmd, self.output_dir)
        self.downloader.progress.connect(self.log)
        self.downloader.error.connect(lambda m: self.log(m, True))
        self.downloader.finished.connect(self.on_download_finished)
        self.downloader.start()
    def on_download_finished(self):
        self.progress_bar.setVisible(False)
        self.log("✅ Download complete.")
        self.open_dir_btn.setVisible(True)
    def log(self, msg, is_error=False):
        color = "red" if is_error else self.text_color
        self.logs.insertHtml(f"<span style='color:{color};'>{msg}</span><br>")
        self.logs.moveCursor(QTextCursor.MoveOperation.End)
        self.logs.ensureCursorVisible()
    def on_error(self, err):
        self.rotation_timer.stop()
        self.fetch_btn.setIcon(self.original_icon)
        self.fetch_btn.setEnabled(True)
        self.log(err, True)
    def browse_output_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Select Output Directory", self.output_dir)
        if d: self.out_dir_input.setText(d); self.output_dir = d
    def load_youtube_cookies(self):
        f = QFileDialog.getOpenFileName(self, "Select YouTube Cookies File", "", "Cookies Files (*.txt);;All Files (*)")[0]
        if f:
            self.cookies_input.setText(os.path.basename(f))
            self.cookies_file = f
            self.log(f"YouTube cookies file loaded: {os.path.basename(f)}")
    def load_bilibili_cookies(self):
        f = QFileDialog.getOpenFileName(self, "Select Bilibili Cookies File", "", "Cookies Files (*.txt);;All Files (*)")[0]
        if f:
            self.bilibili_cookies_input.setText(os.path.basename(f))
            self.bilibili_cookies_file = f
            self.log(f"Bilibili cookies file loaded: {os.path.basename(f)}")
    def update_ytdlp(self):
        self.log("Updating yt-dlp...")
        w = Worker(["yt-dlp", "-U"])
        w.output.connect(self.log); w.error.connect(lambda e: self.log(e, True)); w.start()
    def open_output_dir(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.output_dir))
    def rotate_icon(self):
        self.rotation_angle = (self.rotation_angle + 10) % 360
        pix = self.original_icon.pixmap(self.fetch_btn.iconSize())
        t = QTransform().rotate(self.rotation_angle)
        self.fetch_btn.setIcon(QIcon(pix.transformed(t, Qt.TransformationMode.SmoothTransformation)))
    def closeEvent(self, e):
        self.settings.setValue("output_dir", self.output_dir)
        self.settings.setValue("cookies_file", self.cookies_file)
        self.settings.setValue("bilibili_cookies_file", self.bilibili_cookies_file)
        self.settings.setValue("show_advanced", self.show_advanced)
        self.settings.setValue("show_console", self.show_console)
        super().closeEvent(e)
    def determine_platform(self, url):
        parsed = urlparse(url)
        if 'youtube' in parsed.netloc or 'youtu.be' in parsed.netloc:
            return 'youtube'
        elif 'bilibili.com' in parsed.netloc:
            return 'bilibili'
        else:
            return None

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(resource_path("assets/img/icon.ico")))
    app.setFont(QFont("Segoe UI", 10))
    if shutil.which("yt-dlp") is None:
        QMessageBox.critical(None,"Error","'yt-dlp' not found in PATH.")
        sys.exit(1)
    if shutil.which("ffmpeg") is None:
        QMessageBox.critical(None,"Error","'ffmpeg' not found in PATH.")
        sys.exit(1)
    w = MainWindow(); w.show(); sys.exit(app.exec())