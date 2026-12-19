
from ..core import voice
from ..core import service
from .. import constants
from ..core import languages
from .. import logging_utils
from ..core import http_utils

logger = logging_utils.get_child_logger(__name__)

class SpanishDict(service.ServiceBase):

    def __init__(self):
        service.ServiceBase.__init__(self)

    @property
    def service_type(self) -> constants.ServiceType:
        return constants.ServiceType.dictionary

    @property
    def service_fee(self) -> constants.ServiceFee:
        return constants.ServiceFee.free

    def build_voice(self, name, gender, audio_language, voice_key):
        return voice.TtsVoice_v3(
            name=name,
            gender=gender,
            audio_languages=[audio_language],
            service=self.name,
            voice_key=voice_key,
            options={},
            service_fee=self.service_fee
        )

    def voice_list(self):
        return [
            self.build_voice('Spanish', constants.Gender.Male, languages.AudioLanguage.es_ES, 'es'),
            self.build_voice('English', constants.Gender.Female, languages.AudioLanguage.en_US, 'en')
        ]

    def get_tts_audio(self, source_text, voice: voice.TtsVoice_v3, options):

        headers = {'User-Agent': http_utils.DICTIONARY_USER_AGENT}

        language = voice.voice_key

        url = f'https://audio1.spanishdict.com/audio?lang={language}&text={source_text}'
        logger.debug(f'opening url {url}')
        response = http_utils.get_audio(
            url,
            source_text,
            voice,
            headers=headers,
            timeout=constants.HTTP_TIMEOUT_SECONDS,
        )

        return response.content