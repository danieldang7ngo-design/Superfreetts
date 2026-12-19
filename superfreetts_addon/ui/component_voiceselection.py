import aqt.qt
import copy

from .. import constants
from ..core import options
from . import component_common
from ..config import config_models
from .. import gui_utils
from ..core import errors
from ..core import voice as voice_module
# from . import constants_events removed
from ..core import stats
from .. import logging_utils
from .. import i18n
logger = logging_utils.get_child_logger(__name__)

sc = stats.StatsContext(stats.EventContext.voice_selection)

class VoiceSelection(component_common.ConfigComponentBase):
    def __init__(self, hypertts, dialog, model_change_callback):
        self.hypertts = hypertts
        self.dialog = dialog
        self.model_change_callback = model_change_callback
        self.enable_model_change_callback = True

        # initialize widgets

        self.audio_languages_combobox = aqt.qt.QComboBox()
        self.languages_combobox = aqt.qt.QComboBox()
        self.services_combobox = aqt.qt.QComboBox()
        self.genders_combobox = aqt.qt.QComboBox()
        self.voices_combobox = aqt.qt.QComboBox()

        for combobox in [
            self.audio_languages_combobox,
            self.languages_combobox,
            self.services_combobox,
            self.genders_combobox,
            self.voices_combobox]:
            try:
                combobox.view().setVerticalScrollBarPolicy(aqt.qt.Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
            except AttributeError:
                combobox.view().setVerticalScrollBarPolicy(aqt.qt.Qt.ScrollBarAlwaysOn)
            
            # Allow comboboxes to shrink and expand reasonably
            try:
                combobox.setSizePolicy(aqt.qt.QSizePolicy.Policy.Expanding, aqt.qt.QSizePolicy.Policy.Fixed)
            except AttributeError:
                combobox.setSizePolicy(aqt.qt.QSizePolicy.Expanding, aqt.qt.QSizePolicy.Fixed)
                
            combobox.setMinimumWidth(100)
            
            # Make the combobox searchable
            combobox.setEditable(True)
            try:
                combobox.setInsertPolicy(aqt.qt.QComboBox.InsertPolicy.NoInsert)
            except AttributeError:
                combobox.setInsertPolicy(aqt.qt.QComboBox.NoInsert)
            
            completer = combobox.completer()
            if completer:
                try:
                    completer.setFilterMode(aqt.qt.Qt.MatchFlag.MatchContains)
                    completer.setCaseSensitivity(aqt.qt.Qt.CaseSensitivity.CaseInsensitive)
                except AttributeError:
                    completer.setFilterMode(aqt.qt.Qt.MatchContains)
                    completer.setCaseSensitivity(aqt.qt.Qt.CaseInsensitive)

        # Voice combobox: no max width — let it stretch fully
        self.voices_combobox.setMaximumWidth(16777215)  # QWIDGETSIZE_MAX
        self.voices_combobox.setFont(gui_utils.get_large_combobox_font())
        self.voices_combobox.setFixedHeight(45)

        self.play_sample_button = aqt.qt.QPushButton('Play Sample')
        self.reset_filters_button = aqt.qt.QPushButton('Reset Filters')

        # Guard to prevent infinite recursion during dynamic updates
        self._is_updating_filters = False


    def get_voices(self):
        self.voice_list = self.hypertts.service_manager.full_voice_list()

        languages = set()
        audio_languages = set()
        services = set()
        genders = set()

        for voice in self.voice_list:
            # with ttsvoice v3, voices can support multiple languages
            for audio_language in voice.audio_languages:
                audio_languages.add(audio_language)
                languages.add(audio_language.lang)
            services.add(voice.service)
            genders.add(voice.gender)

        def get_name(entry):
            return entry.name
        def get_language_name(entry):
            return entry.lang_name
        def get_audio_language_name(entry):
            return entry.audio_lang_name

        self.audio_languages = sorted(list(audio_languages), key=get_audio_language_name)
        self.languages = sorted(list(languages), key=get_language_name)
        self.services = sorted(list(services))
        self.genders = sorted(list(genders), key=get_name)

        self.set_default_selection_model()

    def get_model(self):
        return self.voice_selection_model

    def load_model(self, model):
        # don't report changes back to parent dialog as we adjust widgets
        self.enable_model_change_callback = False
        logger.info(f'load_model, model: {model}')

        if model.selection_mode == constants.VoiceSelectionMode.single:
            # single voice
            self.radio_button_single.setChecked(True)
            # Keep the reported selection model identical to the model that was
            # just loaded.  It used to be left at whatever the previous preset
            # had (line commented out), so the widgets, the options we apply and
            # the model handed to ComponentBatch could disagree.
            self.voice_selection_model = model
            # Capture the saved options before any redraw: voice_selected()
            # rewrites model.voice from the (still default) widgets.
            saved_options = dict(getattr(model.voice, 'options', None) or {})
            if not self._has_usable_voice_id(model.voice):
                # Half-written presets (voice_id: {}, voice_key: '',
                # service: '') used to leave batch_model.voice_selection
                # pointing at a voice that can never be resolved.  That surfaced
                # as "No Voice has been set" and VoiceIdNotFound(voice_key='').
                # Repair it and report the fix to ComponentBatch so the
                # corrected preset is the one that gets saved (Issue #4).
                self._apply_first_voice_fallback(
                    'preset voice is missing or malformed', notify_parent=True
                )
                return

            voice = self._locate_model_voice(model)
            if voice is None:
                # The voice id is well formed but cannot be resolved right now:
                # a Piper voice while its service is temporarily disabled, or an
                # engine that is still downloading.  Show the first available
                # voice so the dialog stays usable, but keep the saved selection
                # untouched -- merely opening the preset must never replace the
                # user's voice.  Picking another voice in the combobox calls
                # voice_selected() with the callback enabled, which updates the
                # model normally.
                self._show_first_voice_without_model_change()
                return

            if voice not in self.voice_list:
                # A copy, never an append: full_voice_list() returns the
                # ServiceManager voice cache, which must not grow.
                self.voice_list = list(self.voice_list) + [voice]
                self.filter_and_draw_voices(is_initial=True)

            # Auto-set filters to match the loaded voice so UI reflects preset context
            self._apply_voice_filters(voice)

            # Now select the voice from the (now filtered) list
            voice_id = voice.voice_id
            voice_index = -1
            for i, v in enumerate(self.filtered_voice_list):
                if v.voice_id == voice_id:
                    voice_index = i
                    break
            if voice_index < 0:
                # Fallback: reset filters and find in full list
                self.reset_filters()
                try:
                    voice_index = self.voice_list.index(voice)
                except ValueError:
                    voice_index = 0
            previous_index = self.voices_combobox.currentIndex()
            self.voices_combobox.setCurrentIndex(voice_index)
            if voice_index == previous_index:
                # setCurrentIndex() does nothing when the index is unchanged, so
                # currentIndexChanged never fires.  Redraw the option widgets by
                # hand, otherwise a preset that points at the already selected
                # voice keeps the previous voice's widgets.
                self.voice_selected(voice_index)
            self._apply_voice_options(voice, saved_options)
            # No notify_model_update() here: the callback flag is still off, so
            # it would be a no-op.  Only a repaired preset has to talk back to
            # the parent (see _apply_first_voice_fallback), otherwise merely
            # opening a preset would mark the batch model as changed.
        elif model.selection_mode == constants.VoiceSelectionMode.random:
            self.radio_button_random.setChecked(True)
            self.voice_selection_model = model
            self.redraw_selected_voices()
        elif model.selection_mode == constants.VoiceSelectionMode.priority:
            self.radio_button_priority.setChecked(True)
            self.voice_selection_model = model
            self.redraw_selected_voices()
        elif model.selection_mode == constants.VoiceSelectionMode.sequence:
            self.radio_button_sequence.setChecked(True)
            self.voice_selection_model = model
            self.redraw_selected_voices()

        self.enable_model_change_callback = True

    @staticmethod
    def _has_usable_voice_id(voice):
        """True when ``voice.voice_id`` could be resolved at some point.

        Mirrors ``ConfigStore._has_usable_voice_id()``: an empty ``voice_id``,
        ``voice_key`` or ``service`` can never resolve and has to be repaired,
        while a well-formed id that merely fails to resolve *right now*
        (disabled service, engine still downloading) must be preserved.
        """
        if voice is None:
            return False
        voice_id = getattr(voice, 'voice_id', None)
        if voice_id is None:
            return False
        voice_key = getattr(voice_id, 'voice_key', None)
        if voice_key is None or voice_key == '' or voice_key == {}:
            return False
        if isinstance(voice_key, str) and voice_key.strip() == '':
            return False
        return getattr(voice_id, 'service', None) not in (None, '')

    def _is_holding_saved_voice(self):
        """True while load_model() only mirrors a saved voice on the widgets."""
        return getattr(self, '_hold_saved_voice', False)

    def _show_first_voice_without_model_change(self):
        """Display the first voice while leaving ``voice_selection_model`` as saved.

        Used when the preset's voice id is well formed but cannot be resolved
        right now.  The model keeps the user's original voice (no
        ``set_voice()``, no ``notify_model_update()``), so opening a preset and
        pressing OK cannot silently replace a Piper voice whose service was
        temporarily disabled.
        """
        logger.warning(
            'Voice not found for preset; showing the first available voice '
            'but keeping the saved selection'
        )
        self.reset_filters()
        voices = getattr(self, 'filtered_voice_list', None) or []
        if not voices:
            try:
                self.filter_and_draw_voices(is_initial=True)
            except Exception as e:
                logger.warning(f'could not rebuild the voice list: {e}')
            voices = getattr(self, 'filtered_voice_list', None) or []

        if voices:
            self._hold_saved_voice = True
            try:
                previous_index = self.voices_combobox.currentIndex()
                self.voices_combobox.setCurrentIndex(0)
                if previous_index == 0:
                    # Unchanged index: no signal, so refresh the widgets by hand.
                    self.voice_selected(0)
            finally:
                self._hold_saved_voice = False

        self.enable_model_change_callback = True

    def _locate_model_voice(self, model):
        """Resolve the voice stored in ``model``; None when it cannot be found."""
        if model is None or getattr(model, 'voice', None) is None:
            logger.warning('preset has no voice set')
            return None
        try:
            return self.hypertts.service_manager.locate_voice(model.voice.voice_id)
        except Exception as e:
            logger.warning(f'Voice not found for preset, keeping the saved selection: {e}')
            return None

    def _apply_first_voice_fallback(self, reason, notify_parent=True):
        """Select the first available voice and report it to the parent.

        A broken preset must not leave the batch model with voice=None or an
        empty voice id: the next note render would fail with NoVoiceSet or
        VoiceIdNotFound(voice_key='').  Rebuild a valid selection, then notify
        the parent so ComponentBatch stores it.
        """
        logger.warning(f'{reason}; falling back to the first available voice')
        self.reset_filters()
        voices = getattr(self, 'filtered_voice_list', None) or []
        if not voices:
            try:
                self.filter_and_draw_voices(is_initial=True)
            except Exception as e:
                logger.warning(f'could not rebuild the voice list: {e}')
            voices = getattr(self, 'filtered_voice_list', None) or []

        previous_index = self.voices_combobox.currentIndex() if voices else -1
        if voices:
            self.voices_combobox.setCurrentIndex(0)
            if previous_index == 0:
                # Unchanged index: no signal, so drive the redraw ourselves.
                self.voice_selected(0)

        self.enable_model_change_callback = True
        if notify_parent:
            self.notify_model_update()

    def _apply_voice_filters(self, voice):
        """Point the filter comboboxes at the loaded voice's attributes."""
        try:
            # Set service filter
            service_idx = self.services_combobox.findText(voice.service)
            if service_idx >= 0:
                self.services_combobox.setCurrentIndex(service_idx)
            # Set gender filter
            gender_idx = self.genders_combobox.findText(voice.gender.name)
            if gender_idx >= 0:
                self.genders_combobox.setCurrentIndex(gender_idx)
            # Set language filter (use first language of the voice)
            if hasattr(voice, 'languages') and len(voice.languages) > 0:
                lang_name = voice.languages[0].lang_name
                lang_idx = self.languages_combobox.findText(lang_name)
                if lang_idx >= 0:
                    self.languages_combobox.setCurrentIndex(lang_idx)
            # Set locale filter (use first audio_language)
            if hasattr(voice, 'audio_languages') and len(voice.audio_languages) > 0:
                audio_lang_name = voice.audio_languages[0].audio_lang_name
                locale_idx = self.audio_languages_combobox.findText(audio_lang_name)
                if locale_idx >= 0:
                    self.audio_languages_combobox.setCurrentIndex(locale_idx)
        except Exception as e:
            logger.warning(f'Could not auto-set filters from voice: {e}')

    def _apply_voice_options(self, voice, options):
        """Apply saved options to the widgets and mirror them into the model.

        The old code wrote straight into ``self.voice_options_widgets[key]`` and
        assumed the widget signals updated ``current_voice_options``.  A widget
        that ignores the value (list option, stale value) or does not emit a
        change leaves the model with defaults, which is how a preset lost its
        settings after being reloaded.
        """
        options = options or {}
        widgets = getattr(self, 'voice_options_widgets', None) or {}
        current_options = getattr(self, 'current_voice_options', None)
        if current_options is None:
            current_options = {}
            self.current_voice_options = current_options

        for key, value in options.items():
            widget_name = f'voice_option_{key}'
            logger.info(f'setting value of {key} to {value}')
            voice_option_widget = widgets.get(widget_name)
            if voice_option_widget is None:
                logger.warning(f'voice option widget not found: {widget_name}')
                continue
            setCurrentTextFn = getattr(voice_option_widget, 'setCurrentText', None)
            if callable(setCurrentTextFn):
                # qcombobox detected
                voice_option_widget.setCurrentText(value)
            else:
                # check if it's a QLineEdit (has setText method)
                setTextFn = getattr(voice_option_widget, 'setText', None)
                if callable(setTextFn):
                    # QLineEdit detected
                    voice_option_widget.setText(value)
                else:
                    # slider
                    voice_option_widget.setValue(value)
            # The widget may have ignored the value or may not emit a change
            # signal; the saved value stays authoritative either way.
            current_options[key] = value

        if self.voice_selection_model is None:
            return
        if self.voice_selection_model.selection_mode != constants.VoiceSelectionMode.single:
            return
        self.voice_selection_model.set_voice(
            config_models.VoiceWithOptions(
                voice.voice_id, copy.copy(current_options)
            )
        )

    def sample_text_selected(self, text):
        logger.debug(f'sample_text_selected: {text}')
        self.sample_text = text
        lang = self.hypertts.get_ui_language()
        self.play_sample_button.setText(i18n.get_text("voice_button_play_sample", lang))
        self.play_sample_button.setEnabled(True)


    def notify_model_update(self):
        if self.enable_model_change_callback:
            self.model_change_callback(self.voice_selection_model)

    def set_default_selection_model(self):
        self.voice_selection_model = config_models.VoiceSelectionSingle() # default
        # pick first voice
        if len(self.voice_list) == 0:
            raise errors.NoVoicesAvailable()
        voice_id = self.voice_list[0].voice_id
        self.voice_selection_model.set_voice(config_models.VoiceWithOptions(voice_id, {}))

    def populate_combobox(self, combobox, items, lang):
        combobox.addItem(i18n.get_text("voice_filter_all", lang))
        combobox.insertSeparator(1)
        combobox.addItems(items)

    def draw(self): # return scrollarea
        # filters:
        # - language
        # - locale
        # - service
        # - gender

        # 1. get full voice list
        # 2. iterate over the list, gather attributes
        # 3. populate filters
        # 4. draw all voices

        lang = self.hypertts.get_ui_language()

        self.scroll_area = aqt.qt.QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.layout_widget = aqt.qt.QWidget()

        self.voices_layout = aqt.qt.QVBoxLayout(self.layout_widget)
        self.voices_layout.setContentsMargins(12, 12, 12, 12)
        self.voices_layout.setSpacing(16)

        self.get_voices()

        self.populate_combobox(self.audio_languages_combobox, [audio_lang.audio_lang_name for audio_lang in self.audio_languages], lang)
        self.populate_combobox(self.languages_combobox, [language.lang_name for language in self.languages], lang)
        self.populate_combobox(self.services_combobox, self.services, lang)
        self.populate_combobox(self.genders_combobox, [gender.name for gender in self.genders], lang)

        # ── Modern Filter Bar ──
        self.groupbox_voice_filters = aqt.qt.QGroupBox(i18n.get_text("voice_filters_group_title", lang))
        
        # Grid layout for filters, 2 columns of (Label + Combo) pairs
        gridlayout = aqt.qt.QGridLayout()
        gridlayout.setSpacing(10)
        gridlayout.setContentsMargins(16, 20, 16, 16)
        gridlayout.setColumnStretch(1, 1)
        gridlayout.setColumnStretch(3, 1)

        # Row 0
        gridlayout.addWidget(aqt.qt.QLabel(i18n.get_text("voice_label_language", lang)), 0, 0)
        gridlayout.addWidget(self.languages_combobox, 0, 1)
        gridlayout.addWidget(aqt.qt.QLabel(i18n.get_text("voice_label_locale", lang)), 0, 2)
        gridlayout.addWidget(self.audio_languages_combobox, 0, 3)

        # Row 1
        gridlayout.addWidget(aqt.qt.QLabel(i18n.get_text("voice_label_service", lang)), 1, 0)
        gridlayout.addWidget(self.services_combobox, 1, 1)
        gridlayout.addWidget(aqt.qt.QLabel(i18n.get_text("voice_label_gender", lang)), 1, 2)
        gridlayout.addWidget(self.genders_combobox, 1, 3)

        # Centered Reset button
        reset_layout = aqt.qt.QHBoxLayout()
        reset_layout.addStretch()
        self.reset_filters_button.setText(i18n.get_text("voice_button_reset_filters", lang))
        gui_utils.configure_pastel_button(self.reset_filters_button, style_name="amber", min_width=140)
        reset_layout.addWidget(self.reset_filters_button)
        reset_layout.addStretch()
        gridlayout.addLayout(reset_layout, 2, 0, 1, 4)

        self.groupbox_voice_filters.setLayout(gridlayout)
        self.voices_layout.addWidget(self.groupbox_voice_filters)

        # ── Voice Selection Card ──
        self.groupbox_voice = aqt.qt.QGroupBox(i18n.get_text("voice_group_voice", lang))
        vlayout = aqt.qt.QVBoxLayout()
        vlayout.setSpacing(12)
        vlayout.setContentsMargins(16, 20, 16, 16)
        
        vlayout.addWidget(self.voices_combobox)

        self.play_sample_button.setText(i18n.get_text("voice_button_play_sample_wait", lang))
        gui_utils.configure_pastel_button(self.play_sample_button, style_name="blue")
        vlayout.addWidget(self.play_sample_button)

        self.voice_options_layout = aqt.qt.QGridLayout()
        self.voice_options_layout.setSpacing(8)
        vlayout.addLayout(self.voice_options_layout)

        # Piper Warning Label (Hidden by default)
        self.piper_warning_label = aqt.qt.QLabel()
        self.piper_warning_label.setStyleSheet("color: #C62828; font-weight: bold; background-color: #FFEBEE; padding: 10px; border-radius: 8px;")
        self.piper_warning_label.setWordWrap(True)
        self.piper_warning_label.setVisible(False)
        vlayout.addWidget(self.piper_warning_label)

        self.groupbox_voice.setLayout(vlayout)
        self.voices_layout.addWidget(self.groupbox_voice)


        # voice selection mode groupbox
        # =============================
        groupbox = aqt.qt.QGroupBox(i18n.get_text("voice_group_selection_mode", lang))
        vlayout = aqt.qt.QVBoxLayout()
        mode_group = aqt.qt.QButtonGroup()
        self.radio_button_single = aqt.qt.QRadioButton(i18n.get_text("voice_radio_single", lang))
        self.radio_button_random = aqt.qt.QRadioButton(i18n.get_text("voice_radio_random", lang))
        self.radio_button_priority = aqt.qt.QRadioButton(i18n.get_text("voice_radio_priority", lang))
        self.radio_button_sequence = aqt.qt.QRadioButton(i18n.get_text("voice_radio_sequence", lang))
        mode_group.addButton(self.radio_button_single)
        mode_group.addButton(self.radio_button_random)
        mode_group.addButton(self.radio_button_priority)
        mode_group.addButton(self.radio_button_sequence)
        #self.voices_layout.addWidget(mode_group)
        vlayout.addWidget(self.radio_button_single)
        vlayout.addWidget(self.radio_button_random)
        vlayout.addWidget(self.radio_button_priority)
        vlayout.addWidget(self.radio_button_sequence)

        groupbox.setLayout(vlayout)
        self.voices_layout.addWidget(groupbox)   
        # finished voice selection mode

        # voice list groupbox, should be in a widget stack
        # ================================================

        self.voice_list_display_stack = aqt.qt.QStackedWidget()
        no_voice_list_stack = aqt.qt.QWidget()
        voice_list_stack = aqt.qt.QWidget()

        self.voicelist_groupbox = aqt.qt.QGroupBox(i18n.get_text("voice_group_voice_list", lang))
        vlayout = aqt.qt.QVBoxLayout(voice_list_stack)

        # buttons
        # -------

        self.add_voice_button = aqt.qt.QPushButton(i18n.get_text("voice_button_add_voice", lang))
        vlayout.addWidget(self.add_voice_button)

        # voice list grid
        # ---------------

        self.voice_list_grid_layout = aqt.qt.QGridLayout()
        vlayout.addLayout(self.voice_list_grid_layout)

        # finalize stack setup
        self.voice_list_display_stack.addWidget(no_voice_list_stack)
        self.voice_list_display_stack.addWidget(voice_list_stack)
        self.voices_layout.addWidget(self.voice_list_display_stack, 1)

        # -------------------------
        # finished voice list setup



        # set some defaults
        # =================
        self.radio_button_single.setChecked(True)
        # self.voicelist_groupbox.setVisible(False)
        self.voice_list_display_stack.setCurrentIndex(0)

        # wire all events
        # ===============

        self.audio_languages_combobox.currentIndexChanged.connect(self.filter_and_draw_voices)
        self.languages_combobox.currentIndexChanged.connect(self.filter_and_draw_voices)
        self.services_combobox.currentIndexChanged.connect(self.filter_and_draw_voices)
        self.genders_combobox.currentIndexChanged.connect(self.filter_and_draw_voices)

        self.voices_combobox.currentIndexChanged.connect(self.voice_selected)

        self.play_sample_button.setEnabled(False)
        self.play_sample_button.setText(i18n.get_text("voice_button_play_sample_wait", lang))
        self.play_sample_button.pressed.connect(self.play_sample)

        self.reset_filters_button.pressed.connect(self.reset_filters)

        self.radio_button_single.toggled.connect(self.voice_selection_mode_change)
        self.radio_button_random.toggled.connect(self.voice_selection_mode_change)
        self.radio_button_priority.toggled.connect(self.voice_selection_mode_change)
        self.radio_button_sequence.toggled.connect(self.voice_selection_mode_change)

        self.add_voice_button.pressed.connect(self.add_voice)
        gui_utils.configure_pastel_button(self.add_voice_button, style_name="purple")

        self.filter_and_draw_voices(is_initial=True)

        self.scroll_area.setWidget(self.layout_widget)
        return self.scroll_area

    def voice_selection_mode_change(self):
        if self.radio_button_single.isChecked():
            self.voice_list_display_stack.setCurrentIndex(0)
            self.voice_selection_model = config_models.VoiceSelectionSingle()
        elif self.radio_button_random.isChecked():
            self.voice_list_display_stack.setCurrentIndex(1)
            self.voice_selection_model = config_models.VoiceSelectionRandom()
        elif self.radio_button_priority.isChecked():
            self.voice_list_display_stack.setCurrentIndex(1)
            self.voice_selection_model = config_models.VoiceSelectionPriority()
        elif self.radio_button_sequence.isChecked():
            self.voice_list_display_stack.setCurrentIndex(1)
            self.voice_selection_model = config_models.VoiceSelectionSequence()
        self.redraw_selected_voices()
        self.notify_model_update()

    def reset_filters(self):
        self.audio_languages_combobox.setCurrentIndex(0)
        self.languages_combobox.setCurrentIndex(0)
        self.services_combobox.setCurrentIndex(0)
        self.genders_combobox.setCurrentIndex(0)

    def get_selected_voice(self):
        if len(self.filtered_voice_list) == 0:
            # most likely user configured filters in a way that no voices match
            raise errors.NoVoiceSelected()
        current_index = self.voices_combobox.currentIndex()
        if current_index >= len(self.filtered_voice_list):
            logger.error(f'filtered_voice_list: {self.filtered_voice_list} current_index: {current_index}')
            raise errors.NoVoiceSelected()
        selected_voice = self.filtered_voice_list[current_index]
        return selected_voice


    def play_sample(self):
        lang = self.hypertts.get_ui_language()
        with self.hypertts.error_manager.get_single_action_context(i18n.get_text("title_playing_sample", lang)):
            logger.info('play_sample')
            selected_voice = self.get_selected_voice()
            # get options
            options = self.current_voice_options
            logger.debug(f'play_sample, sample_text: {self.sample_text}')
            self.hypertts.play_sound(self.sample_text, selected_voice.voice_id, options)

    def add_voice(self):
        lang = self.hypertts.get_ui_language()
        with self.hypertts.error_manager.get_single_action_context(i18n.get_text("title_adding_voice", lang)):
            selected_voice = self.get_selected_voice()
            options = copy.copy(self.current_voice_options)

            if self.radio_button_random.isChecked():
                self.voice_selection_model.add_voice(config_models.VoiceWithOptionsRandom(selected_voice.voice_id, options))
            elif self.radio_button_priority.isChecked():
                self.voice_selection_model.add_voice(config_models.VoiceWithOptionsPriority(selected_voice.voice_id, options))
            elif self.radio_button_sequence.isChecked():
                self.voice_selection_model.add_voice(config_models.VoiceWithOptionsSequence(selected_voice.voice_id, options))

            self.redraw_selected_voices()
            
            self.notify_model_update()


    def voice_selected(self, current_index):
        # clear the options layout
        self.voice_options_widgets = {}
        for i in reversed(range(self.voice_options_layout.count())): 
            self.voice_options_layout.itemAt(i).widget().setParent(None)

        # clear the current voice options
        self.current_voice_options = {}

        if len(self.filtered_voice_list) == 0:
            # if we are in the single voice mode, clear current voice
            if self.voice_selection_model.selection_mode == constants.VoiceSelectionMode.single:
                if not self._is_holding_saved_voice():
                    self.voice_selection_model.set_voice(None)
                self.notify_model_update()
            return

        voice = self.filtered_voice_list[current_index]
        logger.info(f'voice_selected: {voice} options: {voice.options}')

        def get_set_option_lambda(voice, key):
            def set_value(value):
                self.current_voice_options[key] = value
                logger.info(f'set option {key} to {value}')
                if self.voice_selection_model.selection_mode == constants.VoiceSelectionMode.single:
                    self.voice_selection_model.set_voice(config_models.VoiceWithOptions(voice.voice_id, self.current_voice_options))
                    self.notify_model_update()
            return set_value

        # populate voice options layout
        row = 0
        for key, value in voice.options.items():
            widget_name = f'voice_option_{key}'
            option_type = options.ParameterType[value['type']]
            if option_type == options.ParameterType.number or option_type == options.ParameterType.number_int:
                # create a spinner
                if option_type == options.ParameterType.number:
                    widget = aqt.qt.QDoubleSpinBox()
                elif option_type == options.ParameterType.number_int:
                    widget = aqt.qt.QSpinBox()
                widget.setObjectName(widget_name)
                # logger.info(f'objec name: {widget_name}')
                widget.setRange(value['min'], value['max'])
                widget.setValue(value['default'])
                widget.valueChanged.connect(get_set_option_lambda(voice, key))
                display_name = value.get('label', key)
                label_text = f"{display_name} ({value['min']} to {value['max']})"
                label = aqt.qt.QLabel(label_text)
                tooltip = value.get('tooltip', '')
                if tooltip:
                    label.setToolTip(tooltip)
                    widget.setToolTip(tooltip)
                self.voice_options_layout.addWidget(label, row, 0, 1, 1)
                self.voice_options_layout.addWidget(widget, row, 1, 1, 1)
                self.voice_options_widgets[widget_name] = widget
            elif option_type == options.ParameterType.list:
                # create a combobox
                widget = aqt.qt.QComboBox()
                widget.setObjectName(widget_name)
                widget.addItems(value['values'])
                widget.setCurrentText(value['default'])
                widget.currentTextChanged.connect(get_set_option_lambda(voice, key))
                display_name = value.get('label', key)
                label = aqt.qt.QLabel(display_name)
                tooltip = value.get('tooltip', '')
                if tooltip:
                    label.setToolTip(tooltip)
                    widget.setToolTip(tooltip)
                self.voice_options_layout.addWidget(label, row, 0, 1, 1)
                self.voice_options_layout.addWidget(widget, row, 1, 1, 1)
                self.voice_options_widgets[widget_name] = widget
            elif option_type == options.ParameterType.text:
                # create a text input field
                widget = aqt.qt.QLineEdit()
                widget.setObjectName(widget_name)
                widget.setText(value.get('default', ''))
                widget.textChanged.connect(get_set_option_lambda(voice, key))
                display_name = value.get('label', key)
                label = aqt.qt.QLabel(display_name)
                tooltip = value.get('tooltip', '')
                if tooltip:
                    label.setToolTip(tooltip)
                    widget.setToolTip(tooltip)
                self.voice_options_layout.addWidget(label, row, 0, 1, 1)
                self.voice_options_layout.addWidget(widget, row, 1, 1, 1)
                self.voice_options_widgets[widget_name] = widget
            else:
                raise Exception(f"voice option type not supported: {value['type']}")
            row += 1

        # ── Piper JP/KR Clarification ──
        if voice.service == 'Piper':
            is_jp_kr = any(
                getattr(l, 'lang_code', getattr(l, 'name', '')) in ['ja', 'jpn', 'ko', 'kor']
                for l in voice.languages
            )
            if is_jp_kr:
                self.piper_warning_label.setText("Note: Official Piper releases currently have limited/no support for Japanese/Korean. These voices may be experimental or unavailable.")
                self.piper_warning_label.setVisible(True)
            else:
                self.piper_warning_label.setVisible(False)
        else:
            self.piper_warning_label.setVisible(False)

        # if we are in the single voice mode, set the mode on the voice selection model
        if self.voice_selection_model.selection_mode == constants.VoiceSelectionMode.single:
            if not self._is_holding_saved_voice():
                self.voice_selection_model.set_voice(config_models.VoiceWithOptions(voice.voice_id, self.current_voice_options))
            self.notify_model_update()

    def filter_and_draw_voices(self, _=None, is_initial=False):
        if self._is_updating_filters:
            return
        
        logger.info(f'filter_and_draw_voices (is_initial={is_initial})')

        # 1. Update available filter options based on Service selection
        # We only do this if it's not the initial load to avoid redundant calls,
        # or we explicitly want to cascade.
        if not is_initial:
            self._update_available_filter_options()

        voice_list = self.voice_list
        logger.debug(f'initial voice count: {len(voice_list)}')
        
        # 2. Apply filters to the voice list
        # check filtering by audio language
        if self.audio_languages_combobox.currentIndex() > 1:
            audio_language_name = self.audio_languages_combobox.currentText()
            voice_list = [voice for voice in voice_list if any(al.audio_lang_name == audio_language_name for al in voice.audio_languages)]
            
        # check filtering by language
        if self.languages_combobox.currentIndex() > 1:
            language_name = self.languages_combobox.currentText()
            voice_list = [voice for voice in voice_list if any(l.lang_name == language_name for l in voice.languages)]
            
        # check filtering by service
        if self.services_combobox.currentIndex() > 1:
            service = self.services_combobox.currentText()
            voice_list = [voice for voice in voice_list if voice.service == service] 
            
        # check filtering by gender
        if self.genders_combobox.currentIndex() > 1:
            gender_name = self.genders_combobox.currentText()
            voice_list = [voice for voice in voice_list if voice.gender.name == gender_name]
            
        def voice_sort_key(voice):
            return str(voice)
            
        # sort
        voice_list.sort(key=voice_sort_key)
        self.filtered_voice_list = voice_list
        self.draw_all_voices(self.filtered_voice_list)

    def _update_available_filter_options(self):
        """
        Dynamically update all filter comboboxes based on the selections of the others.
        This implements bi-directional filtering (e.g. Language -> Service or Service -> Language).
        """
        lang = self.hypertts.get_ui_language()
        all_text = i18n.get_text("voice_filter_all", lang)
        
        # Get current values to use as constraints
        svc = self.services_combobox.currentText()
        lng = self.languages_combobox.currentText()
        loc = self.audio_languages_combobox.currentText()
        gen = self.genders_combobox.currentText()

        self._is_updating_filters = True
        try:
            # 1. Update Service dropdown based on (Language, Locale, Gender)
            valid_services = set()
            for v in self.voice_list:
                match_lng = lng == all_text or any(l.lang_name == lng for l in v.languages)
                match_loc = loc == all_text or any(al.audio_lang_name == loc for al in v.audio_languages)
                match_gen = gen == all_text or v.gender.name == gen
                if match_lng and match_loc and match_gen:
                    valid_services.add(v.service)
            self._repopulate_combobox_preserving_selection(self.services_combobox, sorted(list(valid_services)), all_text)

            # 2. Update Language dropdown based on (Service, Locale, Gender)
            valid_languages = set()
            for v in self.voice_list:
                match_svc = svc == all_text or v.service == svc
                match_loc = loc == all_text or any(al.audio_lang_name == loc for al in v.audio_languages)
                match_gen = gen == all_text or v.gender.name == gen
                if match_svc and match_loc and match_gen:
                    for l in v.languages:
                        valid_languages.add(l.lang_name)
            self._repopulate_combobox_preserving_selection(self.languages_combobox, sorted(list(valid_languages)), all_text)

            # 3. Update Locale dropdown based on (Service, Language, Gender)
            valid_locales = set()
            for v in self.voice_list:
                match_svc = svc == all_text or v.service == svc
                match_lng = lng == all_text or any(l.lang_name == lng for l in v.languages)
                match_gen = gen == all_text or v.gender.name == gen
                if match_svc and match_lng and match_gen:
                    for al in v.audio_languages:
                        valid_locales.add(al.audio_lang_name)
            self._repopulate_combobox_preserving_selection(self.audio_languages_combobox, sorted(list(valid_locales)), all_text)

            # 4. Update Gender dropdown based on (Service, Language, Locale)
            valid_genders = set()
            for v in self.voice_list:
                match_svc = svc == all_text or v.service == svc
                match_lng = lng == all_text or any(l.lang_name == lng for l in v.languages)
                match_loc = loc == all_text or any(al.audio_lang_name == loc for al in v.audio_languages)
                if match_svc and match_lng and match_loc:
                    valid_genders.add(v.gender.name)
            self._repopulate_combobox_preserving_selection(self.genders_combobox, sorted(list(valid_genders)), all_text)
                
        finally:
            self._is_updating_filters = False

    def _repopulate_combobox_preserving_selection(self, combobox, items, all_text):
        """Helper to update a combobox while keeping the user's choice if it's still there."""
        current_selection = combobox.currentText()
        
        combobox.clear()
        combobox.addItem(all_text)
        combobox.insertSeparator(1)
        combobox.addItems(items)
        
        # Restore selection
        idx = combobox.findText(current_selection)
        if idx >= 0:
            combobox.setCurrentIndex(idx)
        else:
            combobox.setCurrentIndex(0) # Back to "All" if selected item vanished

    def draw_all_voices(self, voice_list):
        lang = self.hypertts.get_ui_language()
        self.voices_combobox.clear()
        self.voices_combobox.addItems([voice_module.voice_str(voice, lang) for voice in voice_list])
        logger.debug(f'voices_combobox has {self.voices_combobox.count()} items')

    def clear_voice_list_grid_layout(self):
        for i in reversed(range(self.voice_list_grid_layout.count())): 
            self.voice_list_grid_layout.itemAt(i).widget().setParent(None)        

    def redraw_selected_voices(self):
        # clear all voices from the grid
        self.clear_voice_list_grid_layout()

        if isinstance(self.voice_selection_model, config_models.VoiceSelectionSingle):
            return

        def get_remove_lambda(selection_model, voice_with_options_random, redraw_fn, notify_model_update_fn):
            def remove():
                # remove this entry (locate by equality)
                selection_model.voice_list.remove(voice_with_options_random)
                redraw_fn()
                notify_model_update_fn()
            return remove

        def get_move_up_lambda(selection_model, voice_with_options_priority, redraw_fn, notify_model_update_fn):
            def up():
                selection_model.move_up_voice(voice_with_options_priority)
                redraw_fn()
                notify_model_update_fn()
            return up

        def get_move_down_lambda(selection_model, voice_with_options_priority, redraw_fn, notify_model_update_fn):
            def down():
                selection_model.move_down_voice(voice_with_options_priority)
                redraw_fn()
                notify_model_update_fn()
            return down
        
        # draw all voices
        lang = self.hypertts.get_ui_language()
        row = 0
        for voice_entry in self.voice_selection_model.voice_list:
            column_index = 0
            # need to convert the voice with options entry to a string to show the user
            voice_id = voice_entry.voice_id
            if not isinstance(voice_id, voice_module.TtsVoiceId_v3):
                logger.warning(f'skipping voice entry with invalid voice_id: {voice_id!r}')
                continue
            # need to locate the voice for this voice_id
            try:
                voice = self.hypertts.service_manager.locate_voice(voice_id)
            except errors.VoiceIdNotFound as e:
                # A preset can still list a voice that this install cannot
                # resolve (disabled service, removed model).  Skip that row
                # instead of letting redraw() crash the whole dialog.
                logger.warning(f'skipping unavailable voice in selection: {e}')
                continue
            except Exception as e:
                logger.warning(f'could not locate voice {voice_id!r}, skipping row: {e}')
                continue
            # generate the string representation
            voice_with_options_str = voice_module.generate_voice_with_options_str(voice, voice_entry.options, lang)
            self.voice_list_grid_layout.addWidget(aqt.qt.QLabel(voice_with_options_str), row, column_index, 1, 1)
            column_index += 1
            if isinstance(self.voice_selection_model, config_models.VoiceSelectionRandom):
                # add weight widget
                weight_widget = aqt.qt.QSpinBox()
                weight_widget.setValue(voice_entry.random_weight)
                def get_change_random_weight_lambda(voice_entry, notify_model_update_fn):
                    def set_random_weight(value):
                        voice_entry.random_weight = value
                        notify_model_update_fn()
                    return set_random_weight
                weight_widget.valueChanged.connect(get_change_random_weight_lambda(voice_entry, self.notify_model_update))
                self.voice_list_grid_layout.addWidget(weight_widget, row, column_index, 1, 1)
                column_index += 1
            # add remove button
            remove_button = aqt.qt.QPushButton(i18n.get_text("voice_button_remove_voice", lang))
            remove_button.setObjectName(f'remove_voice_row_{row}')
            self.voice_list_grid_layout.addWidget(remove_button, row, column_index, 1, 1)
            column_index += 1
            remove_button.pressed.connect(get_remove_lambda(self.voice_selection_model, voice_entry, self.redraw_selected_voices, self.notify_model_update))
            # add up/down buttons
            if isinstance(self.voice_selection_model, (config_models.VoiceSelectionPriority, config_models.VoiceSelectionSequence)):
                # add weight widget
                up_button = aqt.qt.QPushButton(i18n.get_text("voice_button_move_up", lang))
                down_button = aqt.qt.QPushButton(i18n.get_text("voice_button_move_down", lang))
                up_button.pressed.connect(get_move_up_lambda(self.voice_selection_model, voice_entry, self.redraw_selected_voices, self.notify_model_update))
                down_button.pressed.connect(get_move_down_lambda(self.voice_selection_model, voice_entry, self.redraw_selected_voices, self.notify_model_update))

                self.voice_list_grid_layout.addWidget(up_button, row, column_index, 1, 1)
                column_index += 1
                self.voice_list_grid_layout.addWidget(down_button, row, column_index, 1, 1)
                column_index += 1

            row += 1

    def serialize(self):
        return self.voice_selection_model.serialize()
