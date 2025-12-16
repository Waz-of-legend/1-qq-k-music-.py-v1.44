import sys
import requests
import re
from bs4 import BeautifulSoup
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLabel, QListWidget, QListWidgetItem, QLineEdit, QPushButton,
                             QFrame, QAbstractItemView, QStackedWidget, QSizePolicy, QDialog, QMessageBox, QInputDialog, QSlider, QTableWidget, QTableWidgetItem, QHeaderView)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QTimer, QPoint, QPointF, QUrl, QEasingCurve, QVariantAnimation
from PyQt6.QtGui import QIcon, QPixmap, QColor, QFont, QFontDatabase, QPainter, QLinearGradient, QFontMetrics, QRadialGradient, QImage, QBrush
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEngineProfile, QWebEngineScript, QWebEngineSettings, QWebEnginePage, QWebEngineUrlRequestInterceptor, QWebEngineUrlRequestInfo
import os
import queue
import json
import shutil
import uuid
import time
from concurrent.futures import ThreadPoolExecutor
from PyQt6 import sip

class ResourceOptimizer(QWebEngineUrlRequestInterceptor):
    def interceptRequest(self, info):
        url = info.requestUrl().toString()
        
        # 1. 폰트 차단: 로딩 속도 향상 위함 (기본 폰트로 대체됨)
        try:
            # PyQt6 uses ResourceTypeFontResource
            if info.resourceType() == getattr(QWebEngineUrlRequestInfo.ResourceType, 'ResourceTypeFontResource', 5):
                info.block(True)
                return
        except:
            pass
            
        # 2. 광고 리소스 차단
        if "doubleclick.net" in url or "googleadservices.com" in url or "adservice.google.com" in url:
            info.block(True)
            return
            
        # 3. 불필요한 이미지 (선택적) - 플레이어 UI(버튼 등) 유지 위해 전체 차단은 안함

def load_custom_font():
    font_path = os.path.join(os.path.dirname(__file__), 'resources', 'fonts', 'Jua-Regular.ttf')
    if os.path.exists(font_path):
        font_id = QFontDatabase.addApplicationFont(font_path)
        if font_id != -1:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families: return families[0]
    return "Malgun Gothic"

class ElidedLabel(QLabel):
    def __init__(self, text="", parent=None, color="#ffffff"):
        super().__init__(parent)
        self.full_text = text
        self.color = color
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def setText(self, text):
        self.full_text = text
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        metrics = QFontMetrics(self.font())
        elided = metrics.elidedText(self.full_text, Qt.TextElideMode.ElideRight, self.width())
        painter.setPen(QColor(self.color))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, elided)

class MarqueeLabel(QWidget):
    def __init__(self, text="", parent=None, font_size=22, color="#ffffff"):
        super().__init__(parent)
        self._text = text
        self._color = QColor(color)
        self.offset = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.scroll)
        self.timer.start(30)
        
        f = self.font()
        f.setPixelSize(font_size)
        f.setBold(True)
        self.setFont(f)
        self.setFixedHeight(font_size + 20)
        
    def setText(self, text):
        self._text = text
        self.offset = 0
        self.update()
        
    def scroll(self):
        fm = QFontMetrics(self.font())
        text_width = fm.horizontalAdvance(self._text)
        if text_width > self.width():
            self.offset -= 1
            if self.offset < -(text_width + 50): # 텍스트가 완전히 지나가고 조금 뒤
                self.offset = 20 # 오른쪽에서 다시 등장
            self.update()
        else:
            if self.offset != 0:
                self.offset = 0
                self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # 1. 텍스트 그리기
        painter.setPen(self._color)
        fm = QFontMetrics(self.font())
        text_width = fm.horizontalAdvance(self._text)
        
        if text_width > self.width():
            # 스크롤 모드
            y = (self.height() + fm.ascent() - fm.descent()) // 2
            painter.drawText(self.offset, y, self._text)
        else:
            # 중앙 정렬
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._text)
            
        # 2. 좌우 블러 효과 (Gradient)
        if text_width > self.width():
            # Left Fade
            grad_l = QLinearGradient(0, 0, 30, 0)
            grad_l.setColorAt(0, QColor(26, 26, 26, 255)) # Background color match
            grad_l.setColorAt(1, QColor(26, 26, 26, 0))
            painter.fillRect(0, 0, 30, self.height(), grad_l)
            
            # Right Fade
            grad_r = QLinearGradient(self.width() - 30, 0, self.width(), 0)
            grad_r.setColorAt(0, QColor(26, 26, 26, 0))
            grad_r.setColorAt(1, QColor(26, 26, 26, 255))
            painter.fillRect(self.width() - 30, 0, 30, self.height(), grad_r)

class KebabMenuButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(30, 40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet("background: transparent;")
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.underMouse():
            painter.setBrush(QColor(255, 255, 255, 30))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(self.rect(), 5, 5)
        
        painter.setBrush(QColor("#eeeeee"))
        painter.setPen(Qt.PenStyle.NoPen)
        radius = 2.5
        gap = 7 
        cx = self.width() / 2
        cy = self.height() / 2 - 3
        painter.drawEllipse(QPointF(cx, cy), radius, radius)
        painter.drawEllipse(QPointF(cx, cy - gap), radius, radius)
        painter.drawEllipse(QPointF(cx, cy + gap), radius, radius)

class ImageLoader(QThread):
    image_loaded = pyqtSignal(object, bytes, str)

    def __init__(self):
        super().__init__()
        self.queue = queue.Queue()
        self.running = True
        self.executor = ThreadPoolExecutor(max_workers=16)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "Mozilla/5.0"})

    def add_task(self, index, url):
        self.queue.put((index, url))
            
    def clear_tasks(self):
        with self.queue.mutex:
            self.queue.queue.clear()

    def run(self):
        while self.running:
            try:
                index, url = self.queue.get(timeout=0.1)
                self.executor.submit(self._download, index, url)
            except queue.Empty:
                continue

    def _download(self, index, url):
        if not self.running: return
        try:
            response = self.session.get(url, timeout=5)
            if response.status_code == 200:
                self.image_loaded.emit(index, response.content, url)
        except:
            pass

    def stop(self):
        self.running = False
        self.executor.shutdown(wait=False)
        self.wait()

class AddToLibraryDialog(QDialog):
    def __init__(self, libraries, parent=None):
        super().__init__(parent)
        self.setWindowTitle("라이브러리 선택")
        self.setFixedSize(300, 400)
        self.libraries = libraries
        self.selected_index = -1
        self.setStyleSheet("""
            QDialog { background-color: #2a2a2a; color: white; border: 1px solid #333; border-radius: 12px; }
            QListWidget { background-color: transparent; border: none; outline: none; }
            QListWidget::item { 
                color: #cccccc; 
                padding: 12px 10px; 
                border-bottom: 1px solid #444; 
                font-size: 15px; 
                font-weight: bold; 
            }
            QListWidget::item:selected { 
                background-color: rgba(255, 255, 255, 0.1); 
                color: white; 
                border-bottom: 1px solid #444; 
                border-left: none;
            }
            QListWidget::item:hover { 
                background-color: rgba(255, 255, 255, 0.05); 
            }
            QPushButton { background-color: #444; color: white; border: none; border-radius: 6px; padding: 8px 16px; font-weight: bold; }
            QPushButton:hover { background-color: #555; }
            QPushButton#cancelBtn { background-color: #444; }
            QPushButton#cancelBtn:hover { background-color: #555; }
        """)
        
        layout = QVBoxLayout(self)
        
        if not libraries:
            layout.addWidget(QLabel("생성된 라이브러리가 없습니다.", alignment=Qt.AlignmentFlag.AlignCenter))
        else:
            self.list_widget = QListWidget()
            for lib in libraries:
                self.list_widget.addItem(lib['name'])
            self.list_widget.itemActivated.connect(self.on_add)
            layout.addWidget(self.list_widget)
            
        btn_layout = QHBoxLayout()
        self.add_btn = QPushButton("추가")
        self.add_btn.clicked.connect(self.on_add)
        self.cancel_btn = QPushButton("취소")
        self.cancel_btn.setObjectName("cancelBtn")
        self.cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addStretch(1)
        btn_layout.addWidget(self.cancel_btn)
        if libraries:
            btn_layout.addWidget(self.add_btn)
        layout.addLayout(btn_layout)
        
    def on_add(self):
        if hasattr(self, 'list_widget') and self.list_widget.currentRow() >= 0:
            self.selected_index = self.list_widget.currentRow()
            self.accept()
        elif hasattr(self, 'list_widget'):
            QMessageBox.warning(self, "경고", "라이브러리를 선택해주세요.")
        else:
            self.reject()

