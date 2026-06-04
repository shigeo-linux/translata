import os
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk

from config import Config
from api_client import APIClient
from pdf_extractor import extract_text, split_chunks
from ocr_extractor import is_sparse, ocr_pdf
from translation_exporter import save_as_pdf
from ui.settings_dialog import SettingsDialog

STYLE_PATH = os.path.join(os.path.dirname(__file__), 'style.css')

TRANSLATE_SYSTEM = """You are a professional German-to-English translator.

Translate the provided German text into clear, natural English.

Rules:
- Translate every word — do not skip, summarise, or add commentary
- Preserve the original paragraph structure and line breaks
- Preserve headings, captions, footnotes, and all formatting
- If the text starts or ends mid-sentence, translate it as received
- Output only the English translation — nothing else"""


def _load_css():
    provider = Gtk.CssProvider()
    try:
        provider.load_from_path(STYLE_PATH)
    except Exception:
        pass
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


class MainWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title='Translata')
        self.set_default_size(780, 620)
        self.set_position(Gtk.WindowPosition.CENTER)
        _load_css()

        self.config = Config()
        self.api = APIClient(self.config)
        self._filepath = None
        self._page_count = 0
        self._full_text = ''
        self._chunks = []
        self._translated_chunks = []
        self._busy = False

        self._build_ui()

    def _build_ui(self):
        header = Gtk.HeaderBar()
        header.set_show_close_button(True)
        header.set_title('Translata')
        self.set_titlebar(header)

        open_btn = Gtk.Button(label='Open PDF')
        open_btn.get_style_context().add_class('action-btn')
        open_btn.connect('clicked', self._on_open)
        header.pack_start(open_btn)

        settings_btn = Gtk.Button()
        settings_btn.set_image(Gtk.Image.new_from_icon_name(
            'preferences-system-symbolic', Gtk.IconSize.BUTTON))
        settings_btn.set_tooltip_text('Settings')
        settings_btn.connect('clicked', self._on_settings)
        header.pack_end(settings_btn)

        main = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add(main)

        # OCR warning bar
        self._ocr_warning = Gtk.InfoBar()
        self._ocr_warning.set_message_type(Gtk.MessageType.WARNING)
        self._ocr_warning.get_content_area().pack_start(
            Gtk.Label(label='This PDF appears to be a scanned image with little or no selectable text.'),
            True, True, 0
        )
        self._ocr_warning.add_button('Run OCR', 1)
        self._ocr_warning.add_button('Dismiss', 2)
        self._ocr_warning.connect('response', self._on_ocr_response)
        self._ocr_warning.set_no_show_all(True)
        main.pack_start(self._ocr_warning, False, False, 0)

        # API key warning bar
        self._api_warning = Gtk.InfoBar()
        self._api_warning.set_message_type(Gtk.MessageType.WARNING)
        self._api_warning.get_content_area().pack_start(
            Gtk.Label(label='No API key set. Open Settings (⚙) to add your OpenRouter API key.'),
            True, True, 0
        )
        self._api_warning.add_button('Open Settings', 1)
        self._api_warning.connect('response', lambda bar, r: self._on_settings(None) if r == 1 else None)
        self._api_warning.set_no_show_all(True)
        main.pack_start(self._api_warning, False, False, 0)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        content.set_border_width(20)
        main.pack_start(content, True, True, 0)

        # File area
        file_area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        file_area.get_style_context().add_class('file-area')

        file_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        icon = Gtk.Image.new_from_icon_name('application-pdf', Gtk.IconSize.LARGE_TOOLBAR)
        file_top.pack_start(icon, False, False, 0)

        file_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self._file_name_label = Gtk.Label(label='No file selected', xalign=0)
        self._file_name_label.get_style_context().add_class('file-name')
        self._file_meta_label = Gtk.Label(label='Open a German PDF to get started', xalign=0)
        self._file_meta_label.get_style_context().add_class('file-meta')
        file_info.pack_start(self._file_name_label, False, False, 0)
        file_info.pack_start(self._file_meta_label, False, False, 0)
        file_top.pack_start(file_info, True, True, 0)

        file_area.pack_start(file_top, False, False, 0)
        content.pack_start(file_area, False, False, 0)

        # Translate button row
        gen_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self._gen_btn = Gtk.Button(label='Translate to English')
        self._gen_btn.get_style_context().add_class('action-btn')
        self._gen_btn.connect('clicked', self._on_translate)
        self._gen_btn.set_sensitive(False)
        gen_row.pack_start(self._gen_btn, False, False, 0)

        self._spinner = Gtk.Spinner()
        gen_row.pack_start(self._spinner, False, False, 0)

        self._progress_label = Gtk.Label(label='', xalign=0)
        self._progress_label.get_style_context().add_class('file-meta')
        gen_row.pack_start(self._progress_label, False, False, 0)

        content.pack_start(gen_row, False, False, 0)

        # Translation output area
        output_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        output_header.pack_start(Gtk.Label(label='Translation', xalign=0), True, True, 0)

        self._copy_btn = Gtk.Button(label='Copy')
        self._copy_btn.get_style_context().add_class('secondary-btn')
        self._copy_btn.connect('clicked', self._on_copy)
        self._copy_btn.set_sensitive(False)
        output_header.pack_end(self._copy_btn, False, False, 0)

        self._save_txt_btn = Gtk.Button(label='Save as TXT')
        self._save_txt_btn.get_style_context().add_class('secondary-btn')
        self._save_txt_btn.connect('clicked', self._on_save_txt)
        self._save_txt_btn.set_sensitive(False)
        output_header.pack_end(self._save_txt_btn, False, False, 0)

        self._save_pdf_btn = Gtk.Button(label='Save as PDF')
        self._save_pdf_btn.get_style_context().add_class('secondary-btn')
        self._save_pdf_btn.connect('clicked', self._on_save_pdf)
        self._save_pdf_btn.set_sensitive(False)
        output_header.pack_end(self._save_pdf_btn, False, False, 0)

        content.pack_start(output_header, False, False, 0)

        output_scroll = Gtk.ScrolledWindow()
        output_scroll.set_vexpand(True)
        output_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self._output_view = Gtk.TextView()
        self._output_view.set_editable(False)
        self._output_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self._output_view.set_left_margin(12)
        self._output_view.set_right_margin(12)
        self._output_view.set_top_margin(10)
        self._output_view.set_bottom_margin(10)
        self._output_view.get_style_context().add_class('summary-view')
        self._output_buf = self._output_view.get_buffer()
        output_scroll.add(self._output_view)
        content.pack_start(output_scroll, True, True, 0)

        # Status bar
        self._status_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self._status_bar.get_style_context().add_class('status-bar')
        self._status_label = Gtk.Label(label='', xalign=0)
        self._status_bar.pack_start(self._status_label, True, True, 0)
        main.pack_start(self._status_bar, False, False, 0)

        self._check_api_key()

    def _on_open(self, btn):
        dialog = Gtk.FileChooserDialog(
            title='Open German PDF',
            transient_for=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OPEN, Gtk.ResponseType.OK,
        )
        f = Gtk.FileFilter()
        f.set_name('PDF files')
        f.add_mime_type('application/pdf')
        f.add_pattern('*.pdf')
        dialog.add_filter(f)

        resp = dialog.run()
        path = dialog.get_filename()
        dialog.destroy()

        if resp == Gtk.ResponseType.OK and path:
            self._load_pdf(path)

    def _load_pdf(self, path):
        try:
            text, pages = extract_text(path)
            self._filepath = path
            self._page_count = pages
            self._full_text = text
            self._chunks = split_chunks(text)

            self._file_name_label.set_text(os.path.basename(path))
            self._update_meta()
            self._gen_btn.set_sensitive(bool(text.strip()))
            self._output_buf.set_text('')
            self._copy_btn.set_sensitive(False)
            self._save_txt_btn.set_sensitive(False)
            self._save_pdf_btn.set_sensitive(False)
            self._ocr_warning.set_visible(False)
            self._set_status(f'Loaded: {os.path.basename(path)}')

            if is_sparse(text, pages):
                self._ocr_warning.set_visible(True)
                self._ocr_warning.show_all()
                self._gen_btn.set_sensitive(False)

        except Exception as e:
            self._show_error('Could not read PDF', str(e))

    def _update_meta(self, ocr=False):
        label = 'OCR characters' if ocr else 'characters'
        self._file_meta_label.set_text(
            f'{self._page_count} pages · {len(self._full_text):,} {label} · '
            f'{len(self._chunks)} chunk{"s" if len(self._chunks) > 1 else ""} to translate'
        )

    def _on_ocr_response(self, bar, response_id):
        bar.set_visible(False)
        if response_id != 1 or not self._filepath:
            return

        self._busy = True
        self._gen_btn.set_sensitive(False)
        self._spinner.start()
        self._set_progress('Running OCR…')

        import threading
        from gi.repository import GLib

        def run():
            try:
                def progress(current, total):
                    GLib.idle_add(self._set_progress, f'OCR: page {current} of {total}…')
                text, pages = ocr_pdf(self._filepath, on_progress=progress)
                GLib.idle_add(self._on_ocr_done, text, pages)
            except Exception as e:
                GLib.idle_add(self._on_ocr_error, str(e))

        threading.Thread(target=run, daemon=True).start()

    def _on_ocr_done(self, text, pages):
        self._busy = False
        self._spinner.stop()
        self._full_text = text
        self._page_count = pages
        self._chunks = split_chunks(text)
        self._update_meta(ocr=True)
        self._gen_btn.set_sensitive(bool(text.strip()))
        self._set_progress('')
        self._set_status('OCR complete — ready to translate.')

    def _on_ocr_error(self, error_msg):
        self._busy = False
        self._spinner.stop()
        self._set_progress('')
        self._show_error('OCR failed', error_msg)

    def _on_translate(self, btn):
        if self._busy or not self._full_text:
            return
        self._busy = True
        self._gen_btn.set_sensitive(False)
        self._copy_btn.set_sensitive(False)
        self._save_txt_btn.set_sensitive(False)
        self._save_pdf_btn.set_sensitive(False)
        self._spinner.start()
        self._output_buf.set_text('')
        self._translated_chunks = []
        self._process_next_chunk()

    def _process_next_chunk(self):
        idx = len(self._translated_chunks)
        total = len(self._chunks)

        if idx >= total:
            self._finalise()
            return

        if total > 1:
            self._set_progress(f'Translating part {idx + 1} of {total}…')
        else:
            self._set_progress('Translating…')

        self.api.complete_async(
            messages=[{'role': 'user', 'content': self._chunks[idx]}],
            system=TRANSLATE_SYSTEM,
            on_done=self._on_chunk_done,
            on_error=self._on_error,
        )

    def _on_chunk_done(self, translated):
        self._translated_chunks.append(translated)
        self._process_next_chunk()

    def _finalise(self):
        self._busy = False
        self._spinner.stop()
        self._gen_btn.set_sensitive(True)
        self._set_progress('')
        full_translation = '\n\n'.join(self._translated_chunks)
        self._output_buf.set_text(full_translation)
        self._copy_btn.set_sensitive(True)
        self._save_txt_btn.set_sensitive(True)
        self._save_pdf_btn.set_sensitive(True)
        self._set_status('Translation complete.')

    def _on_error(self, error_msg):
        self._busy = False
        self._spinner.stop()
        self._gen_btn.set_sensitive(True)
        self._set_progress('')
        self._set_status(f'Error: {error_msg}')
        self._show_error('Could not translate', error_msg)

    def _on_copy(self, btn):
        buf = self._output_buf
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(text, -1)
        self._set_status('Translation copied to clipboard.')

    def _on_save_txt(self, btn):
        buf = self._output_buf
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        if not text.strip():
            return

        dialog = Gtk.FileChooserDialog(
            title='Save Translation',
            transient_for=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
        )
        dialog.set_do_overwrite_confirmation(True)
        base = os.path.splitext(os.path.basename(self._filepath or 'translation'))[0]
        dialog.set_current_name(f'{base}_translated.txt')

        resp = dialog.run()
        path = dialog.get_filename()
        dialog.destroy()

        if resp == Gtk.ResponseType.OK and path:
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(text)
                self._set_status(f'Saved to {path}')
            except Exception as e:
                self._show_error('Could not save file', str(e))

    def _on_save_pdf(self, btn):
        buf = self._output_buf
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        if not text.strip():
            return

        dialog = Gtk.FileChooserDialog(
            title='Save Translation as PDF',
            transient_for=self,
            action=Gtk.FileChooserAction.SAVE,
        )
        dialog.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_SAVE, Gtk.ResponseType.OK,
        )
        dialog.set_do_overwrite_confirmation(True)
        base = os.path.splitext(os.path.basename(self._filepath or 'translation'))[0]
        dialog.set_current_name(f'{base}_translated.pdf')

        f = Gtk.FileFilter()
        f.set_name('PDF files')
        f.add_mime_type('application/pdf')
        f.add_pattern('*.pdf')
        dialog.add_filter(f)

        resp = dialog.run()
        path = dialog.get_filename()
        dialog.destroy()

        if resp == Gtk.ResponseType.OK and path:
            try:
                save_as_pdf(text, path, source_filename=os.path.basename(self._filepath or ''))
                self._set_status(f'Saved PDF to {path}')
            except Exception as e:
                self._show_error('Could not save PDF', str(e))

    def _on_settings(self, btn):
        dialog = SettingsDialog(self, self.config)
        resp = dialog.run()
        if resp == Gtk.ResponseType.OK:
            key, model = dialog.get_values()
            self.config.api_key = key
            self.config.model = model
            self.config.save()
            self.api = APIClient(self.config)
            self._check_api_key()
        dialog.destroy()

    def _check_api_key(self):
        if not self.config.api_key:
            self._api_warning.set_visible(True)
            self._api_warning.show_all()
        else:
            self._api_warning.set_visible(False)

    def _set_status(self, msg):
        self._status_label.set_text(msg)

    def _set_progress(self, msg):
        self._progress_label.set_text(msg)

    def _show_error(self, title, msg):
        dialog = Gtk.MessageDialog(
            transient_for=self, modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.OK, text=title,
        )
        dialog.format_secondary_text(msg)
        dialog.run()
        dialog.destroy()
