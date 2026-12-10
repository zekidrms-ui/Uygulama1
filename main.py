# -*- coding: utf-8 -*-
import os
import json
import sqlite3
import sys
from datetime import datetime

from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.checkbox import CheckBox
from kivy.uix.popup import Popup
from kivy.core.window import Window
from kivy.utils import platform
from kivy.metrics import dp
from kivy.graphics import Color, RoundedRectangle, Rectangle, Line
from kivy.clock import Clock

# ============================================================
# VERİTABANI VE DOSYA SİSTEMİ
# ============================================================
if platform == 'android':
    try:
        from android.storage import app_storage_path
        DATA_DIR = os.path.join(app_storage_path(), 'zdtodo_data')
    except Exception:
        DATA_DIR = os.path.join(os.path.expanduser('~'), 'zdtodo_data')
else:
    DATA_DIR = os.path.join(os.path.expanduser('~'), '.zdtodo_data')

DB_PATH = os.path.join(DATA_DIR, 'yapilacaklar.db')
BACKUP_PATH = os.path.join(DATA_DIR, 'yedek')

def ensure_data_dir():
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    if not os.path.exists(BACKUP_PATH):
        os.makedirs(BACKUP_PATH)

def get_db():
    ensure_data_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS kategoriler (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ad TEXT UNIQUE NOT NULL,
        olusturma_tarihi TEXT DEFAULT (datetime('now','localtime')),
        siralama INTEGER DEFAULT 0
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS yapilacaklar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kategori_id INTEGER NOT NULL,
        metin TEXT NOT NULL,
        tamamlandi INTEGER DEFAULT 0,
        siralama INTEGER DEFAULT 0,
        olusturma_tarihi TEXT DEFAULT (datetime('now','localtime')),
        FOREIGN KEY (kategori_id) REFERENCES kategoriler(id) ON DELETE CASCADE
    )''')
    conn.commit()
    conn.close()

class VeriYoneticisi:
    @staticmethod
    def kategori_ekle(ad):
        conn = get_db()
        try:
            res = conn.execute("SELECT COALESCE(MAX(siralama)+1, 0) FROM kategoriler").fetchone()
            s = res[0]
            cursor = conn.execute("INSERT INTO kategoriler (ad, siralama) VALUES (?, ?)", (ad, s))
            new_id = cursor.lastrowid
            conn.commit()
            return new_id
        except sqlite3.IntegrityError:
            return None
        finally:
            conn.close()

    @staticmethod
    def kategorileri_getir():
        conn = get_db()
        rows = conn.execute("SELECT * FROM kategoriler ORDER BY siralama ASC").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def kategori_guncelle(kategori_id, yeni_ad):
        conn = get_db()
        conn.execute("UPDATE kategoriler SET ad=? WHERE id=?", (yeni_ad, kategori_id))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def kategori_sil(kategori_id):
        conn = get_db()
        conn.execute("DELETE FROM yapilacaklar WHERE kategori_id=?", (kategori_id,))
        conn.execute("DELETE FROM kategoriler WHERE id=?", (kategori_id,))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def kategori_siralama_guncelle(kategoriler_listesi):
        conn = get_db()
        for i, kat_id in enumerate(kategoriler_listesi):
            conn.execute("UPDATE kategoriler SET siralama=? WHERE id=?", (i, kat_id))
        conn.commit()
        conn.close()

    @staticmethod
    def yapilacak_ekle(kategori_id, metin):
        conn = get_db()
        res = conn.execute("SELECT COALESCE(MAX(siralama)+1, 0) FROM yapilacaklar WHERE kategori_id=?", (kategori_id,)).fetchone()
        s = res[0]
        conn.execute("INSERT INTO yapilacaklar (kategori_id, metin, siralama) VALUES (?, ?, ?)", (kategori_id, metin, s))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def yapilacaklari_getir(kategori_id=None):
        conn = get_db()
        query = """
            SELECT y.*, k.ad as kategori_ad 
            FROM yapilacaklar y 
            LEFT JOIN kategoriler k ON y.kategori_id = k.id
        """
        if kategori_id:
            rows = conn.execute(query + " WHERE y.kategori_id=? ORDER BY y.siralama ASC", (kategori_id,)).fetchall()
        else:
            rows = conn.execute(query + " ORDER BY y.siralama ASC").fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def yapilacak_guncelle(yapilacak_id, yeni_metin):
        conn = get_db()
        conn.execute("UPDATE yapilacaklar SET metin=? WHERE id=?", (yeni_metin, yapilacak_id))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def yapilacak_sil(yapilacak_id):
        conn = get_db()
        conn.execute("DELETE FROM yapilacaklar WHERE id=?", (yapilacak_id,))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def yapilacak_siralama_toplu_guncelle(yapilacaklar_id_listesi):
        conn = get_db()
        for i, y_id in enumerate(yapilacaklar_id_listesi):
            conn.execute("UPDATE yapilacaklar SET siralama=? WHERE id=?", (i, y_id))
        conn.commit()
        conn.close()

    @staticmethod
    def yapilacaklari_sil_kategori(kategori_id):
        conn = get_db()
        if kategori_id:
            conn.execute("DELETE FROM yapilacaklar WHERE kategori_id=?", (kategori_id,))
        else:
            conn.execute("DELETE FROM yapilacaklar")
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def tamamlananlari_sil(kategori_id):
        conn = get_db()
        if kategori_id:
            conn.execute("DELETE FROM yapilacaklar WHERE kategori_id=? AND tamamlandi=1", (kategori_id,))
        else:
            conn.execute("DELETE FROM yapilacaklar WHERE tamamlandi=1")
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def yapilacak_tamamlandi_toggled(yapilacak_id, durum):
        conn = get_db()
        conn.execute("UPDATE yapilacaklar SET tamamlandi=? WHERE id=?", (int(durum), yapilacak_id))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def yapilacak_siralama_degistir(id1, s1, id2, s2):
        conn = get_db()
        conn.execute("UPDATE yapilacaklar SET siralama=? WHERE id=?", (s2, id1))
        conn.execute("UPDATE yapilacaklar SET siralama=? WHERE id=?", (s1, id2))
        conn.commit()
        conn.close()
        return True

    @staticmethod
    def yedekle():
        zaman = datetime.now().strftime('%Y%m%d_%H%M%S')
        dosya_adi = 'yedek_{}.json'.format(zaman)
        conn = get_db()
        kat = conn.execute("SELECT * FROM kategoriler ORDER BY siralama").fetchall()
        yap = conn.execute("SELECT * FROM yapilacaklar ORDER BY kategori_id, siralama").fetchall()
        conn.close()
        veri = {
            'kategoriler': [dict(r) for r in kat],
            'yapilacaklar': [dict(r) for r in yap],
            'yedekleme_tarihi': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        yol = os.path.join(BACKUP_PATH, dosya_adi)
        with open(yol, 'w', encoding='utf-8') as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
        return yol

    @staticmethod
    def yedekten_geri_yukle(dosya_yolu):
        with open(dosya_yolu, 'r', encoding='utf-8') as f:
            veri = json.load(f)
        conn = get_db()
        c = conn.cursor()
        c.execute("DELETE FROM yapilacaklar")
        c.execute("DELETE FROM kategoriler")
        for kat in veri.get('kategoriler', []):
            c.execute("INSERT INTO kategoriler (id, ad, olusturma_tarihi, siralama) VALUES (?, ?, ?, ?)",
                      (kat['id'], kat['ad'], kat['olusturma_tarihi'], kat['siralama']))
        for yap in veri.get('yapilacaklar', []):
            c.execute("INSERT INTO yapilacaklar (id, kategori_id, metin, tamamlandi, siralama, olusturma_tarihi) VALUES (?, ?, ?, ?, ?, ?)",
                      (yap['id'], yap['kategori_id'], yap['metin'], yap['tamamlandi'], yap['siralama'], yap['olusturma_tarihi']))
        conn.commit()
        conn.close()
        return True

# ============================================================
# TEMA VE STİLLER
# ============================================================
class Tema:
    BG = [0.96, 0.97, 0.98, 1]
    HEADER_BG = [0.17, 0.24, 0.31, 1]
    CAT_COLORS = [
        [0.2, 0.6, 0.86, 1],  # Mavi
        [0.18, 0.8, 0.44, 1], # Yeşil
        [0.9, 0.49, 0.13, 1], # Turuncu
        [0.61, 0.35, 0.71, 1], # Mor
        [0.1, 0.74, 0.61, 1], # Turkuaz
        [0.91, 0.3, 0.24, 1], # Kırmızı
    ]
    TEXT_PRIMARY = [0.17, 0.24, 0.31, 1]
    TEXT_SECONDARY = [0.5, 0.55, 0.55, 1]
    WHITE = [1, 1, 1, 1]
    SELECTED_BORDER = [0.2, 0.6, 0.86, 1]
    DRAG_HIGHLIGHT = [1, 0.8, 0.2, 0.6] # Sürükleme vurgusu

# ============================================================
# ÖZEL BİLEŞENLER
# ============================================================
class RoundedButton(Button):
    def __init__(self, bgcolor=Tema.CAT_COLORS[0], **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_color = [0,0,0,0]
        self.bgcolor = bgcolor
        self.bind(pos=self.update_canvas, size=self.update_canvas)

    def update_canvas(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*self.bgcolor)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
            
            # Seçili kategoriyi daha belirgin yapmak için beyaz kalın çerçeve
            if self.is_active:
                Color(1, 1, 1, 1)
                Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(10)), width=dp(3))

class TaskItem(BoxLayout):
    def __init__(self, task_data, on_toggle, on_click, **kwargs):
        super().__init__(**kwargs)
        self.task_data = task_data
        self.on_toggle_callback = on_toggle
        self.on_click_callback = on_click
        self.orientation = 'horizontal'
        self.size_hint_y = None
        self.height = dp(65)
        self.padding = [dp(10), dp(5)]
        self.spacing = dp(10)
        self.selected = False
        self._is_dragging = False
        self._was_dragging = False
        
        # Checkbox
        self.cb = CheckBox(active=bool(task_data['tamamlandi']), size_hint_x=None, width=dp(40))
        self.cb.bind(active=self._on_checkbox_active)
        
        # İçerik Layout (Metin + Kategori Referansı)
        content_layout = BoxLayout(orientation='vertical', padding=[0, dp(5)])
        
        # Metin Butonu
        self.btn = Button(text=self._get_formatted_text(), background_normal='', background_color=[0,0,0,0], 
                         color=Tema.TEXT_PRIMARY, halign='left', valign='middle',
                         markup=True, size_hint_y=0.7)
        self.btn.bind(size=self.btn.setter('text_size'))
        self.btn.bind(on_release=lambda x: self.on_click_callback(self))
        
        # Kategori Referansı (Küçük yazı)
        kat_ad = task_data.get('kategori_ad', '')
        self.lbl_ref = Label(text=f"Kategori: {kat_ad}" if kat_ad else "", 
                            font_size='11sp', color=Tema.TEXT_SECONDARY,
                            halign='left', valign='top', size_hint_y=0.3)
        self.lbl_ref.bind(size=self.lbl_ref.setter('text_size'))
        
        content_layout.add_widget(self.btn)
        content_layout.add_widget(self.lbl_ref)
        
        if task_data['tamamlandi']:
            self.btn.color = Tema.TEXT_SECONDARY

        self.add_widget(self.cb)
        self.add_widget(content_layout)
        self.bind(pos=self._update_rect, size=self._update_rect)

    def _get_formatted_text(self):
        if self.task_data['tamamlandi']:
            return f"[s]{self.task_data['metin']}[/s]"
        return self.task_data['metin']

    def _on_checkbox_active(self, cb, value):
        self.task_data['tamamlandi'] = int(value)
        self.on_toggle_callback(self.task_data['id'], value)
        self.btn.text = self._get_formatted_text()
        self.btn.color = Tema.TEXT_SECONDARY if value else Tema.TEXT_PRIMARY
        self.on_click_callback(self)

    def _update_rect(self, *args):
        # Arka planı canvas.before'a alıyoruz ki metnin üzerine binmesin
        self.canvas.before.clear()
        with self.canvas.before:
            if self._is_dragging:
                Color(*Tema.DRAG_HIGHLIGHT)
            elif self.selected:
                Color(0.85, 0.92, 1, 1)
            else:
                Color(1, 1, 1, 1)
            RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(8)])
            
        # Seçim çerçevesini canvas.after'da tutabiliriz
        self.canvas.after.clear()
        with self.canvas.after:
            if self.selected or self._is_dragging:
                Color(*(Tema.DRAG_HIGHLIGHT[:3] + [1] if self._is_dragging else Tema.SELECTED_BORDER))
                Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(8)), width=dp(2))

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            touch.grab(self)
            self._drag_start_y = touch.y
            self._drag_start_x = touch.x
            self._is_dragging = False
            self._was_dragging = False
            return super().on_touch_down(touch)
        return False

    def on_touch_move(self, touch):
        if touch.grab_current is self:
            dy = touch.y - self._drag_start_y
            dx = abs(touch.x - getattr(self, '_drag_start_x', touch.x))
            # Sadece dikey hareket sürükleme sayılır, yatay olmasın
            if abs(dy) > dp(10) and dx < dp(30):
                if not self._is_dragging:
                    self._is_dragging = True
                    self._was_dragging = True
                    self._update_rect()
                
                parent = self.parent
                if parent:
                    idx = parent.children.index(self)
                    if touch.y > self.center_y + dp(25) and idx < len(parent.children) - 1:
                        parent.remove_widget(self)
                        parent.add_widget(self, index=idx + 1)
                    elif touch.y < self.center_y - dp(25) and idx > 0:
                        parent.remove_widget(self)
                        parent.add_widget(self, index=idx - 1)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            if self._is_dragging:
                self._is_dragging = False
                self._update_rect()
                app = App.get_running_app()
                if app and hasattr(app.root, 'yapilacak_reorder_kaydet'):
                    app.root.yapilacak_reorder_kaydet()
                return True
        return super().on_touch_up(touch)


class CategoryButton(RoundedButton):
    """
    Kategori butonu – yatay ScrollView içinde sürüklenebilir.
    Parmağı yatay olarak tutarak sürüklediğinizde komşu butonlarla yer değiştirir.
    Sürükleme bittiğinde sıralama veritabanına kaydedilir.
    """

    def __init__(self, kat_data, is_active=False, color_idx=0, **kwargs):
        self.kat_data = kat_data
        self.color_idx = color_idx
        # Kategori rengini belirle (Tümü için mavi, diğerleri için listeden)
        if kat_data.get('id') == 0:
            self.base_color = Tema.CAT_COLORS[0]
        else:
            self.base_color = Tema.CAT_COLORS[color_idx % len(Tema.CAT_COLORS)]
            
        self.is_active = is_active
        # Aktif değilse rengi daha belirgin yapalım
        bgcolor = self.base_color if is_active else [self.base_color[0], self.base_color[1], self.base_color[2], 0.5]
        super().__init__(bgcolor=bgcolor, **kwargs)
        self.text = kat_data['ad']
        self.color = [1, 1, 1, 1] if is_active else [1, 1, 1, 0.9] # Yazı hep beyaz/açık olsun
        self.font_size = '15sp'
        self.bold = True
        self.size_hint_y = None
        self.height = dp(45)
        self.size_hint_x = None
        self.width = dp(110) # Sabit genişlik daha düzenli durur
        # Sürükleme durumları
        self._is_dragging = False
        self._was_dragging = False  # Bir dokunma döngüsünde sürüklendi mi?
        self._drag_start_x = 0
        self._drag_start_y = 0
        self._last_touch_pos = None
        self._long_press_event = None
        self._scroll_event = None

    # ------------------------------------------------------------------
    # YARDIMCI METOTLAR
    # ------------------------------------------------------------------
    def _on_long_press_fired(self, dt):
        """Long-press geri çağrısı – sadece sürükleme yoksa tetiklenir."""
        if not self._is_dragging:
            app = App.get_running_app()
            if app and hasattr(app.root, 'kategori_menu_popup'):
                app.root.kategori_menu_popup(self.kat_data)

    def _do_drag_swap(self):
        """Parmak pozisyonuna göre komşu butonlarla yer değiştirir.
        Bu metot hem on_touch_move hem de _auto_scroll'dan çağrılır.
        """
        if not self._is_dragging:
            return
        parent = self.parent
        if parent is None or self._last_touch_pos is None:
            return

        # "Tümü" butonu (id=0) yer değiştirmesin
        if self.kat_data.get('id', 0) == 0:
            return

        idx = parent.children.index(self)
        # Dokunma noktasının yerel x pozisyonu
        local_x = self._last_touch_pos[0]
        threshold = dp(20)

        # Parmağımız widget'ın sol kenarından yeterince uzaklaştıysa → SOLA kaydır (görsel)
        # Kivy GridLayout: children sağdan sola, görsel SOLA = index ARTIR
        if local_x < self.x - threshold and idx < len(parent.children) - 1:
            target = parent.children[idx + 1]
            if hasattr(target, 'kat_data') and target.kat_data.get('id', 0) != 0:
                parent.remove_widget(self)
                parent.add_widget(self, index=idx + 1)

        # Parmağımız widget'ın sağ kenarından yeterince uzaklaştıysa → SAĞA kaydır
        elif local_x > self.x + self.width + threshold and idx > 0:
            target = parent.children[idx - 1]
            if hasattr(target, 'kat_data') and target.kat_data.get('id', 0) != 0:
                parent.remove_widget(self)
                parent.add_widget(self, index=idx - 1)

    def _auto_scroll(self, dt):
        """Kenarlara yaklaştığında otomatik kaydırma."""
        if not self._is_dragging or self._last_touch_pos is None:
            return

        # ScrollView'ı bul
        p = self.parent
        sv = None
        while p is not None:
            if isinstance(p, ScrollView):
                sv = p
                break
            p = p.parent
        if sv is None:
            return

        try:
            tx, _ = self.to_window(*self._last_touch_pos)
            sv_left, _ = sv.to_window(0, 0)
            sv_right, _ = sv.to_window(sv.width, 0)
            speed = 0.04

            if tx < sv_left + dp(40):
                sv.scroll_x = max(0, sv.scroll_x - speed)
            elif tx > sv_right - dp(40):
                sv.scroll_x = min(1, sv.scroll_x + speed)

            self._do_drag_swap()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # DOKUNMA OLAYLARI
    # ------------------------------------------------------------------
    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)

        touch.grab(self)
        self._drag_start_x = touch.x
        self._drag_start_y = touch.y
        self._is_dragging = False
        self._was_dragging = False
        self._long_press_event = Clock.schedule_once(self._on_long_press_fired, 0.6)

        # Normal buton davranışını da tetikle (on_press vs)
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_move(touch)

        self._last_touch_pos = touch.pos

        # Yatay mesafe yeterliyse sürükleme moduna geç
        dx = touch.x - self._drag_start_x
        if abs(dx) > dp(10):
            # Long-press'i iptal et
            if self._long_press_event is not None:
                Clock.unschedule(self._long_press_event)
                self._long_press_event = None

            if not self._is_dragging:
                self._is_dragging = True
                self._was_dragging = True
                self.opacity = 0.85
                # Otomatik kaydırma başlat
                self._scroll_event = Clock.schedule_interval(self._auto_scroll, 0.04)

            # Yer değiştirme dene
            self._do_drag_swap()

        # Sürükleme modunda değilken bile True döndür ki ScrollView'ı engellemesin
        # ama sürükleme modundaysak da ScrollView'ın x kaydırmasını engelle
        if self._is_dragging:
            return True
        # Sürükleme başlamadıysa ScrollView'ın kendi kaydırmasına izin ver
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is not self:
            return super().on_touch_up(touch)

        touch.ungrab(self)

        # Long-press zamanlayıcısını iptal et
        if self._long_press_event is not None:
            Clock.unschedule(self._long_press_event)
            self._long_press_event = None

        # Otomatik kaydırma zamanlayıcısını iptal et
        if self._scroll_event is not None:
            Clock.unschedule(self._scroll_event)
            self._scroll_event = None

        if self._is_dragging:
            self._is_dragging = False
            self.opacity = 1.0
            # Sürükleme bitti → yeni sıralamayı kaydet
            app = App.get_running_app()
            if app and hasattr(app.root, 'kategori_reorder_kaydet'):
                app.root.kategori_reorder_kaydet()
            # Bu butonun sonraki on_release'ı atlanacak
            if app and hasattr(app.root, '_dragged_btn'):
                app.root._dragged_btn = self
            return True

        # Sürükleme yoksa normal davranış
        self._last_touch_pos = None
        return super().on_touch_up(touch)


# ============================================================
# ANA EKRAN
# ============================================================
class MainScreen(BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.orientation = 'vertical'
        self.su_anki_kategori_id = None
        self.secili_task_widget = None
        self._exit_long_press_event = None
        
        # Header
        self.header = BoxLayout(size_hint_y=None, height=dp(65), padding=dp(10))
        self.lbl_baslik = Label(text='ZD TO DO', font_size='22sp', color=(0, 0, 1, 1), bold=True, halign='center')
        self.lbl_baslik.bind(size=self.lbl_baslik.setter('text_size'))
        
        btn_ayarlar = Button(text='Ayarlar', size_hint_x=None, width=dp(90), bold=True)
        btn_ayarlar.bind(on_release=self.ayarlar_popup)

        btn_exit = Button(text='Exit', size_hint_x=None, width=dp(90), bold=True, background_color=[0.9, 0.3, 0.2, 1])
        btn_exit.bind(on_release=self.cikis_yap)
        btn_exit.bind(on_press=self._on_exit_press)
        btn_exit.bind(on_touch_up=self._on_exit_touch_up)
        
        self.header.add_widget(btn_exit)
        self.header.add_widget(self.lbl_baslik)
        self.header.add_widget(btn_ayarlar)
        self.add_widget(self.header)

        # Inputs
        input_area = BoxLayout(orientation='vertical', size_hint_y=None, height=dp(120), padding=dp(10), spacing=dp(8))
        kat_input = BoxLayout(spacing=dp(5))
        self.ent_kat = TextInput(hint_text='Kategori adı...', multiline=False, font_size='16sp')
        btn_kat_ekle = Button(text='+', size_hint_x=None, width=dp(60), bold=True, font_size='24sp')
        btn_kat_ekle.bind(on_release=self.kategori_ekle)
        kat_input.add_widget(self.ent_kat)
        kat_input.add_widget(btn_kat_ekle)
        
        yap_input = BoxLayout(spacing=dp(5))
        self.ent_yap = TextInput(hint_text='Yapılacak yazın...', multiline=False, font_size='16sp')
        btn_yap_ekle = Button(text='+', size_hint_x=None, width=dp(60), bold=True, font_size='24sp')
        btn_yap_ekle.bind(on_release=self.yapilacak_ekle)
        yap_input.add_widget(self.ent_yap)
        yap_input.add_widget(btn_yap_ekle)
        
        input_area.add_widget(kat_input)
        input_area.add_widget(yap_input)
        self.add_widget(input_area)

        # Kategori Listesi (yatay kaydırılabilir)
        self.kat_scroll = ScrollView(size_hint_y=None, height=dp(75), do_scroll_x=True, do_scroll_y=False)
        self.kat_layout = GridLayout(rows=1, spacing=dp(10), padding=dp(10), size_hint_x=None)
        self.kat_layout.bind(minimum_width=self.kat_layout.setter('width'))
        self.kat_scroll.add_widget(self.kat_layout)
        self.add_widget(self.kat_scroll)

        # Görev Listesi
        self.yap_scroll = ScrollView()
        self.yap_layout = GridLayout(cols=1, spacing=dp(10), padding=dp(10), size_hint_y=None)
        self.yap_layout.bind(minimum_height=self.yap_layout.setter('height'))
        self.yap_scroll.add_widget(self.yap_layout)
        self.add_widget(self.yap_scroll)

        # Alt Kontroller
        self.control_area = BoxLayout(size_hint_y=None, height=dp(60), orientation='horizontal', padding=dp(5), spacing=dp(5))
        self.control_area.bind(pos=self._update_control_bg, size=self._update_control_bg)

        self.btn_duz = Button(text='Düzenle', bold=True, font_size='13sp')
        self.btn_duz.bind(on_release=self.yapilacak_duzenle)
        
        self.btn_sil = Button(text='Sil', bold=True, font_size='13sp')
        self.btn_sil.bind(on_release=self.yapilacak_sil)
        
        self.btn_sil_tamam = Button(text='Bitenleri Sil', bold=True, background_color=[0.2, 0.6, 0.8, 1], font_size='13sp')
        self.btn_sil_tamam.bind(on_release=self.tamamlananlari_sil_onay)
        
        self.btn_sil_tumu = Button(text='Tümünü Sil', bold=True, background_color=[0.9, 0.3, 0.2, 1], font_size='13sp')
        self.btn_sil_tumu.bind(on_release=self.yapilacaklari_sil_onay)
        
        self.control_area.add_widget(self.btn_duz)
        self.control_area.add_widget(self.btn_sil)
        self.control_area.add_widget(self.btn_sil_tamam)
        self.control_area.add_widget(self.btn_sil_tumu)
        self.add_widget(self.control_area)

        self.bind(pos=self._update_bg, size=self._update_bg)
        self.kategorileri_yukle()
        self.yapilacaklari_yukle()

    def _on_exit_press(self, *args):
        self._exit_is_long = False
        self._exit_long_press_event = Clock.schedule_once(self._zdmenuye_gec, 1.0)

    def _on_exit_touch_up(self, *args):
        if hasattr(self, '_exit_long_press_event') and self._exit_long_press_event and not self._exit_long_press_event.is_triggered:
            Clock.unschedule(self._exit_long_press_event)
            self._exit_long_press_event = None

    def _zdmenuye_gec(self, *args):
        self._exit_is_long = True
        self._exit_long_press_event = None
        script_path = '/storage/emulated/0/ZDdrive/ZDMenu/ZDmenu.py'
        try:
            abs_path = os.path.abspath(script_path)
            script_dir = os.path.dirname(abs_path)
            os.chdir(script_dir)
            if script_dir not in sys.path:
                sys.path.insert(0, script_dir)
            Window.clear()
            self.clear_widgets()
            with open(abs_path, "r", encoding="utf-8") as f:
                code = f.read()
            exec(code, globals())
        except SystemExit:
            pass
        except Exception as e:
            print(f"Hata: {e}")

    def _update_bg(self, *args):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(*Tema.BG)
            Rectangle(pos=self.pos, size=self.size)
        self.header.canvas.before.clear()
        with self.header.canvas.before:
            Color(*Tema.HEADER_BG)
            Rectangle(pos=self.header.pos, size=self.header.size)

    def _update_control_bg(self, instance, value):
        instance.canvas.before.clear()
        with instance.canvas.before:
            Color(0.9, 0.9, 0.9, 1)
            Rectangle(pos=instance.pos, size=instance.size)

    def kategorileri_yukle(self, *args):
        self.kat_layout.clear_widgets()
        self._dragged_btn = None  # Son sürüklenen butonu takip et
        tumu_btn = CategoryButton({'id': 0, 'ad': 'Tümü'}, is_active=(self.su_anki_kategori_id is None))
        tumu_btn.width = dp(100)
        tumu_btn.size_hint_x = None
        tumu_btn.bind(on_release=lambda x: self.kategori_sec(0))
        self.kat_layout.add_widget(tumu_btn)

        kategoriler = VeriYoneticisi.kategorileri_getir()
        for i, kat in enumerate(kategoriler):
            btn = CategoryButton(kat, is_active=(self.su_anki_kategori_id == kat['id']), color_idx=i)
            btn.bind(on_release=lambda x, kid=kat['id']: self.kategori_sec(kid))
            self.kat_layout.add_widget(btn)

    def kategori_reorder_kaydet(self):
        """Sürükleme sonrası mevcut sırayı veritabanına kaydeder."""
        children = [c for c in self.kat_layout.children
                    if isinstance(c, CategoryButton) and c.kat_data.get('id', 0) != 0]
        # GridLayout children'ları sağdan sola olduğundan görsel soldan sağa sıralamak için x'e göre sırala
        sorted_children = sorted(children, key=lambda c: c.x)
        kat_id_listesi = [c.kat_data['id'] for c in sorted_children]
        VeriYoneticisi.kategori_siralama_guncelle(kat_id_listesi)

    def kategori_sec(self, kid):
        # Sürükleme sırasında hiçbir seçim yapma
        for child in self.kat_layout.children:
            if isinstance(child, CategoryButton) and child._is_dragging:
                return

        # Az önce sürüklenen butonun kendi on_release'ı tetiklenmişse atla
        if hasattr(self, '_dragged_btn') and self._dragged_btn is not None:
            dragged = self._dragged_btn
            self._dragged_btn = None
            # Buton hala çocuklar arasında mı ve bu kid ile mi eşleşiyor?
            for child in self.kat_layout.children:
                if child is dragged and child.kat_data.get('id', -1) == kid:
                    return

        self.su_anki_kategori_id = kid if kid != 0 else None
        if self.su_anki_kategori_id:
            kategoriler = VeriYoneticisi.kategorileri_getir()
            idx = next((i for i, k in enumerate(kategoriler) if k['id'] == self.su_anki_kategori_id), 0)
            Tema.SELECTED_BORDER = Tema.CAT_COLORS[idx % len(Tema.CAT_COLORS)]
        else:
            Tema.SELECTED_BORDER = Tema.CAT_COLORS[0]
        
        for child in self.kat_layout.children:
            if isinstance(child, CategoryButton):
                is_act = (self.su_anki_kategori_id == child.kat_data['id']) if child.kat_data['id'] != 0 else (self.su_anki_kategori_id is None)
                child.is_active = is_act
                child.bgcolor = child.base_color if is_act else [child.base_color[0], child.base_color[1], child.base_color[2], 0.5]
                child.color = [1, 1, 1, 1] if is_act else [1, 1, 1, 0.9]
                child.update_canvas()
        
        self.yapilacaklari_yukle()

    def kategori_ekle(self, *args):
        ad = self.ent_kat.text.strip()
        if ad:
            new_id = VeriYoneticisi.kategori_ekle(ad)
            if new_id:
                self.ent_kat.text = ''
                self.kategorileri_yukle()
                # Yeni eklenen kategoriyi otomatik seç
                self.kategori_sec(new_id)
            else:
                self.mesaj_popup("Hata", "Bu kategori zaten var!")

    def yapilacaklari_yukle(self, *args):
        self.yap_layout.clear_widgets()
        self.secili_task_widget = None
        yaplar = VeriYoneticisi.yapilacaklari_getir(self.su_anki_kategori_id)
        for yap in yaplar:
            item = TaskItem(yap, on_toggle=self.tamamlandi_degistir, on_click=self.task_sec)
            self.yap_layout.add_widget(item)

    def yapilacak_reorder_kaydet(self):
        children = [c for c in self.yap_layout.children if isinstance(c, TaskItem)]
        sorted_children = sorted(children, key=lambda x: x.y, reverse=True)
        y_id_listesi = [c.task_data['id'] for c in sorted_children]
        VeriYoneticisi.yapilacak_siralama_toplu_guncelle(y_id_listesi)

    def task_sec(self, widget):
        if widget._is_dragging or getattr(widget, '_was_dragging', False):
            if getattr(widget, '_was_dragging', False):
                widget._was_dragging = False
            return
        if self.secili_task_widget == widget:
            return
        if self.secili_task_widget:
            self.secili_task_widget.selected = False
            self.secili_task_widget._update_rect()
        self.secili_task_widget = widget
        widget.selected = True
        widget._update_rect()

    def tamamlandi_degistir(self, tid, val):
        VeriYoneticisi.yapilacak_tamamlandi_toggled(tid, val)

    def yapilacak_ekle(self, *args):
        metin = self.ent_yap.text.strip()
        if not metin:
            return
            
        # Eğer kategori seçili değilse (Tümü modundaysa)
        if not self.su_anki_kategori_id:
            kategoriler = VeriYoneticisi.kategorileri_getir()
            if kategoriler:
                # İlk kategoriyi seç ve ona ekle
                self.kategori_sec(kategoriler[0]['id'])
            else:
                self.mesaj_popup("Uyarı", "Lütfen önce bir kategori oluşturun!")
                return
                
        VeriYoneticisi.yapilacak_ekle(self.su_anki_kategori_id, metin)
        self.ent_yap.text = ''
        self.yapilacaklari_yukle()

    def yapilacak_duzenle(self, *args):
        if not self.secili_task_widget:
            self.mesaj_popup("Uyarı", "Lütfen önce bir görev seçin!")
            return
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        txt = TextInput(text=self.secili_task_widget.task_data['metin'], multiline=False, font_size='18sp')
        content.add_widget(txt)
        popup = Popup(title="Görevi Düzenle", content=content, size_hint=(0.9, 0.4))
        def save(*args):
            if txt.text.strip():
                VeriYoneticisi.yapilacak_guncelle(self.secili_task_widget.task_data['id'], txt.text.strip())
                self.yapilacaklari_yukle()
                popup.dismiss()
        btn_kaydet = Button(text="Kaydet", size_hint_y=None, height=dp(50), bold=True)
        btn_kaydet.bind(on_release=save)
        content.add_widget(btn_kaydet)
        popup.open()

    def yapilacak_sil(self, *args):
        if not self.secili_task_widget:
            self.mesaj_popup("Uyarı", "Lütfen önce bir görev seçin!")
            return
        VeriYoneticisi.yapilacak_sil(self.secili_task_widget.task_data['id'])
        self.yapilacaklari_yukle()

    def yapilacaklari_sil_onay(self, *args):
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        txt = "Bu kategorideki TÜM görevler silinecek. Emin misiniz?"
        if not self.su_anki_kategori_id:
            txt = "TÜM kategorilerdeki TÜM görevler silinecek. Emin misiniz?"
        content.add_widget(Label(text=txt, halign='center'))
        btn_layout = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(50))
        popup = Popup(title="Tümünü Sil Onayı", content=content, size_hint=(0.9, 0.4))
        def sil_hepsini(*args):
            VeriYoneticisi.yapilacaklari_sil_kategori(self.su_anki_kategori_id)
            self.yapilacaklari_yukle()
            popup.dismiss()
        btn_evet = Button(text="Evet, Sil", background_color=[0.9, 0.3, 0.2, 1], bold=True)
        btn_evet.bind(on_release=sil_hepsini)
        btn_hayir = Button(text="Hayır", bold=True)
        btn_hayir.bind(on_release=popup.dismiss)
        btn_layout.add_widget(btn_evet)
        btn_layout.add_widget(btn_hayir)
        content.add_widget(btn_layout)
        popup.open()

    def tamamlananlari_sil_onay(self, *args):
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        txt = "Tamamlanan görevler silinecek. Emin misiniz?"
        content.add_widget(Label(text=txt, halign='center'))
        btn_layout = BoxLayout(spacing=dp(10), size_hint_y=None, height=dp(50))
        popup = Popup(title="Tamamlananları Sil Onayı", content=content, size_hint=(0.9, 0.4))
        def sil_tamamlananlar(*args):
            VeriYoneticisi.tamamlananlari_sil(self.su_anki_kategori_id)
            self.yapilacaklari_yukle()
            popup.dismiss()
        btn_evet = Button(text="Evet, Sil", background_color=[0.2, 0.6, 0.8, 1], bold=True)
        btn_evet.bind(on_release=sil_tamamlananlar)
        btn_hayir = Button(text="Hayır", bold=True)
        btn_hayir.bind(on_release=popup.dismiss)
        btn_layout.add_widget(btn_evet)
        btn_layout.add_widget(btn_hayir)
        content.add_widget(btn_layout)
        popup.open()

    def kategori_menu_popup(self, kat_data):
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        popup = Popup(title=f"Kategori: {kat_data['ad']}", content=content, size_hint=(0.8, 0.4))
        def duzenle(*args):
            popup.dismiss()
            self.kategori_duzenle_popup(kat_data)
        def sil(*args):
            VeriYoneticisi.kategori_sil(kat_data['id'])
            if self.su_anki_kategori_id == kat_data['id']:
                self.su_anki_kategori_id = None
            self.kategorileri_yukle()
            self.yapilacaklari_yukle()
            popup.dismiss()
        btn_duz = Button(text="Düzenle", bold=True)
        btn_duz.bind(on_release=duzenle)
        btn_sil = Button(text="Sil", background_color=[0.9, 0.3, 0.2, 1], bold=True)
        btn_sil.bind(on_release=sil)
        content.add_widget(btn_duz)
        content.add_widget(btn_sil)
        popup.open()

    def kategori_duzenle_popup(self, kat_data):
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        txt = TextInput(text=kat_data['ad'], multiline=False, font_size='18sp')
        content.add_widget(txt)
        popup = Popup(title="Kategori Düzenle", content=content, size_hint=(0.9, 0.4))
        def save(*args):
            if txt.text.strip():
                VeriYoneticisi.kategori_guncelle(kat_data['id'], txt.text.strip())
                self.kategorileri_yukle()
                popup.dismiss()
        btn_kaydet = Button(text="Kaydet", size_hint_y=None, height=dp(50), bold=True)
        btn_kaydet.bind(on_release=save)
        content.add_widget(btn_kaydet)
        popup.open()

    def ayarlar_popup(self, *args):
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        popup = Popup(title="Ayarlar", content=content, size_hint=(0.8, 0.6))
        def yedekle(*args):
            yol = VeriYoneticisi.yedekle()
            self.mesaj_popup("Başarılı", f"Yedek alındı:\n{os.path.basename(yol)}")
        def geri_yukle(*args):
            dosyalar = sorted([f for f in os.listdir(BACKUP_PATH) if f.endswith('.json')], reverse=True)
            if not dosyalar:
                self.mesaj_popup("Hata", "Yedek bulunamadı!")
                return
            son = os.path.join(BACKUP_PATH, dosyalar[0])
            VeriYoneticisi.yedekten_geri_yukle(son)
            self.kategorileri_yukle()
            self.yapilacaklari_yukle()
            self.mesaj_popup("Başarılı", "En son yedek geri yüklendi.")
            popup.dismiss()
        btn_yedek = Button(text="Yedek Al (JSON)", bold=True)
        btn_yedek.bind(on_release=yedekle)
        btn_geri = Button(text="Yedekten Geri Yükle", bold=True)
        btn_geri.bind(on_release=geri_yukle)
        content.add_widget(btn_yedek)
        content.add_widget(btn_geri)
        popup.open()

    def mesaj_popup(self, baslik, metin):
        content = BoxLayout(orientation='vertical', padding=dp(10), spacing=dp(10))
        content.add_widget(Label(text=metin, halign='center'))
        popup = Popup(title=baslik, content=content, size_hint=(0.8, 0.3))
        btn = Button(text="Tamam", size_hint_y=None, height=dp(50))
        btn.bind(on_release=popup.dismiss)
        content.add_widget(btn)
        popup.open()

    def cikis_yap(self, *args):
        if hasattr(self, '_exit_is_long') and self._exit_is_long:
            return
        App.get_running_app().stop()


class ZDTodoApp(App):
    def build(self):
        try:
            init_db()
            return MainScreen()
        except Exception:
            import traceback
            hata = traceback.format_exc()
            return TextInput(text=hata, readonly=True, font_size=dp(12))

if __name__ == '__main__':
    ZDTodoApp().run()