class MusicItemWidget(QWidget):
    request_add = pyqtSignal(dict)
    request_remove = pyqtSignal(dict)

    def __init__(self, rank, title, artist, img_url=None, is_library_mode=False, parent=None):
        super().__init__(parent)
        self.song_data = {"rank": rank, "title": title, "artist": artist, "img_url": img_url}
        self.is_library_mode = is_library_mode
        self.song_id = str(uuid.uuid4()) # 고유 ID
        self.is_playing = False
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 8, 5, 8)
        layout.setSpacing(15)
        
        self.rank_label = QLabel(str(rank))
        self.rank_label.setFixedWidth(40)
        self.rank_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        font_family = "Jua"
        if rank == 1:
            self.rank_label.setStyleSheet(f"color: #FFD700; font-size: 24px; font-family: '{font_family}';")
        elif rank == 2:
            self.rank_label.setStyleSheet(f"color: #C0C0C0; font-size: 22px; font-family: '{font_family}';")
        elif rank == 3:
            self.rank_label.setStyleSheet(f"color: #CD7F32; font-size: 22px; font-family: '{font_family}';")
        else:
            self.rank_label.setStyleSheet(f"color: #888888; font-size: 18px; font-family: '{font_family}';")
        
        layout.addWidget(self.rank_label)
        
        self.cover_label = QLabel()
        self.cover_label.setFixedSize(56, 56)
        self.cover_label.setStyleSheet("background-color: #2a2a2a; border-radius: 8px; border: 1px solid #333;")
        self.cover_label.setScaledContents(True)
        default_icon_path = os.path.join(os.path.dirname(__file__), 'resources', 'music_icon.png')
        if os.path.exists(default_icon_path):
             pixmap = QPixmap(default_icon_path)
             if not pixmap.isNull():
                  self.cover_label.setPixmap(pixmap.scaled(30, 30, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                  self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.cover_label)
        
        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)
        info_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        
        self.title_label = ElidedLabel(title, color="#ffffff")
        f = self.title_label.font()
        f.setPixelSize(17)
        self.title_label.setFont(f)
        
        self.artist_label = ElidedLabel(artist, color="#bbbbbb")
        f2 = self.artist_label.font()
        f2.setPixelSize(14)
        self.artist_label.setFont(f2)
        
        info_layout.addWidget(self.title_label)
        info_layout.addWidget(self.artist_label)
        
        layout.addLayout(info_layout)
        layout.setStretch(2, 1)

        self.menu_btn = KebabMenuButton()
        self.menu_btn.clicked.connect(self.show_context_menu)
        layout.addWidget(self.menu_btn)

    def set_cover_image(self, pixmap):
        self.cover_label.setPixmap(pixmap)
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
    def show_context_menu(self):
        from PyQt6.QtWidgets import QMenu, QWidgetAction
        from PyQt6.QtGui import QAction
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #2a2a2a; border: 1px solid #333; border-radius: 8px; padding: 5px; }
            QMenu::item { color: white; padding: 8px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #444; }
        """)
        
        if self.is_library_mode:
            del_action = QAction("이 라이브러리에서 삭제하기", self)
            del_action.triggered.connect(lambda: self.request_remove.emit(self.song_data))
            menu.addAction(del_action)
        else:
            add_action = QAction("내 라이브러리에 추가", self)
            add_action.triggered.connect(lambda: self.request_add.emit(self.song_data))
            menu.addAction(add_action)
            
        menu.exec(self.menu_btn.mapToGlobal(self.menu_btn.rect().bottomRight()) - QPoint(int(menu.sizeHint().width()), 0))

    def set_playing(self, playing):
        self.is_playing = playing
        if playing:
            # 재생 중일 때 스타일 (약간 밝은 배경 + 초록색 텍스트)
            self.setStyleSheet("MusicItemWidget { background-color: rgba(255, 255, 255, 0.1); border-radius: 10px; }")
            # ElidedLabel엔 change_color가 없으므로 직접 스타일 설정 로직이 필요하지만
            # ElidedLabel이 QLabel 상속이면 setStyleSheet가 먹힐 수도 있고 아닐 수도 있음.
            # 가장 확실한 건 paintEvent 오버라이딩된 ElidedLabel을 수정하거나
            # 그냥 title_label을 다시 만드는 것.
            # 여기서는 ElidedLabel에 color 속성이 있으므로 그걸 수정하고 repaint 유도.
            if hasattr(self.title_label, 'color'):
                self.title_label.color = "#00d26a"
                self.title_label.update()
        else:
            self.setStyleSheet("MusicItemWidget { background-color: transparent; border-radius: 10px; } MusicItemWidget:hover { background-color: #2a2a2a; }")
            if hasattr(self.title_label, 'color'):
                self.title_label.color = "#ffffff"
                self.title_label.update()

class MelonCrawler(QThread):
    finished = pyqtSignal(list)
    def run(self):
        url = "https://www.melon.com/chart/index.htm"
        headers = {"User-Agent": "Mozilla/5.0"}
        music_list = []
        try:
            response = requests.get(url, headers=headers)
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                rows = soup.select('.lst50') + soup.select('.lst100')
                for i, row in enumerate(rows[:100]):
                    try:
                        title = row.select_one('.ellipsis.rank01 a').text.strip()
                        artist = row.select_one('.ellipsis.rank02 a').text.strip()
                        img_tag = row.select_one('.image_typeAll img')
                        img_url = img_tag['src'] if img_tag else None
                        music_list.append({"title": title, "artist": artist, "img_url": img_url, "rank": i + 1})
                    except: continue
        except: pass
        self.finished.emit(music_list)

class YoutubeSearcher(QThread):
    finished = pyqtSignal(str)
    
    def __init__(self, query):
        super().__init__()
        self.query = query

    def run(self):
        try:
            search_query = requests.utils.quote(self.query)
            url = f"https://www.youtube.com/results?search_query={search_query}"
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
                "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7"
            }
            response = requests.get(url, headers=headers)
            if response.status_code == 200:
                video_ids = re.findall(r'"videoId":"(.{11})"', response.text)
                if video_ids:
                    video_url = f"https://www.youtube.com/watch?v={video_ids[0]}"
                    self.finished.emit(video_url)
                    return
        except Exception as e:
            print(f"Youtube Search Error: {e}")
        self.finished.emit("")

class ItunesSearchCrawler(QThread):
    finished = pyqtSignal(list)
    def __init__(self, keyword, limit=50):
        super().__init__()
        self.keyword = keyword
        self.limit = limit
    def run(self):
        url = "https://itunes.apple.com/search"
        params = {"term": self.keyword, "entity": "song", "country": "KR", "limit": self.limit}
        results = []
        try:
            response = requests.get(url, params=params)
            if response.status_code == 200:
                data = response.json()
                for i, item in enumerate(data.get('results', [])):
                    results.append({
                        "title": item.get('trackName'),
                        "artist": item.get('artistName'),
                        "img_url": item.get('artworkUrl100'),
                        "rank": i + 1
                    })
        except: pass
        self.finished.emit(results)

class CustomInputDialog(QDialog):
    def __init__(self, title, label, ok_text="확인", default_text="", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedSize(300, 160)
        self.setStyleSheet("""
            QDialog { background-color: #2a2a2a; border: 1px solid #333; border-radius: 12px; }
            QLabel { color: white; font-size: 14px; }
            QLineEdit { background-color: #1a1a1a; border: 1px solid #333; border-radius: 6px; padding: 8px; color: white; }
            QPushButton { background-color: #444; color: white; border: none; border-radius: 6px; padding: 8px 16px; font-weight: bold; }
            QPushButton:hover { background-color: #555; }
        """)
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.addWidget(QLabel(label))
        self.input = QLineEdit()
        self.input.setText(default_text)
        self.input.setPlaceholderText("입력하세요")
        self.input.returnPressed.connect(self.accept)
        layout.addWidget(self.input)
        
        btn_layout = QHBoxLayout()
        self.ok_btn = QPushButton(ok_text)
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn = QPushButton("취소")
        self.cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addStretch(1)
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addWidget(self.ok_btn)
        layout.addLayout(btn_layout)
        
    def get_text(self):
        return self.input.text().strip()

class CustomConfirmDialog(QDialog):
    def __init__(self, title, text, ok_text="확인", parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedSize(300, 140)
        self.setStyleSheet("""
            QDialog { background-color: #2a2a2a; border: 1px solid #333; border-radius: 12px; }
            QLabel { color: white; font-size: 14px; }
            QPushButton { background-color: #444; color: white; border: none; border-radius: 6px; padding: 8px 16px; font-weight: bold; }
            QPushButton:hover { background-color: #555; }
        """)
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(lbl)
        
        btn_layout = QHBoxLayout()
        self.ok_btn = QPushButton(ok_text)
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn = QPushButton("취소")
        self.cancel_btn.clicked.connect(self.reject)
        
        btn_layout.addStretch(1)
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addWidget(self.ok_btn)
        layout.addLayout(btn_layout)

class LibraryItemWidget(QWidget):
    request_image_load = pyqtSignal(int, int, str) # lib_idx, song_idx, url

    def __init__(self, lib_index, name, songs, parent=None):
        super().__init__(parent)
        self.lib_index = lib_index
        self.songs = songs
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("LibraryItemWidget { background-color: transparent; border-radius: 12px; }")
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(10, 10, 10, 10)
        self.layout.setSpacing(8)
        
        self.thumb_frame = QFrame()
        self.thumb_frame.setStyleSheet("background-color: #2a2a2a; border-radius: 12px;")
        self.thumb_frame.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        thumb_layout = QVBoxLayout(self.thumb_frame)
        thumb_layout.setContentsMargins(0, 0, 0, 0)
        
        self.cover_label = QLabel()
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_label.setStyleSheet("color: #666; font-size: 14px; border-radius: 12px;")
        self.cover_label.setText("곡 없음")
        self.cover_label.setScaledContents(False)
        thumb_layout.addWidget(self.cover_label)
        
        self.badge_widget = QWidget(self.thumb_frame)
        self.badge_widget.setStyleSheet("background-color: rgba(0, 0, 0, 0.7); border-radius: 6px;")
        self.badge_label = QLabel(f"≡ {len(songs)}", self.badge_widget)
        self.badge_label.setStyleSheet("color: white; font-weight: bold; font-size: 12px; background: transparent;")
        self.badge_layout = QHBoxLayout(self.badge_widget)
        self.badge_layout.setContentsMargins(8, 4, 8, 4)
        self.badge_layout.addWidget(self.badge_label)
        self.badge_widget.adjustSize()
        
        self.layout.addWidget(self.thumb_frame, stretch=1)
        
        self.title_label = ElidedLabel(name, color="#ffffff")
        f = self.title_label.font()
        f.setPixelSize(15)
        self.title_label.setFont(f)
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.layout.addWidget(self.title_label)
        
        self.current_pixmap = None
        self.image_cache = {} # {song_idx: pixmap}
        self.current_song_idx = 0
        
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        self.timer.timeout.connect(self.rotate_cover)

    def resizeEvent(self, event):
        w, h = self.thumb_frame.width(), self.thumb_frame.height()
        bw, bh = self.badge_widget.width(), self.badge_widget.height()
        self.badge_widget.move(w - bw - 10, h - bh - 10)
        self.badge_widget.raise_()
        self.update_cover()
        super().resizeEvent(event)

    def enterEvent(self, event):
        self.setStyleSheet("LibraryItemWidget { background-color: rgba(255, 255, 255, 0.05); border-radius: 12px; }")
        if self.songs and len(self.songs) > 1:
            self.timer.start()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.setStyleSheet("LibraryItemWidget { background-color: transparent; border-radius: 12px; }")
        self.timer.stop()
        self.current_song_idx = 0
        self.show_current_cover() # Reset to first song
        super().leaveEvent(event)
        
    def rotate_cover(self):
        if not self.songs: return
        self.current_song_idx = (self.current_song_idx + 1) % len(self.songs)
        self.show_current_cover()
        
    def show_current_cover(self):
        if not self.songs: return
        idx = self.current_song_idx
        
        if idx in self.image_cache:
            self.set_cover_image(self.image_cache[idx])
        else:
            # Request load
            song = self.songs[idx]
            url = song.get('img_url')
            if url:
                self.request_image_load.emit(self.lib_index, idx, url)
            else:
                pass

    def cache_image(self, song_idx, pixmap):
        self.image_cache[song_idx] = pixmap
        if self.current_song_idx == song_idx:
            self.set_cover_image(pixmap)

    def set_cover_image(self, pixmap):
        self.current_pixmap = pixmap
        self.cover_label.setText("")
        self.update_cover()

    def update_cover(self):
        if self.current_pixmap and not self.cover_label.size().isEmpty():
            scaled = self.current_pixmap.scaled(
                self.cover_label.size(), 
                Qt.AspectRatioMode.KeepAspectRatio, 
                Qt.TransformationMode.SmoothTransformation
            )
            self.cover_label.setPixmap(scaled)

class SongListWidget(QListWidget):
    orderChanged = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setDragEnabled(False)
        self.setAcceptDrops(False)
        self.setDragDropMode(QAbstractItemView.DragDropMode.NoDragDrop)
        
        self.dragging = False
        self.drag_item = None
        self.drag_widget = None
        self.drag_start_pos = None
        self.drag_offset = 0
        self.target_row = -1

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            item = self.itemAt(event.pos())
            if item:
                self.drag_start_pos = event.pos()
                self.drag_item = item
                widget = self.itemWidget(item)
                if widget:
                    self.drag_offset = event.pos().y() - widget.geometry().y()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not self.drag_start_pos:
            return super().mouseMoveEvent(event)
            
        if not self.dragging:
            if (event.pos() - self.drag_start_pos).manhattanLength() > QApplication.startDragDistance():
                self.start_custom_drag()
        
        if self.dragging:
            new_y = event.pos().y() - self.drag_offset
            max_y = self.viewport().height() - (self.drag_widget.height() if self.drag_widget else 0)
            new_y = max(0, min(new_y, max_y))
            
            if self.drag_widget:
                self.drag_widget.move(0, new_y)
            
            # 타겟 로우 계산
            check_x = self.contentsMargins().left() + 5
            check_pos = QPoint(check_x, event.pos().y())
            item = self.itemAt(check_pos)
            
            if item:
                self.target_row = self.row(item)
                self.setCurrentItem(item)
            else:
                count = self.count()
                if count > 0:
                    last_rect = self.visualItemRect(self.item(count-1))
                    if event.pos().y() > last_rect.bottom():
                        self.target_row = count
                    else:
                        self.target_row = 0
                else:
                    self.target_row = 0

            # 자동 스크롤
            if event.pos().y() < 20:
                self.verticalScrollBar().setValue(self.verticalScrollBar().value() - 10)
            elif event.pos().y() > self.viewport().height() - 20:
                self.verticalScrollBar().setValue(self.verticalScrollBar().value() + 10)
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.dragging:
            self.finish_custom_drag()
        else:
            super().mouseReleaseEvent(event)
        self.drag_start_pos = None

    def start_custom_drag(self):
        self.dragging = True
        widget = self.itemWidget(self.drag_item)
        if not widget:
            self.dragging = False
            return
            
        self.target_row = self.row(self.drag_item)

        pixmap = widget.grab()
        self.drag_widget = QLabel(self)
        self.drag_widget.setPixmap(pixmap)
        self.drag_widget.setFixedSize(widget.size())
        self.drag_widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.drag_widget.show()
        self.drag_widget.raise_()
        
        # 원본 위젯 유지 (렉 방지 및 위치 참고용)

    def finish_custom_drag(self):
        self.dragging = False
        if self.drag_widget:
            self.drag_widget.deleteLater()
        self.drag_widget = None
        
        current_row = self.row(self.drag_item)
        if current_row != -1 and self.target_row != -1:
            if self.target_row > current_row:
                self.target_row -= 1
            
            if current_row != self.target_row:
                # 위젯 데이터 백업
                widget = self.itemWidget(self.drag_item)
                song_data = None
                song_id = None
                is_playing = False
                is_lib_mode = False
                current_pixmap = None
                
                if widget:
                    song_data = getattr(widget, 'song_data', None)
                    song_id = getattr(widget, 'song_id', None)
                    is_playing = getattr(widget, 'is_playing', False)
                    is_lib_mode = getattr(widget, 'is_library_mode', False)
                    if hasattr(widget, 'cover_label') and widget.cover_label.pixmap() and not widget.cover_label.pixmap().isNull():
                        current_pixmap = widget.cover_label.pixmap().copy()

                self.takeItem(current_row)
                self.insertItem(self.target_row, self.drag_item)
                
                # 위젯 복구
                if song_data:
                    # MusicItemWidget 재생성
                    new_widget = MusicItemWidget(
                        song_data.get('rank', 1),
                        song_data.get('title', ''),
                        song_data.get('artist', ''),
                        song_data.get('img_url'),
                        is_library_mode=is_lib_mode
                    )
                    if song_id: new_widget.song_id = song_id
                    new_widget.set_playing(is_playing)
                    
                    if current_pixmap:
                        new_widget.set_cover_image(current_pixmap)
                        
                    self.setItemWidget(self.drag_item, new_widget)
                    
                self.orderChanged.emit()

class LibraryDetailView(QWidget):
    back_clicked = pyqtSignal()
    update_needed = pyqtSignal()
    delete_requested = pyqtSignal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_index = -1
        self.current_data = None
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 30, 20, 20)
        
        top_bar = QHBoxLayout()
        top_bar.setSpacing(5)
        top_bar.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        
        self.title_label = ElidedLabel("", color="#ffffff")
        self.title_label.setObjectName("titleLabel")
        f = self.title_label.font()
        f.setPixelSize(24)
        f.setBold(True)
        self.title_label.setFont(f)
        self.title_label.setContentsMargins(0, 0, 0, 0)
        top_bar.addWidget(self.title_label, 1)
        
        self.menu_btn = KebabMenuButton()
        self.menu_btn.clicked.connect(self.show_menu)
        top_bar.addWidget(self.menu_btn)
        layout.addLayout(top_bar)
        
        self.back_btn = QPushButton("뒤로 가기")
        self.back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.back_btn.setStyleSheet("""
            QPushButton { 
                background: transparent; 
                color: #888; 
                font-size: 14px; 
                text-align: center; 
                padding: 12px 0; 
                border: none;
                border-top: 1px solid #333;
                border-bottom: 1px solid #333;
                margin-top: 5px;
            }
            QPushButton:hover { 
                background-color: rgba(255, 255, 255, 0.05);
                color: #ccc; 
            }
        """)
        self.back_btn.clicked.connect(self.back_clicked.emit)
        layout.addWidget(self.back_btn)

        self.songs_list = SongListWidget()
        self.songs_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.songs_list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { border: none; padding: 0px; }
            QListWidget::item:selected { background-color: rgba(255, 255, 255, 0.05); border-radius: 10px; }
            QListWidget::item:hover { background-color: rgba(255, 255, 255, 0.05); border-radius: 10px; }
        """)
        self.songs_list.orderChanged.connect(self.on_order_changed)
        layout.addWidget(self.songs_list)
        
        self.image_loader = ImageLoader()
        self.image_loader.image_loaded.connect(self.on_image_loaded)
        self.image_loader.start()

    def set_data(self, index, data):
        self.current_index = index
        self.current_data = data
        self.title_label.setText(data['name'])
        self.load_songs()

    def load_songs(self, keep_scroll=False):
        v_scroll = 0
        if keep_scroll:
            v_scroll = self.songs_list.verticalScrollBar().value()
            
        self.songs_list.clear()
        self.image_loader.clear_tasks()
        
        if not self.current_data or 'songs' not in self.current_data:
            return

        for i, song in enumerate(self.current_data['songs']):
            widget = MusicItemWidget(i + 1, song['title'], song['artist'], song['img_url'], is_library_mode=True)
            widget.request_remove.connect(self.remove_song)
            item = QListWidgetItem(self.songs_list)
            item.setSizeHint(QSize(0, 76))
            item.setData(Qt.ItemDataRole.UserRole, song)
            self.songs_list.addItem(item)
            self.songs_list.setItemWidget(item, widget)
            if song['img_url']:
                self.image_loader.add_task(i, song['img_url'])
                
        if keep_scroll:
            self.songs_list.verticalScrollBar().setValue(v_scroll)

    def on_order_changed(self):
        new_songs = []
        for i in range(self.songs_list.count()):
            item = self.songs_list.item(i)
            # 드래그 앤 드롭 시 위젯 데이터가 최신일 수 있음
            data = item.data(Qt.ItemDataRole.UserRole)
            if data:
                new_songs.append(data)
                
            # 시그널 재연결 (위젯이 재생성되었으므로)
            widget = self.songs_list.itemWidget(item)
            if widget:
                try: widget.request_remove.disconnect()
                except: pass
                widget.request_remove.connect(self.remove_song)
        
        self.current_data['songs'] = new_songs
        # self.load_songs() 제거: UI 깜빡임 및 재생 상태 초기화 방지
        self.update_needed.emit()

    def remove_song(self, song_data):
        if self.current_data and 'songs' in self.current_data:
            songs = self.current_data['songs']
            found = False
            for i, s in enumerate(songs):
                if s['title'] == song_data['title'] and s['artist'] == song_data['artist']:
                    del songs[i]
                    found = True
                    break
            if found:
                self.load_songs()
                self.update_needed.emit()

    def on_image_loaded(self, index, data, url):
        if index >= self.songs_list.count(): return
        item = self.songs_list.item(index)
        if not item: return
        widget = self.songs_list.itemWidget(item)
        if widget and isinstance(widget, MusicItemWidget):
            pixmap = QPixmap()
            pixmap.loadFromData(data)
            if not pixmap.isNull():
                widget.set_cover_image(pixmap)

    def show_menu(self):
        from PyQt6.QtWidgets import QMenu
        from PyQt6.QtGui import QAction
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #2a2a2a; border: 1px solid #333; border-radius: 8px; padding: 5px; }
            QMenu::item { color: white; padding: 8px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #444; }
        """)
        edit_action = QAction("이름 수정", self)
        edit_action.triggered.connect(self.rename_library)
        del_action = QAction("삭제", self)
        del_action.triggered.connect(self.delete_library)
        menu.addAction(edit_action)
        menu.addAction(del_action)
        menu.exec(self.menu_btn.mapToGlobal(self.menu_btn.rect().bottomRight()) - QPoint(int(menu.sizeHint().width()), 0))

    def rename_library(self):
        dialog = CustomInputDialog("이름 수정", "새 이름을 입력하세요", "수정하기", self.current_data['name'], self)
        if dialog.exec():
            text = dialog.get_text()
            if text:
                self.current_data['name'] = text
                self.title_label.setText(text)
                self.update_needed.emit()

    def delete_library(self):
        dialog = CustomConfirmDialog("삭제 확인", "정말로 삭제하시겠습니까?", "확인", self)
        if dialog.exec():
            self.delete_requested.emit(self.current_index)

class LibraryWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.stack = QStackedWidget(self)
        
        self.list_view = QWidget()
        list_layout = QVBoxLayout(self.list_view)
        list_layout.setContentsMargins(20, 30, 20, 20)
        
        top_bar = QHBoxLayout()
        top_bar.setSpacing(5)
        top_bar.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        
        title = QLabel("내 라이브러리")
        title.setObjectName("titleLabel")
        title.setContentsMargins(0, 0, 0, 0)
        top_bar.addWidget(title)
        
        self.menu_btn = KebabMenuButton()
        self.menu_btn.clicked.connect(self.show_main_menu)
        top_bar.addWidget(self.menu_btn)
        top_bar.addStretch(1)
        list_layout.addLayout(top_bar)
        
        self.lib_list = QListWidget()
        self.lib_list.setViewMode(QListWidget.ViewMode.IconMode)
        self.lib_list.setMovement(QListWidget.Movement.Static)
        self.lib_list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.lib_list.setSpacing(10)
        self.lib_list.setStyleSheet("""
            QListWidget { background: transparent; border: none; outline: none; }
            QListWidget::item { border: none; }
            QListWidget::item:selected { background-color: transparent; border: none; }
            QListWidget::item:hover { background-color: transparent; }
        """)
        self.lib_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.lib_list.itemClicked.connect(self.on_item_clicked)
        list_layout.addWidget(self.lib_list)
        
        self.detail_view = LibraryDetailView()
        self.detail_view.back_clicked.connect(self.show_list)
        self.detail_view.update_needed.connect(self.on_detail_update)
        self.detail_view.delete_requested.connect(self.delete_library)
        
        self.stack.addWidget(self.list_view)
        self.stack.addWidget(self.detail_view)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.addWidget(self.stack)
        
        self.libraries = []
        
        self.data_dir = os.path.join(os.path.dirname(__file__), 'data', 'libraries')
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
            
        self.load_libraries()
        
        self.image_loader = ImageLoader()
        self.image_loader.image_loaded.connect(self.on_cover_loaded)
        self.image_loader.start()
        
        self.refresh_list()

    def on_detail_update(self):
        # UI 업데이트 시 저장 트리거
        idx = self.detail_view.current_index
        if idx >= 0:
            self.save_library(idx)
        self.refresh_list()

    def load_libraries(self):
        self.libraries = []
        if os.path.exists(self.data_dir):
            for filename in os.listdir(self.data_dir):
                if filename.endswith('.json'):
                    try:
                        with open(os.path.join(self.data_dir, filename), 'r', encoding='utf-8') as f:
                            data = json.load(f)
                            if 'id' not in data:
                                data['id'] = filename.replace('.json', '')
                            if 'songs' not in data:
                                data['songs'] = []
                            self.libraries.append(data)
                    except: pass

    def save_library(self, index):
        if 0 <= index < len(self.libraries):
            data = self.libraries[index]
            file_path = os.path.join(self.data_dir, f"{data['id']}.json")
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=4)
            except: pass

    def show_main_menu(self):
        from PyQt6.QtWidgets import QMenu
        from PyQt6.QtGui import QAction
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #2a2a2a; border: 1px solid #333; border-radius: 8px; padding: 5px; }
            QMenu::item { color: white; padding: 8px 20px; border-radius: 4px; }
            QMenu::item:selected { background-color: #444; }
        """)
        add_action = QAction("새 라이브러리 추가", self)
        add_action.triggered.connect(self.open_add_dialog)
        menu.addAction(add_action)
        menu.exec(self.menu_btn.mapToGlobal(self.menu_btn.rect().bottomRight()) - QPoint(int(menu.sizeHint().width()), 0))

    def open_add_dialog(self):
        dialog = CustomInputDialog("새 라이브러리", "라이브러리 이름", "추가하기", "", self)
        if dialog.exec():
            name = dialog.get_text()
            if name:
                self.add_library_item(name)
                
    def add_library_item(self, name):
        new_lib = {"id": str(uuid.uuid4()), "name": name, "songs": []}
        self.libraries.append(new_lib)
        self.save_library(len(self.libraries) - 1)
        self.refresh_list()
        
    def refresh_list(self):
        self.lib_list.clear()
        self.image_loader.clear_tasks()
        
        for i, lib in enumerate(self.libraries):
            item = QListWidgetItem(self.lib_list)
            item.setData(Qt.ItemDataRole.UserRole, i)
            # 곡 수 업데이트, 라이브러리 데이터 전달
            widget = LibraryItemWidget(i, lib['name'], lib['songs'])
            widget.request_image_load.connect(self.on_request_image_load)
            self.lib_list.addItem(item)
            self.lib_list.setItemWidget(item, widget)
            
            # 첫 번째 곡의 커버 이미지 로드
            if lib['songs']:
                first_song = lib['songs'][0]
                if first_song.get('img_url'):
                    self.image_loader.add_task(i, first_song['img_url']) # 초기에는 int key 사용
        self.update_grid_size()
    
    def on_request_image_load(self, lib_idx, song_idx, url):
        self.image_loader.add_task((lib_idx, song_idx), url) # Tuple key 사용
        
    def on_cover_loaded(self, key, data, url):
        pixmap = QPixmap()
        pixmap.loadFromData(data)
        if pixmap.isNull(): return

        if isinstance(key, int):
            # 초기 로딩 (대표 이미지)
            if key < self.lib_list.count():
                item = self.lib_list.item(key)
                widget = self.lib_list.itemWidget(item)
                if isinstance(widget, LibraryItemWidget):
                    widget.cache_image(0, pixmap) # 0번 인덱스 캐싱
        elif isinstance(key, tuple):
            # 순환 로딩 (추가 이미지)
            lib_idx, song_idx = key
            if lib_idx < self.lib_list.count():
                item = self.lib_list.item(lib_idx)
                widget = self.lib_list.itemWidget(item)
                if isinstance(widget, LibraryItemWidget):
                    widget.cache_image(song_idx, pixmap)

    def update_grid_size(self):
        viewport_width = self.lib_list.viewport().width()
        if viewport_width > 0:
            item_width = (viewport_width - 60) // 2
            item_height = int(item_width * 0.65)
            self.lib_list.setGridSize(QSize(item_width, item_height + 40))
            for i in range(self.lib_list.count()):
                self.lib_list.item(i).setSizeHint(QSize(item_width, item_height + 40))

    def resizeEvent(self, event):
        self.update_grid_size()
        super().resizeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        QTimer.singleShot(0, self.update_grid_size)

    def on_item_clicked(self, item):
        index = item.data(Qt.ItemDataRole.UserRole)
        if index is not None and 0 <= index < len(self.libraries):
            self.detail_view.set_data(index, self.libraries[index])
            self.stack.setCurrentWidget(self.detail_view)
            
    def show_list(self):
        self.stack.setCurrentWidget(self.list_view)
        
    def delete_library(self, index):
        if 0 <= index < len(self.libraries):
            lib = self.libraries[index]
            file_path = os.path.join(self.data_dir, f"{lib['id']}.json")
            if os.path.exists(file_path):
                try: os.remove(file_path)
                except: pass

            del self.libraries[index]
            self.refresh_list()
            self.show_list()

    def update_detail_view(self, index):
        if self.stack.currentWidget() == self.detail_view:
            if self.detail_view.current_index == index:
                self.detail_view.load_songs()
                self.detail_view.songs_list.scrollToBottom()

class Sidebar(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidebar")
        self.setFixedWidth(70)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 20, 10, 20)
        layout.setSpacing(20)
        self.home_btn = QPushButton()
        self.home_btn.setObjectName("sidebarBtn")
        self.home_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_icon(self.home_btn, "home_icon.png")
        self.search_btn = QPushButton()
        self.search_btn.setObjectName("sidebarBtn")
        self.search_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_icon(self.search_btn, "search_icon.png")
        self.library_btn = QPushButton()
        self.library_btn.setObjectName("sidebarBtn")
        self.library_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.set_icon(self.library_btn, "library_icon.png")
        layout.addWidget(self.home_btn)
        layout.addWidget(self.search_btn)
        layout.addWidget(self.library_btn)
        layout.addStretch(1)
    def set_icon(self, btn, filename):
        path = os.path.join(os.path.dirname(__file__), 'resources', filename)
        if os.path.exists(path):
            btn.setIcon(QIcon(path))
            btn.setIconSize(QSize(32, 32))

class Blob:
    def __init__(self, color, x, y, dx, dy):
        self.color = color
        self.x = x
        self.y = y
        self.dx = dx
        self.dy = dy
    
    def move(self, width, height):
        self.x += self.dx
        self.y += self.dy
        margin = 100
        if self.x <= -margin or self.x >= width + margin: self.dx *= -1
        if self.y <= -margin or self.y >= height + margin: self.dy *= -1

class MeshGradientBackground(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.current_blobs = []
        self.next_blobs = []
        self.fade_val = 0.0 
        
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_animation)
        self.timer.start(30)
        
        self.fade_anim = QVariantAnimation()
        self.fade_anim.setDuration(1000) # 1초 동안 부드럽게 전환
        self.fade_anim.setStartValue(0.0)
        self.fade_anim.setEndValue(1.0)
        self.fade_anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self.fade_anim.valueChanged.connect(self.update_fade)
        self.fade_anim.finished.connect(self.on_fade_finished)
        
    def update_fade(self, val):
        self.fade_val = val
        self.update()
        
    def on_fade_finished(self):
        if self.next_blobs:
            self.current_blobs = self.next_blobs
            self.next_blobs = []
            self.fade_val = 0.0
            
    def update_animation(self):
        w = self.width() if self.width() > 0 else 800
        h = self.height() if self.height() > 0 else 600
        
        for blob in self.current_blobs:
            blob.move(w, h)
        for blob in self.next_blobs:
            blob.move(w, h)
        self.update()

    def set_image(self, pixmap):
        if not pixmap or pixmap.isNull(): return
        
        # 4분면 색상 추출
        img = pixmap.toImage().scaled(50, 50)
        colors = []
        quads = [(0,0,25,25), (25,0,25,25), (0,25,25,25), (25,25,25,25)]
        
        import random
        for qx, qy, qw, qh in quads:
            r, g, b, c = 0, 0, 0, 0
            for y in range(qy, qy+qh):
                for x in range(qx, qx+qw):
                    col = img.pixelColor(x, y)
                    r += col.red(); g += col.green(); b += col.blue(); c +=1
            if c:
                base_col = QColor(r//c, g//c, b//c)
                h, s, v, _ = base_col.getHsv()
                s = min(255, int(s * 1.5) + 50)
                v = max(100, min(255, int(v * 1.2)))
                base_col.setHsv(h, s, v)
                colors.append(base_col)
        
        # Blob 생성
        w = self.width() if self.width() > 0 else 800
        h = self.height() if self.height() > 0 else 600
        new_blobs = []
        
        for i, col in enumerate(colors):
            cx = (i % 2) * w * 0.6 + w * 0.2
            cy = (i // 2) * h * 0.6 + h * 0.2
            dx = random.uniform(-1.5, 1.5)
            dy = random.uniform(-1.5, 1.5)
            new_blobs.append(Blob(col, cx, cy, dx, dy))
            
        if not self.current_blobs:
            self.current_blobs = new_blobs
        else:
            self.next_blobs = new_blobs
            if self.fade_anim.state() == QVariantAnimation.State.Running:
                self.fade_anim.stop()
            self.fade_anim.start()
            
    def paintEvent(self, event):
        if not self.current_blobs and not self.next_blobs:
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor(18, 18, 18))
            return
            
        scale_factor = 32
        target_w = max(1, self.width() // scale_factor)
        target_h = max(1, self.height() // scale_factor)
        
        buffer = QImage(target_w, target_h, QImage.Format.Format_ARGB32_Premultiplied)
        buffer.fill(QColor(10, 10, 10))
        
        p = QPainter(buffer)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen) 
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Draw Blobs Helper
        def draw_blobs(blobs, opacity):
            p.setOpacity(opacity)
            for blob in blobs:
                bx = blob.x / scale_factor
                by = blob.y / scale_factor
                rad = max(target_w, target_h) * 1.0 
                
                grad = QRadialGradient(bx, by, rad)
                grad.setColorAt(0, blob.color)
                grad.setColorAt(1, Qt.GlobalColor.transparent)
                
                p.setBrush(QBrush(grad)) # QBrush 적용
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(bx, by), rad, rad)

        # 1. Current Blobs
        if self.current_blobs:
            # fade_val가 0이면 1.0, 1이면 0.0 (사라짐)
            # 하지만 부드러운 전환을 위해 Crossfade: opacity = 1 - fade_val
            draw_blobs(self.current_blobs, 1.0 - self.fade_val)
            
        # 2. Next Blobs
        if self.next_blobs and self.fade_val > 0:
            draw_blobs(self.next_blobs, self.fade_val)
            
        p.end()
        
        painter = QPainter(self)
        painter.drawImage(self.rect(), buffer)
        
        overlay = QLinearGradient(0, 0, 0, self.height())
        overlay.setColorAt(0, QColor(0, 0, 0, 50)) 
        overlay.setColorAt(1, QColor(0, 0, 0, 200)) 
        painter.fillRect(self.rect(), overlay)

class MarqueeLabel(QLabel):
    def __init__(self, text, font_size=20, color="#ffffff", parent=None):
        super().__init__(parent)
        self.full_text = text
        self.font_size = font_size
        self.color = color
        self.offset = 0
        
        # 폰트
        f = QFont("Jua")
        f.setPixelSize(font_size)
        f.setBold(True)
        self.setFont(f)
        
        self.timer = QTimer(self)
        self.timer.setInterval(30)
        self.timer.timeout.connect(self.update_scroll)
        
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def setText(self, text):
        self.full_text = text
        self.offset = 0
        self.update()
        # Timer start/stop check in paintEvent or resizeEvent
        
    def update_scroll(self):
        self.offset -= 1
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self.full_text)
        # Gap
        gap = 50
        cycle = text_w + gap
        if self.offset < -cycle:
            self.offset += cycle
        self.update()

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0: return

        # High-DPI 지원
        dpr = self.devicePixelRatio()
        
        # 1. 버퍼에 텍스트 그리기 (실제 픽셀 크기)
        buffer = QPixmap(int(w * dpr), int(h * dpr))
        buffer.fill(Qt.GlobalColor.transparent)
        buffer.setDevicePixelRatio(dpr) # 논리적 좌표계 사용 가능
        
        p = QPainter(buffer)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setFont(self.font())
        p.setPen(QColor(self.color))
        
        fm = QFontMetrics(self.font())
        text_w = fm.horizontalAdvance(self.full_text)
        y = int((h + fm.ascent() - fm.descent()) / 2)
        
        if not self.timer.isActive():
            # 짧으면 중앙 정렬 (Fade 없음)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self.full_text)
        else:
            # 길면 스크롤 + Fade
            gap = 50
            p.drawText(self.offset, y, self.full_text)
            p.drawText(self.offset + text_w + gap, y, self.full_text)
            
            # Alpha Mask 적용
            fade_w = 40
            if fade_w > w / 2: fade_w = w / 2

            grad = QLinearGradient(0, 0, w, 0)
            grad.setColorAt(0.0, Qt.GlobalColor.transparent)
            grad.setColorAt(fade_w / w, Qt.GlobalColor.black) # Alpha=255
            grad.setColorAt(1.0 - fade_w / w, Qt.GlobalColor.black)
            grad.setColorAt(1.0, Qt.GlobalColor.transparent)
            
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
            p.fillRect(self.rect(), grad)
            
        p.end()
        
        # 2. 화면에 버퍼 복사
        painter = QPainter(self)
        painter.drawPixmap(0, 0, buffer)

class PlayerControlBar(QFrame):
    prev_clicked = pyqtSignal()
    next_clicked = pyqtSignal()
    slider_pressed = pyqtSignal()
    slider_released = pyqtSignal()
    slider_moved = pyqtSignal(int)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("playerBar")
        self.setFixedHeight(120)
        self.setStyleSheet("background-color: #1a1a1a;")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 10, 20, 20)
        
        # Time Slider Area
        time_layout = QHBoxLayout()
        self.time_curr_lbl = QLabel("0:00")
        self.time_curr_lbl.setStyleSheet("color: #bbb; font-size: 11px; min-width: 40px; qproperty-alignment: AlignRight;")
        
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, 100)
        self.slider.setStyleSheet("""
            QSlider::groove:horizontal { height: 4px; background: #333; border-radius: 2px; }
            QSlider::handle:horizontal { background: #1db954; width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; }
            QSlider::sub-page:horizontal { background: #1db954; border-radius: 2px; }
        """)
        self.slider.sliderPressed.connect(self.slider_pressed.emit)
        self.slider.sliderReleased.connect(self.slider_released.emit)
        self.slider.sliderMoved.connect(self.slider_moved.emit)
        
        self.time_total_lbl = QLabel("0:00")
        self.time_total_lbl.setStyleSheet("color: #bbb; font-size: 11px; min-width: 40px;")
        
        time_layout.addWidget(self.time_curr_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        time_layout.addWidget(self.slider)
        time_layout.addWidget(self.time_total_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
        
        layout.addLayout(time_layout)
        
        controls_layout = QHBoxLayout()
        controls_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        controls_layout.setSpacing(40)
        
        self.shuffle_btn = self.create_btn("Supplement not playing.png", 32)
        self.shuffle_mode = False
        self.shuffle_btn.clicked.connect(self.toggle_shuffle)
        
        self.prev_btn = self.create_btn("This song.png", 32)
        self.prev_btn.clicked.connect(self.prev_clicked.emit)
        
        self.play_btn = self.create_btn("stop.png", 56)
        self.is_playing = False
        self.play_btn.clicked.connect(self.toggle_play)
        
        self.next_btn = self.create_btn("next song.png", 32)
        self.next_btn.clicked.connect(self.next_clicked.emit)
        
        self.repeat_btn = self.create_btn("no repeat.png", 32)
        self.repeat_mode = 0
        self.repeat_btn.clicked.connect(self.toggle_repeat)
        
        controls_layout.addWidget(self.shuffle_btn)
        controls_layout.addWidget(self.prev_btn)
        controls_layout.addWidget(self.play_btn)
        controls_layout.addWidget(self.next_btn)
        controls_layout.addWidget(self.repeat_btn)
        
        layout.addLayout(controls_layout)
        
    def create_btn(self, icon_name, size):
        btn = QPushButton()
        btn.setFixedSize(size, size)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet("background: transparent; border: none;")
        self.set_btn_icon(btn, icon_name)
        return btn
        
    def set_btn_icon(self, btn, filename):
        path = os.path.join(os.path.dirname(__file__), 'resources', filename)
        if os.path.exists(path):
            btn.setIcon(QIcon(path))
            btn.setIconSize(btn.size())
            
    def toggle_play(self):
        self.is_playing = not self.is_playing
        if self.is_playing:
            self.set_btn_icon(self.play_btn, "Playing.png")
        else:
            self.set_btn_icon(self.play_btn, "stop.png")
            
    def toggle_shuffle(self):
        self.shuffle_mode = not self.shuffle_mode
        if self.shuffle_mode:
            self.set_btn_icon(self.shuffle_btn, "Supple playback.png")
        else:
            self.set_btn_icon(self.shuffle_btn, "Supplement not playing.png")
             
    def toggle_repeat(self):
        self.repeat_mode = (self.repeat_mode + 1) % 3
        self.set_repeat_mode(self.repeat_mode)

    def set_repeat_mode(self, mode):
        self.repeat_mode = mode
        if self.repeat_mode == 0:
            self.set_btn_icon(self.repeat_btn, "no repeat.png")
        elif self.repeat_mode == 1:
            self.set_btn_icon(self.repeat_btn, "repeat appetizer.png")
        else:
            self.set_btn_icon(self.repeat_btn, "repeat once.png")

    def set_shuffle_mode(self, enabled):
        self.shuffle_mode = enabled
        if self.shuffle_mode:
            self.set_btn_icon(self.shuffle_btn, "Supple playback.png")
        else:
            self.set_btn_icon(self.shuffle_btn, "Supplement not playing.png")

class HomeWidget(QWidget):
    request_add_to_library = pyqtSignal(dict)
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 30, 20, 20)
        title = QLabel("인기 음악 Top 100")
        title.setObjectName("titleLabel")
        layout.addWidget(title)
        self.music_list = QListWidget()
        self.music_list.setObjectName("musicList")
        self.music_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.music_list.setStyleSheet("""
            QListWidget { outline: 0; }
            QListWidget::item:selected { background-color: rgba(255, 255, 255, 0.1); border-radius: 10px; border: none; }
            QListWidget::item:hover { background-color: #2a2a2a; border-radius: 10px; }
        """)
        layout.addWidget(self.music_list)
        self.image_loader = ImageLoader()
        self.image_loader.image_loaded.connect(self.on_image_loaded)
        self.image_loader.start()
        QTimer.singleShot(100, self.load_chart)

    def load_chart(self):
        self.music_list.clear()
        self.image_loader.clear_tasks()
        item = QListWidgetItem()
        widget = QLabel("차트를 불러오는 중입니다...")
        widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        widget.setStyleSheet("color: #aaa; font-size: 16px; padding: 20px; background-color: transparent;")
        item.setSizeHint(QSize(0, 100))
        self.music_list.addItem(item)
        self.music_list.setItemWidget(item, widget)
        self.crawler = MelonCrawler()
        self.crawler.finished.connect(self.update_list)
        self.crawler.start()

    def update_list(self, data):
        self.music_list.clear()
        self.image_loader.clear_tasks()
        self.chart_data = data
        self.current_loaded_index = 0
        self.batch_size = 10
        self.load_next_batch()

    def load_next_batch(self):
        if not hasattr(self, 'chart_data') or self.current_loaded_index >= len(self.chart_data):
            return

        end_index = min(self.current_loaded_index + self.batch_size, len(self.chart_data))
        batch = self.chart_data[self.current_loaded_index : end_index]
        
        for i, song in enumerate(batch):
            global_index = self.current_loaded_index + i
            widget = MusicItemWidget(song['rank'], song['title'], song['artist'], song['img_url'], is_library_mode=False)
            widget.request_add.connect(self.request_add_to_library.emit)
            item = QListWidgetItem(self.music_list)
            item.setSizeHint(QSize(0, 76))
            self.music_list.addItem(item)
            self.music_list.setItemWidget(item, widget)
            if song['img_url']:
                self.image_loader.add_task(global_index, song['img_url'])
        
        self.current_loaded_index = end_index
        
        if self.current_loaded_index < len(self.chart_data):
            QTimer.singleShot(50, self.load_next_batch)

    def on_image_loaded(self, index, data, url):
        if index >= self.music_list.count(): return
        item = self.music_list.item(index)
        if not item: return
        widget = self.music_list.itemWidget(item)
        if widget and isinstance(widget, MusicItemWidget):
            pixmap = QPixmap()
            pixmap.loadFromData(data)
            if not pixmap.isNull():
                widget.set_cover_image(pixmap)

    def closeEvent(self, event):
        self.image_loader.stop()
        super().closeEvent(event)

class AutoSelectLineEdit(QLineEdit):
    def mousePressEvent(self, event):
        super().mousePressEvent(event)
        if self.text():
            QTimer.singleShot(0, self.selectAll)

class YoutubeSearchCrawler(QThread):
    finished = pyqtSignal(list)
    def __init__(self, keyword, limit=20):
        super().__init__()
        self.keyword = keyword
        self.limit = limit
    
    def run(self):
        # yt-dlp가 없으면 빈 결과 반환
        try:
            import yt_dlp
        except ImportError:
            self.finished.emit([])
            return

        results = []
        # 검색어에 'official audio' 등을 붙여서 음악 위주로 검색되게 유도
        search_query = f"{self.keyword}"
        
        ydl_opts = {
            'quiet': True,
            'default_search': f'ytsearch{self.limit}',
            'skip_download': True,
            'ignoreerrors': True,
            'extract_flat': True, # 중요: 빠르게 목록만 가져옴
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(search_query, download=False)
                if 'entries' in info:
                    for i, entry in enumerate(info['entries']):
                        if not entry: continue
                        vid = entry.get('id')
                        title = entry.get('title', 'Unknown')
                        artist = entry.get('uploader', 'Unknown')
                        
                        # 썸네일
                        img_url = f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg" if vid else None
                        
                        results.append({
                            'title': title,
                            'artist': artist,
                            'img_url': img_url,
                            'rank': i + 1,
                            'source': 'Youtube Music' # Spotify 대신
                        })
        except:
            pass
            
        self.finished.emit(results)

class SearchWidget(QWidget):
    request_add_to_library = pyqtSignal(dict)
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 30, 20, 20)
        title = QLabel("음악 검색")
        title.setObjectName("titleLabel")
        layout.addWidget(title)
        search_box = QHBoxLayout()
        self.input = AutoSelectLineEdit()
        self.input.setPlaceholderText("검색어를 입력하세요")
        self.input.setObjectName("searchInput")
        self.input.returnPressed.connect(self.do_search)
        search_box.addWidget(self.input)
        layout.addLayout(search_box)
        self.result_list = QListWidget()
        self.result_list.setObjectName("musicList")
        self.result_list.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.result_list.setStyleSheet("""
            QListWidget::item:hover { background-color: #2a2a2a; border-radius: 10px; }
        """)
        # self.result_list.itemClicked.connect(self.on_item_clicked) # 제거 (MusicPlayer에서 연결함)
        layout.addWidget(self.result_list)
        self.image_loader = ImageLoader()
        self.image_loader.image_loaded.connect(self.on_image_loaded)
        self.image_loader.start()
        self.current_offset = 0
        self.keyword = ""
        self.temp_dir = os.path.join(os.path.dirname(__file__), 'temp_data')
        if not os.path.exists(self.temp_dir):
            os.makedirs(self.temp_dir)
        self.json_path = os.path.join(self.temp_dir, 'search_cache.json')
        
    def do_search(self):
        self.keyword = self.input.text().strip()
        if not self.keyword: return
        if os.path.exists(self.json_path):
            try: os.remove(self.json_path)
            except: pass
        self.result_list.clear() 
        self.image_loader.clear_tasks()
        self.current_offset = 0
        item = QListWidgetItem()
        widget = QLabel("검색 중...")
        widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        widget.setStyleSheet("color: #aaa; font-size: 16px; padding: 20px; background-color: transparent;")
        item.setSizeHint(QSize(0, 100))
        self.result_list.addItem(item)
        self.result_list.setItemWidget(item, widget)
        self.load_data()
        
    def load_data(self):
        if self.current_offset == 0:
            # 첫 검색: iTunes + Youtube 병렬 실행
            self.aggregated_results = []
            self.pending_crawlers = 2
            
            # 1. iTunes
            self.crawler = ItunesSearchCrawler(self.keyword, limit=50)
            self.crawler.finished.connect(lambda d: self.on_partial_result(d, 'itunes'))
            self.crawler.start()
            
            # 2. Youtube (Spotify 대체)
            self.yt_crawler = YoutubeSearchCrawler(self.keyword, limit=20)
            self.yt_crawler.finished.connect(lambda d: self.on_partial_result(d, 'youtube'))
            self.yt_crawler.start()
        else:
            # 더보기: iTunes 결과만 확장 (단순화)
            req_limit = self.current_offset + 50
            self.crawler = ItunesSearchCrawler(self.keyword, limit=req_limit)
            self.crawler.finished.connect(self.on_search_finished)
            self.crawler.start()

    def on_partial_result(self, data, source):
        # 첫 검색 결과 집계
        if self.current_offset == 0:
            if data:
                self.aggregated_results.extend(data)
            
            self.pending_crawlers -= 1
            if self.pending_crawlers <= 0:
                # 간단한 랭킹 정렬 (선택 사항)
                # self.aggregated_results.sort(key=lambda x: x.get('rank', 999))
                self.on_search_finished(self.aggregated_results)
        
    def on_search_finished(self, data):
        if self.result_list.count() > 0:
            pass
        if self.current_offset > 0:
            if self.result_list.count() > 0:
                self.result_list.takeItem(self.result_list.count() - 1)
        else:
            self.result_list.clear()
        new_data = data[self.current_offset:]
        if not new_data:
            if self.current_offset == 0:
                self.show_no_result()
            else:
                self.show_no_more("모든 결과를 불러왔습니다.")
            return
        self.save_cache(data)
        start_idx = self.result_list.count()
        for i, song in enumerate(new_data):
            widget = MusicItemWidget(song['rank'], song['title'], song['artist'], song['img_url'], is_library_mode=False)
            widget.request_add.connect(self.request_add_to_library.emit)
            item = QListWidgetItem(self.result_list)
            item.setSizeHint(QSize(0, 76))
            self.result_list.addItem(item)
            self.result_list.setItemWidget(item, widget)
            widget_idx = start_idx + i
            if song['img_url']:
                self.image_loader.add_task(widget_idx, song['img_url'])
        self.current_offset += len(new_data)
        if len(new_data) >= 50:
            self.add_more_btn()
        else:
            self.show_no_more("모든 결과를 불러왔습니다.")
            
    def save_cache(self, data):
        try:
            with open(self.json_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
        except Exception as e:
            pass

    def show_no_result(self):
        item = QListWidgetItem(self.result_list)
        item.setSizeHint(QSize(0, 300))
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        text_label = QLabel("검색 결과가 없습니다.")
        text_label.setStyleSheet("color: #888; font-size: 20px; font-weight: bold; background-color: transparent;")
        text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(text_label)
        self.result_list.addItem(item)
        self.result_list.setItemWidget(item, container)

    def add_more_btn(self):
        more_item = QListWidgetItem()
        more_item.setData(Qt.ItemDataRole.UserRole, "more_btn")
        more_item.setSizeHint(QSize(0, 50))
        more_widget = QLabel("더보기")
        more_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        more_widget.setStyleSheet("color: #888; font-size: 14px; background-color: transparent; padding: 10px;")
        self.result_list.addItem(more_item)
        self.result_list.setItemWidget(more_item, more_widget)

    def show_no_more(self, text="모든 결과를 불러왔습니다."):
        more_item = QListWidgetItem()
        more_item.setData(Qt.ItemDataRole.UserRole, "no_more")
        more_item.setSizeHint(QSize(0, 50))
        more_widget = QLabel(text)
        more_widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
        more_widget.setStyleSheet("color: #555; font-size: 14px; padding: 10px;")
        self.result_list.addItem(more_item)
        self.result_list.setItemWidget(more_item, more_widget)

    def on_item_clicked(self, item):
        role = item.data(Qt.ItemDataRole.UserRole)
        if role == "more_btn":
            widget = self.result_list.itemWidget(item)
            if isinstance(widget, QLabel):
                widget.setText("로딩 중...")
            item.setFlags(Qt.ItemFlag.NoItemFlags) # 중복 클릭 방지
            self.load_data()

    def on_image_loaded(self, index, data, url):
        if index >= self.result_list.count(): return
        item = self.result_list.item(index)
        if not item: return
        widget = self.result_list.itemWidget(item)
        if widget and isinstance(widget, MusicItemWidget):
            pixmap = QPixmap()
            pixmap.loadFromData(data)
            if not pixmap.isNull():
                widget.set_cover_image(pixmap)

    def closeEvent(self, event):
        self.image_loader.stop()
        if os.path.exists(self.temp_dir):
            try: shutil.rmtree(self.temp_dir)
            except: pass
        super().closeEvent(event)

class MusicPlayer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("와즈의 뮤직세상")
        self.setMinimumSize(1100, 750)
        self.song_history = []
        self.font_family = load_custom_font()
        font = QFont(self.font_family, 10)
        QApplication.instance().setFont(font)
        
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 1. Sidebar
        self.sidebar = Sidebar()
        self.sidebar.home_btn.clicked.connect(lambda: self.switch_tab(0))
        self.sidebar.search_btn.clicked.connect(lambda: self.switch_tab(1))
        self.sidebar.library_btn.clicked.connect(lambda: self.switch_tab(2))
        main_layout.addWidget(self.sidebar)
        
        # 2. Content Frame (List)
        list_frame = QFrame()
        list_frame.setObjectName("leftFrame")
        list_layout = QVBoxLayout(list_frame)
        list_layout.setContentsMargins(0, 0, 0, 0)
        
        self.stack = QStackedWidget()
        self.home_view = HomeWidget()
        self.search_view = SearchWidget()
        self.library_view = LibraryWidget()
        
        self.stack.addWidget(self.home_view)
        self.stack.addWidget(self.search_view)
        self.stack.addWidget(self.library_view)
        
        list_layout.addWidget(self.stack)
        main_layout.addWidget(list_frame, 4)
        
        # 3. Right Frame (Player Area)
        right_frame = QFrame()
        right_frame.setObjectName("rightFrame")
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(0, 0, 0, 0)
        
        # Player Content Stack (Placeholder vs Webview)
        # 1: Placeholder
        self.player_content_stack = QStackedWidget()
        self.placeholder = QLabel("음악을 선택해주세요")
        self.placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.placeholder.setStyleSheet("color: #888; font-size: 16px;")
        self.player_content_stack.addWidget(self.placeholder)
        
        # 2: Now Playing View (앨범 커버 및 정보)
        self.now_playing_widget = MeshGradientBackground()
        np_layout = QVBoxLayout(self.now_playing_widget)
        np_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        np_layout.setSpacing(20)
        np_layout.addStretch(1)
        
        # 앨범 커버
        self.big_cover_label = QLabel()
        self.big_cover_label.setFixedSize(250, 250)
        self.big_cover_label.setStyleSheet("background-color: #222; border-radius: 12px;")
        self.big_cover_label.setScaledContents(True)
        self.big_cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        np_layout.addWidget(self.big_cover_label, 0, Qt.AlignmentFlag.AlignCenter)
        
        # 정보
        info_layout = QVBoxLayout()
        info_layout.setSpacing(8)
        self.np_title = MarqueeLabel("재생 중인 곡 없음", font_size=24, color="#ffffff")
        
        self.np_artist = MarqueeLabel("-", font_size=18, color="#aaaaaa")
        
        info_layout.addWidget(self.np_title)
        info_layout.addWidget(self.np_artist)
        np_layout.addLayout(info_layout)
        np_layout.addStretch(1)
        
        self.setup_webview()
        # WebView는 숨김 (오디오만 재생) - 일부 시스템에서 0x0은 렌더링 중지로 오디오 끊길 수 있음
        self.webview.setFixedSize(1, 1)
        np_layout.addWidget(self.webview)
        
        self.player_content_stack.addWidget(self.now_playing_widget)
        
        right_layout.addWidget(self.player_content_stack, 1)
        
        # Player Bar (Bottom)
        self.player_bar = PlayerControlBar()
        self.player_bar.prev_clicked.connect(lambda: self.navigate_song(-1))
        self.player_bar.next_clicked.connect(lambda: self.navigate_song(1))
        
        # Play 버튼 싱크
        self.player_bar.play_btn.clicked.connect(self.sync_play_pause)
        
        # 슬라이더 연결
        self.player_bar.slider_pressed.connect(self.on_slider_pressed)
        self.player_bar.slider_released.connect(self.on_slider_released)
        self.player_bar.slider_moved.connect(self.on_slider_moved)
        
        right_layout.addWidget(self.player_bar, 0)
        
        main_layout.addWidget(right_frame, 5)

        
        self.apply_stylesheet()
        
        # 라이브러리 추가 시그널 연결
        self.home_view.request_add_to_library.connect(self.open_add_to_library_dialog)
        self.search_view.request_add_to_library.connect(self.open_add_to_library_dialog)

        # 재생 연결
        # 재생 연결
        self.home_view.music_list.itemClicked.connect(self.on_item_clicked)
        self.search_view.result_list.itemClicked.connect(self.on_item_clicked)
        self.library_view.detail_view.songs_list.itemClicked.connect(self.on_item_clicked)
        # 라이브러리 폴더 재진입 시 선택 상태 복구 연결
        self.library_view.lib_list.itemClicked.connect(self.on_library_opened)
        # 라이브러리 순서 변경(드래그앤드롭) 시 재생 목록 동기화
        self.library_view.detail_view.songs_list.model().rowsMoved.connect(self.update_playlist_snapshot)
        
        # 설정 불러오기
        self.load_settings()
        
        # 고화질 커버 로더
        self.cover_loader = ImageLoader()
        self.cover_loader.image_loaded.connect(self.on_now_playing_cover_loaded)
        self.cover_loader.start()
        
    def update_playlist_snapshot(self, parent=None, start=0, end=0, dest=None, row=0):
        # 인자는 무시하고 현재 active_list_widget 상태를 다시 읽어서 동기화
        # (active_list_widget이 현재 변경된 그 리스트여야 함)
        target_list = getattr(self, 'active_list_widget', None)
        # 순서가 바뀐 리스트가 현재 재생 중인 리스트(active_list_widget)와 같은지 확인
        # (라이브러리 뷰의 리스트여야 함)
        if target_list != self.library_view.detail_view.songs_list:
            return
            
        if not target_list or sip.isdeleted(target_list):
            return

        new_playlist = []
        new_index = -1
        
        # 현재 재생 중인 곡 정보
        cur_title = getattr(self, 'current_play_title', None)
        cur_artist = getattr(self, 'current_play_artist', None)
        
        count = target_list.count()
        for i in range(count):
            it = target_list.item(i)
            wid = target_list.itemWidget(it)
            if wid and hasattr(wid, 'title_label'):
                t = wid.title_label.full_text
                a = wid.artist_label.full_text
                new_playlist.append({'title': t, 'artist': a})
                
                # UUID로 비교 (정확함)
                if hasattr(wid, 'song_id') and hasattr(self, 'current_playing_uuid'):
                    if wid.song_id == self.current_playing_uuid:
                        new_index = i
                elif cur_title and cur_artist and t == cur_title and a == cur_artist:
                    # Fallback
                    new_index = i
        
        self.current_playlist = new_playlist
        if new_index != -1:
            self.current_song_index = new_index
            # UI 선택 대신 시각적 효과만 동기화
            # (드래그 중 Selection 뺏기는 문제 방지)
            self.sync_playing_visuals()

    def sync_playing_visuals(self):
        target_lists = []
        if hasattr(self, 'home_view'): target_lists.append(self.home_view.music_list)
        if hasattr(self, 'search_view'): target_lists.append(self.search_view.result_list)
        if hasattr(self, 'library_view'): target_lists.append(self.library_view.detail_view.songs_list)
        
        cur_uuid = getattr(self, 'current_playing_uuid', None)
        
        for lst in target_lists:
            # 리스트가 보여지고 있거나 존재하는 경우
            try:
                count = lst.count()
                for i in range(count):
                    it = lst.item(i)
                    wid = lst.itemWidget(it)
                    if wid and hasattr(wid, 'set_playing'):
                        is_curr = (hasattr(wid, 'song_id') and wid.song_id == cur_uuid)
                        # 현재 상태와 다를 때만 호출 (성능 최적화)
                        if wid.is_playing != is_curr:
                           wid.set_playing(is_curr)
            except: pass

    def on_library_opened(self, item):
        # 라이브러리 내부 목록 로딩 시간 대기 후 선택 복구
        QTimer.singleShot(100, self.restore_library_selection)

    def restore_library_selection(self):
        # 현재 보고 있는 라이브러리가 재생 중인 라이브러리인지 확인
        if hasattr(self.library_view.detail_view, 'current_data'):
            current_data = self.library_view.detail_view.current_data
            if current_data and getattr(self, 'playing_lib_id', None) == current_data.get('id'):
                idx = getattr(self, 'current_song_index', -1)
                if idx >= 0 and idx < self.library_view.detail_view.songs_list.count():
                    self.library_view.detail_view.songs_list.setCurrentRow(idx)

    def on_item_clicked(self, item):
        # 더보기 버튼 처리
        if item.data(Qt.ItemDataRole.UserRole) == "more_btn":
            if self.stack.currentWidget() == self.search_view:
                 wid = self.search_view.result_list.itemWidget(item)
                 if isinstance(wid, QLabel):
                     wid.setText("불러오는 중...")
                 elif wid and hasattr(wid, 'findChild'): # 혹시 컨테이너 안에 있다면
                     lbl = wid.findChild(QLabel)
                     if lbl: lbl.setText("불러오는 중...")
                 
                 self.search_view.load_data()
            return

        list_widget = item.listWidget()
        self.active_list_widget = list_widget # 현재 재생 중인 리스트 기억
        self.current_song_index = list_widget.row(item) # 현재 재생 중인 인덱스 기억
        
        # UUID 저장
        wid = list_widget.itemWidget(item)
        if wid and hasattr(wid, 'song_id'):
            self.current_playing_uuid = wid.song_id
            
        self.sync_playing_visuals() # 시각적 효과 동기화
        
        # 현재 재생 목록 스냅샷 저장 (다른 라이브러리로 이동해도 유지)
        self.current_playlist = []
        count = list_widget.count()
        for i in range(count):
            it = list_widget.item(i)
            wid = list_widget.itemWidget(it)
            if wid and hasattr(wid, 'title_label'):
                self.current_playlist.append({
                    'title': wid.title_label.full_text,
                    'artist': wid.artist_label.full_text,
                    'song_id': getattr(wid, 'song_id', None)
                })
        
        # 라이브러리 ID 저장 (선택 상태 복구용)
        if hasattr(self, 'library_view') and list_widget == self.library_view.detail_view.songs_list:
            data = self.library_view.detail_view.current_data
            if data:
                self.playing_lib_id = data.get('id')
        else:
            self.playing_lib_id = None # 인기차트/검색 등은 ID 없음 (항상 동기화 가능 or 불가능)
        
        # 현재 선택된 아이템의 Widget(MusicItemWidget) 가져오기
        widget = list_widget.itemWidget(item)
        if widget and hasattr(widget, 'title_label'):
             title = widget.title_label.full_text
             artist = widget.artist_label.full_text
             self.play_music(title, artist)
             # 플레이어 화면으로 전환
             if hasattr(self, 'player_content_stack'):
                 self.player_content_stack.setCurrentIndex(1)
                 
    def open_add_to_library_dialog(self, song_data):
        libraries = self.library_view.libraries
        dialog = AddToLibraryDialog(libraries, self)
        if dialog.exec():
            # 선택된 라이브러리에 곡 추가
            idx = dialog.selected_index
            if 0 <= idx < len(libraries):
                target_lib = libraries[idx]
                
                # 중복 체크
                for s in target_lib['songs']:
                    if s['title'] == song_data['title'] and s['artist'] == song_data['artist']:
                        QMessageBox.warning(self, "중복", "해당 곡은 이미 추가되었습니다.")
                        return

                target_lib['songs'].append(song_data)
                # 라이브러리 목록 갱신 및 저장
                self.library_view.refresh_list()
                self.library_view.save_library(idx)
                self.library_view.update_detail_view(idx)
                
    def get_current_list_widget(self):
        # 1. 기억된 리스트가 있으면 우선 반환 (다른 탭으로 가도 재생 목록 유지)
        active_list = getattr(self, 'active_list_widget', None)
        if active_list:
            if not sip.isdeleted(active_list):
                return active_list
            else:
                self.active_list_widget = None
        
        # 2. 기억된 리스트가 없으면 현재 보이는 화면 기준 (최초 실행 등)
        current_widget = self.stack.currentWidget()
        if current_widget == self.home_view:
            return self.home_view.music_list
        elif current_widget == self.search_view:
            return self.search_view.result_list
        elif current_widget == self.library_view:
            if self.library_view.stack.currentWidget() == self.library_view.detail_view:
                return self.library_view.detail_view.songs_list
        return None

    def navigate_song(self, delta):
        if not hasattr(self, 'current_playlist') or not self.current_playlist:
            return

        count = len(self.current_playlist)
        if count == 0: return

        current = getattr(self, 'current_song_index', 0)
        
        if delta == 0:
            next_row = current
        elif delta < 0:
            if self.player_bar.shuffle_mode and self.song_history:
                next_row = self.song_history.pop()
            else:
                next_row = (current + delta) % count
        else:
            if self.player_bar.shuffle_mode:
                self.song_history.append(current)
                import random
                if count > 1:
                    next_row = current
                    while next_row == current:
                        next_row = random.randint(0, count - 1)
                else:
                    next_row = 0
            else:
                next_row = (current + delta) % count
            
        if 0 <= next_row < count:
            self.current_song_index = next_row
            
            # 재생
            song = self.current_playlist[next_row]
            
            # UUID 업데이트
            if 'song_id' in song:
                self.current_playing_uuid = song['song_id']
            
            self.play_music(song['title'], song['artist'])
            
            # UI 동기화 (Visual + Selection)
            self.sync_playing_visuals()
            self.sync_list_selection(next_row)

    def sync_list_selection(self, index):
        target_list = None
        
        # 라이브러리 모드일 경우 ID 비교
        if getattr(self, 'playing_lib_id', None):
             if self.stack.currentWidget() == self.library_view:
                 if self.library_view.stack.currentWidget() == self.library_view.detail_view:
                     current_data = getattr(self.library_view.detail_view, 'current_data', None)
                     if current_data and current_data.get('id') == self.playing_lib_id:
                         target_list = self.library_view.detail_view.songs_list
        else:
            # 라이브러리가 아닌 경우 (Home or Search)
            current_widget = self.stack.currentWidget()
            candidate_list = None
            
            if current_widget == self.home_view:
                candidate_list = self.home_view.music_list
            elif current_widget == self.search_view:
                candidate_list = self.search_view.result_list
            
            if candidate_list and candidate_list.count() > 0:
                # 현재 보고 있는 탭의 리스트라면 무조건 동기화 시도 (범위 체크만)
                target_list = candidate_list
            
            # Fallback: active_list_widget 참조
            if not target_list:
                active_list = getattr(self, 'active_list_widget', None)
                if active_list and not sip.isdeleted(active_list):
                     if hasattr(self, 'current_playlist') and active_list.count() == len(self.current_playlist):
                         target_list = active_list

        if target_list and index < target_list.count():
             target_list.setCurrentRow(index)
             target_list.scrollToItem(target_list.item(index))

    def setup_webview(self):
        self.webview = QWebEngineView()
        # 높이 설정 제거 (부모 레이아웃에서 0x0으로 설정함)
        self.profile = QWebEngineProfile("music_profile", self.webview)
        self.profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
        
        self.interceptor = ResourceOptimizer(self)
        self.profile.setUrlRequestInterceptor(self.interceptor)
        
        self.inject_scripts()
        
        self.page = QWebEnginePage(self.profile, self.webview)
        self.page.settings().setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
        self.webview.setPage(self.page)
        self.webview.setUrl(QUrl("about:blank"))
        
        self.adblock_timer = QTimer(self)
        self.adblock_timer.setInterval(1000)
        self.adblock_timer.timeout.connect(self.run_adblock)
        self.adblock_timer.start()
        
        self.ui_timer = QTimer(self)
        self.ui_timer.setInterval(1000)
        self.ui_timer.timeout.connect(self.enforce_ui_rules)
        self.ui_timer.start()
        
        self.next_song_timer = QTimer(self)
        self.next_song_timer.setInterval(1000)
        self.next_song_timer.timeout.connect(self.check_video_end)
        self.next_song_timer.start()
        
        self.progress_timer = QTimer(self)
        self.progress_timer.setInterval(1000)
        self.progress_timer.timeout.connect(self.update_progress)
        self.progress_timer.start()

    def inject_scripts(self):
        script_theme = QWebEngineScript()
        script_theme.setName("ForceDark")
        script_theme.setSourceCode("""
            (function() {
                try {
                    document.cookie = "PREF=f6=400; path=/; domain=.youtube.com";
                    var s = document.createElement('style');
                    s.textContent = 'html, body { background-color: #0f0f0f !important; color-scheme: dark !important; }';
                    (document.head || document.documentElement).appendChild(s);
                } catch(e) {}
            })();
        """)
        script_theme.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        script_theme.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        self.profile.scripts().insert(script_theme)
        
        script_lock = QWebEngineScript()
        script_lock.setName("AggressiveLock")
        script_lock.setSourceCode("""
            (function() {
                var style = document.createElement('style');
                style.id = 'aggressive-lock-css';
                style.textContent = `
                    ::-webkit-scrollbar { display: none !important; width: 0 !important; }
                    body { overflow-y: auto !important; -ms-overflow-style: none !important; scrollbar-width: none !important; }
                    #guide-button, ytd-masthead #center, ytd-masthead #end, #buttons, #search-icon-legacy, ytd-button-renderer, .ytd-masthead-layover-renderer { display: none !important; }
                    #secondary, #related, #guide, ytd-mini-guide-renderer, .ytp-chrome-top, ytd-merch-shelf-renderer, #description, #comments, #ytd-comments, ytd-video-secondary-info-renderer, ytd-rich-metadata-renderer { display: none !important; }
                    #subscribe-button, #actions, #menu, ytd-menu-renderer, .ytd-video-primary-info-renderer ytd-menu-renderer, #top-level-buttons-computed { display: none !important; }
                    #columns { max-width: 100% !important; margin: 0 !important; }
                    #primary { max-width: 100% !important; margin-left: 0 !important; padding-right: 0 !important; flex: 1 !important; }
                    #movie_player, .html5-video-player, video, #logo, ytd-topbar-logo-renderer, ytd-video-owner-renderer, #owner, #channel-name, ytd-video-owner-renderer a { pointer-events: none !important; cursor: default !important; text-decoration: none !important; }
                    .ytp-endscreen-content, .ytp-ce-element, .ytp-pause-overlay, .ytp-suggestion-set, .ytp-upnext, .ytp-show-tiles, .ytp-autonav-toggle-button { display: none !important; }
                `;
                document.head.appendChild(style);
            })();
        """)
        script_lock.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
        script_lock.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        self.profile.scripts().insert(script_lock)
        
        script_adblock = QWebEngineScript()
        script_adblock.setName("FastAdBlock")
        script_adblock.setSourceCode("""
            (function() {
                function clickSkip() {
                    var btns = document.querySelectorAll('.ytp-ad-skip-button, .ytp-ad-skip-button-modern, .videoAdUiSkipButton, .ytp-ad-overlay-close-button');
                    btns.forEach(b => { b.click(); });
                }
                
                function checkAdAndMute() {
                    var video = document.querySelector('video');
                    if(video) {
                        var ad = document.querySelector('.ad-showing, .ad-interrupting, .ytp-ad-player-overlay');
                        if(ad) {
                            video.muted = true;
                            video.volume = 0; // 강제 볼륨 0
                            video.playbackRate = 16.0;
                            if(Number.isFinite(video.duration)) video.currentTime = video.duration;
                            clickSkip();
                        }
                    }
                    clickSkip();
                }
                
                // 1. Ultra-fast Polling
                setInterval(checkAdAndMute, 50);
                
                // 2. Event Listeners for stricter reaction
                document.addEventListener('play', checkAdAndMute, true);
                document.addEventListener('timeupdate', checkAdAndMute, true);
                
                // 3. MutationObserver
                var observer = new MutationObserver((mutations) => {
                    checkAdAndMute();
                });
                observer.observe(document.body, { childList: true, subtree: true });
                
                // Handle popups periodically
                setInterval(() => {
                    var dialogs = document.querySelectorAll('ytd-popup-container, tp-yt-paper-dialog, .ytd-popup-container');
                    if (dialogs.length > 0) {
                         var buttons = document.querySelectorAll('yt-button-renderer button, .yt-spec-button-shape-next--call-to-action, #dismiss-button');
                         buttons.forEach(b => {
                             var txt = (b.innerText || "").trim().toLowerCase();
                             if (txt.includes("not now") || txt.includes("나중에") || txt.includes("닫기") || txt.includes("dismiss") || txt.includes("no thanks")) { b.click(); }
                         });
                    }
                  setInterval(() => {
                    var dialogs = document.querySelectorAll('yt-confirm-dialog-renderer, tp-yt-paper-dialog');
                    dialogs.forEach(d => {
                        if(d.style.display !== 'none') {
                             var btn = d.querySelector('#confirm-button, #call-to-action-button');
                             if(btn) btn.click();
                        }
                    });
                }, 1000);
            })();
        """)
        script_adblock.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        script_adblock.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        self.profile.scripts().insert(script_adblock)

        # 화질 저하 스크립트 (리소스 절약)
        script_quality = QWebEngineScript()
        script_quality.setName("QualityController")
        script_quality.setSourceCode("""
            (function() {
                function setLowQuality() {
                    var player = document.getElementById('movie_player');
                    if (player) {
                        if (typeof player.setPlaybackQualityRange === 'function') {
                            player.setPlaybackQualityRange('tiny'); 
                        }
                        if (typeof player.setPlaybackQuality === 'function') {
                            player.setPlaybackQuality('tiny');
                        }
                    }
                }
                setInterval(setLowQuality, 1000);
            })();
        """)
        script_quality.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        script_quality.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        self.profile.scripts().insert(script_quality)

        script_antibot = QWebEngineScript()
        script_antibot.setName("AntiBotRefresh")
        script_antibot.setSourceCode("""
            (function() {
                setInterval(() => {
                    var bodyText = document.body.innerText || "";
                    if (bodyText.includes("로그인하여 봇이 아님을 확인하세요") || bodyText.includes("Sign in to confirm you’re not a bot")) { window.location.reload(); }
                }, 500); 
            })();
        """)
        script_antibot.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentReady)
        script_antibot.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
        self.profile.scripts().insert(script_antibot)

    def enforce_ui_rules(self):
        js = """
        (function() {
            document.body.style.overflowY = 'auto';
            var header = document.querySelector('#masthead-container');
            if(header) header.style.display = 'block';
            var masthead = document.querySelector('ytd-masthead');
            if(masthead) masthead.style.display = 'block';
            var hideSels = ['#guide-button', 'ytd-masthead #center', 'ytd-masthead #end', '#buttons', '.ytp-chrome-top', '#secondary', '#related', '#description', '#comments', '#ytd-comments', 'ytd-video-secondary-info-renderer', '#subscribe-button', '#actions', '#menu', 'ytd-menu-renderer'];
            hideSels.forEach(s => { document.querySelectorAll(s).forEach(el => el.style.display = 'none'); });
            var primary = document.querySelector('#primary');
            if(primary) { primary.style.maxWidth = '100%'; primary.style.width = '100%'; primary.style.marginLeft = '0px'; }
        })();
        """
        self.page.runJavaScript(js)

    def run_adblock(self):
        js = """
        (function() {
            var video = document.querySelector('video');
            if (video) {
                var ad = document.querySelector('.ad-showing, .ad-interrupting, .ytp-ad-player-overlay');
                if (ad) {
                    video.muted = true; video.playbackRate = 16.0; 
                    if(isFinite(video.duration)) video.currentTime = video.duration;
                    var skipSels = ['.ytp-ad-skip-button', '.ytp-ad-skip-button-modern', '.ytp-ad-overlay-close-button', 'button[class*="skip"]'];
                    skipSels.forEach(s => { var el = document.querySelector(s); if(el && el.click) el.click(); });
                } else { video.muted = false; }
            }
        })();
        """
        self.page.runJavaScript(js)

    def check_video_end(self):
        js = """
        (function() {
            var v = document.querySelector('video');
            if(!v) return false;
            if (document.querySelector('.ad-showing, .ad-interrupting, .ytp-ad-player-overlay')) return false;
            return (v.ended || (v.duration > 1 && v.currentTime >= v.duration - 0.5));
        })();
        """
        self.page.runJavaScript(js, self.handle_video_end)

    def handle_video_end(self, ended):
        if ended is True:
            if getattr(self, 'processing_next_song', False): return
            if hasattr(self, 'last_load_time') and time.time() - self.last_load_time < 5: return
            
            mode = self.player_bar.repeat_mode
            list_widget = self.get_current_list_widget()
            if not list_widget: return
            
            # Mode 0: No Repeat (리스트 끝이면 정지)
            if mode == 0:
                current = list_widget.currentRow()
                if current >= list_widget.count() - 1:
                    # 마지막 곡 끝남 -> 정지
                    self.stop_playback()
                    return
                else:
                    self.processing_next_song = True
                    self.navigate_song(1)
            
            # Mode 1: Repeat All (기본)
            elif mode == 1:
                self.processing_next_song = True
                self.navigate_song(1)
                
            # Mode 2: Repeat Once
            elif mode == 2:
                self.processing_next_song = True
                # 반복 재성 시에도 UI 초기화 필요
                self.reset_ui()
                self.navigate_song(0)

    def stop_playback(self):
        self.page.runJavaScript("var v = document.querySelector('video'); if(v) v.pause();")
        self.player_bar.is_playing = False
        self.player_bar.set_btn_icon(self.player_bar.play_btn, "stop.png")

    def reset_ui(self):
        # 즉시 브라우저 초기화 (이전 곡 잔상 방지)
        self.webview.stop()
        self.webview.setUrl(QUrl("about:blank"))
        
        self.is_loading = True
        self.player_bar.is_playing = False
        self.player_bar.set_btn_icon(self.player_bar.play_btn, "stop.png")
        self.player_bar.slider.blockSignals(True)
        self.player_bar.slider.setValue(0)
        self.player_bar.slider.blockSignals(False)
        self.player_bar.time_curr_lbl.setText("0:00")
        self.player_bar.time_total_lbl.setText("0:00")

    def play_music(self, title, artist):
        self.current_play_title = title
        self.current_play_artist = artist
        
        self.reset_ui()
        
        if hasattr(self, 'np_title'):
            self.np_title.setText("로드 중...") 
            self.np_artist.setText("") # 텍스트만 지워서 공간 유지 (레이아웃 이동 방지)
            self.update_now_playing_cover()
        
        self.current_title_artist = f"{title} - {artist}"
        query = f"{title} {artist} official audio"
        
        # 0.25초 딜레이 후 검색 시작 (UI 초기화 확실히 적용된 후)
        QTimer.singleShot(250, lambda: self.start_search(query))
        
    def on_now_playing_cover_loaded(self, index, data, url):
        pixmap = QPixmap()
        pixmap.loadFromData(data)
        if not pixmap.isNull():
            self.big_cover_label.setPixmap(pixmap)

            # 배경 변경 (Blur & Crossfade)
            if isinstance(self.now_playing_widget, MeshGradientBackground):
                 self.now_playing_widget.set_image(pixmap)

    def update_now_playing_cover(self):
        # 1. active_list_widget 기반 URL 찾기
        target_list = getattr(self, 'active_list_widget', None)
        url = None
        
        if target_list and not sip.isdeleted(target_list) and target_list.count() > 0:
             idx = getattr(self, 'current_song_index', -1)
             if idx >= 0 and idx < target_list.count():
                 item = target_list.item(idx)
                 widget = target_list.itemWidget(item)
                 # MusicItemWidget은 song_data에 img_url을 가짐
                 if widget and hasattr(widget, 'song_data'):
                     url = widget.song_data.get('img_url')
        
        # 2. URL이 없으면 current_playlist에서 찾기 (fallback)
        if not url and hasattr(self, 'current_playlist') and self.current_playlist:
             idx = getattr(self, 'current_song_index', -1)
             if idx >= 0 and idx < len(self.current_playlist):
                 # playlist엔 img_url이 없을 수도 있음 (on_item_clicked 참조)
                 # on_item_clicked 수정해서 img_url도 저장하도록 해야 함
                 pass

        if url:
             # 고화질 변환 (Melon 썸네일 규칙 - 모든 resize 패턴 대응)
             hq_url = re.sub(r'/resize/\d+/', '/resize/500/', url)
             # iTunes 패턴 (예: .../100x100bb.jpg -> .../600x600bb.jpg)
             hq_url = re.sub(r'/\d+x\d+bb', '/600x600bb', hq_url)
             self.cover_loader.add_task(-1, hq_url)
        else:
             self.big_cover_label.setText("No Image")

    def start_search(self, query):
        self.searcher = YoutubeSearcher(query)
        self.searcher.finished.connect(self.on_youtube_found)
        self.searcher.start()

    def on_youtube_found(self, url):
        self.processing_next_song = False
        if url:
             self.last_load_time = time.time()
             self.webview.setUrl(QUrl(url))
             # 재생 상태는 on_progress_data에서 실제 감지 후 업데이트
             if hasattr(self, 'player_content_stack'):
                 self.player_content_stack.setCurrentIndex(1)
    
    def sync_play_pause(self):
        if self.player_bar.is_playing:
             self.page.runJavaScript("var v = document.querySelector('video'); if(v) v.play();")
        else:
             self.page.runJavaScript("var v = document.querySelector('video'); if(v) v.pause();")
             
    def update_progress(self):
        if not getattr(self, 'is_seeking', False):
             js = """
             (function() {
                 var v = document.querySelector('video');
                 var ad = document.querySelector('.ad-showing, .ad-interrupting, .ytp-ad-player-overlay');
                 var is_ad = !!ad;
                 if (is_ad && v) v.muted = true; // Double check mute
                 if(v) return [v.currentTime, v.duration, v.paused, is_ad];
                 return [0, 0, true, false];
             })();
             """
             self.page.runJavaScript(js, self.on_progress_data)
             
    def on_progress_data(self, data):
        if data and len(data) == 4:
            curr, total, paused, is_ad = data
            
            # 1. 광고면 모든 UI 업데이트 차단
            if is_ad: return

            # 2. 로딩 중 로직
            # play_music 호출 시 self.is_loading = True가 됨
            # 실제 재생이 시작(curr > 0.5 정도)되어야 로딩 해제 및 UI 업데이트 시작
            if getattr(self, 'is_loading', False):
                if curr > 0.1 and not paused:
                    self.is_loading = False
                    # 로딩 완료 -> 제목 복구 및 아티스트 표시
                    if hasattr(self, 'np_title') and hasattr(self, 'current_play_title'):
                        self.np_title.setText(self.current_play_title)
                    if hasattr(self, 'np_artist') and hasattr(self, 'current_play_artist'):
                        self.np_artist.setText(self.current_play_artist)
                        self.np_artist.setVisible(True)
                else:
                    # 로딩 중에는 UI 업데이트 건너뛰기 (0:00 유지)
                    return

            if curr is None: curr = 0
            if total is None: total = 0
            
            # Sync Play State
            is_playing_real = not paused
            if self.player_bar.is_playing != is_playing_real:
                self.player_bar.is_playing = is_playing_real
                if is_playing_real:
                    self.player_bar.set_btn_icon(self.player_bar.play_btn, "Playing.png")
                else:
                    self.player_bar.set_btn_icon(self.player_bar.play_btn, "stop.png")
            
            if total > 0:
                 if not getattr(self, 'is_seeking', False):
                     val = int((curr / total) * 100)
                     self.player_bar.slider.blockSignals(True)
                     self.player_bar.slider.setValue(val)
                     self.player_bar.slider.blockSignals(False)
                 
                 self.player_bar.time_curr_lbl.setText(self.format_time(curr))
                 self.player_bar.time_total_lbl.setText(self.format_time(total))

    def format_time(self, seconds):
        if not seconds: return "0:00"
        m = int(seconds // 60)
        s = int(seconds % 60)
        return f"{m}:{s:02d}"

    def on_slider_pressed(self):
        self.is_seeking = True
        
    def on_slider_released(self):
        val = self.player_bar.slider.value()
        js = f"""
        (function() {{
            var v = document.querySelector('video');
            if(v && v.duration) {{
                v.currentTime = (v.duration * {val}) / 100;
            }}
        }})();
        """
        self.page.runJavaScript(js)
        self.is_seeking = False
        
    def on_slider_moved(self, val):
        pass

    def switch_tab(self, index):
        self.stack.setCurrentIndex(index)
        
        if index == 2: # Library Tab
            if hasattr(self, 'library_view') and self.library_view.stack.currentWidget() == self.library_view.detail_view:
                self.library_view.detail_view.load_songs(keep_scroll=True)
                self.sync_playing_visuals()

    def apply_stylesheet(self):
        if os.path.exists('style.qss'):
            with open('style.qss', 'r', encoding='utf-8') as f:
                content = f.read()
                content += f"\n * {{ font-family: '{self.font_family}'; }}"
                self.setStyleSheet(content)
    def load_settings(self):
        settings_path = os.path.join(os.path.dirname(__file__), 'data', 'settings.json')
        if os.path.exists(settings_path):
            try:
                with open(settings_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.player_bar.set_repeat_mode(data.get('repeat', 0))
                    self.player_bar.set_shuffle_mode(data.get('shuffle', False))
            except: pass

    def save_settings(self):
        data_dir = os.path.join(os.path.dirname(__file__), 'data')
        if not os.path.exists(data_dir):
            os.makedirs(data_dir)
            
        settings_path = os.path.join(data_dir, 'settings.json')
        data = {
            'repeat': self.player_bar.repeat_mode,
            'shuffle': self.player_bar.shuffle_mode
        }
        try:
            with open(settings_path, 'w', encoding='utf-8') as f:
                json.dump(data, f)
        except: pass

    def closeEvent(self, event):
        self.save_settings()
        self.home_view.image_loader.stop()
        if hasattr(self, 'cover_loader'): self.cover_loader.stop()
        self.search_view.closeEvent(event)
        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    player = MusicPlayer()
    player.show()
    sys.exit(app.exec())

