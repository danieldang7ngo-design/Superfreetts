import abc
import typing

from .. import constants
from . import voice as voice_module
from .. import logging_utils

logger = logging_utils.get_child_logger(__name__)


class ServiceBase(abc.ABC):
    def __init__(self):
        self._config = {}
    
    """service name"""
    def _get_name(self):
        return type(self).__name__

    name = property(fget=_get_name)

    # enable/disable the service
    def _get_enabled(self):
        if not hasattr(self, '_enabled'):
            return self.enabled_by_default()
        if self._enabled == None:
            return False
        return self._enabled
    
    def _set_enabled(self, enabled):
        self._enabled = enabled

    enabled = property(fget=_get_enabled, fset=_set_enabled)

    # whether the service is enabled by default
    def enabled_by_default(self):
        return False

    @property
    @abc.abstractmethod
    def service_type(self) -> constants.ServiceType:
        pass

    @property
    @abc.abstractmethod
    def service_fee(self) -> constants.ServiceFee:
        pass    

    def test_service(self):
        return False

    @abc.abstractmethod
    def voice_list(self) -> typing.List[voice_module.TtsVoice_v3]:
        pass

    def resolve_unlisted_voice(self, voice_id) -> typing.Optional[voice_module.TtsVoice_v3]:
        """Rebuild a voice the service still accepts but no longer lists.

        A service whose catalogue is published elsewhere may keep honouring a
        voice that has disappeared from that list.  Such a service returns the
        rebuilt voice here.  The default, None, means it cannot be rebuilt.
        """
        return None

    @abc.abstractmethod
    def get_tts_audio(self, source_text, voice: voice_module.TtsVoice_v3, options):
        pass

    def get_tts_audio_batch(self, source_texts: typing.List[str], voice: voice_module.TtsVoice_v3, options: dict) -> typing.List[typing.Optional[bytes]]:
        """
        Generate audio for a batch of texts. 
        Default implementation falls back to sequential calls.
        Services supporting vector IPC should override this.
        """
        results = []
        for text in source_texts:
            try:
                results.append(self.get_tts_audio(text, voice, options))
            except Exception as e:
                logger.warning(f"Batch item failed in fallback: {e}")
                results.append(None)
        return results


    # some helper functions
    def basic_voice_list(self) -> typing.List[voice_module.TtsVoice_v3]:
        """Basic voice-list filtering for services represented in voicelist.py.

        The import is intentionally lazy: the legacy voicelist module is large
        and is not needed by any bundled free service at startup.
        """
        from ..services import voicelist

        voice_list = getattr(voicelist, 'VOICE_LIST', None)
        if voice_list is None:
            voice_list = voicelist.get_voice_list()
        service_voices = [voice_candidate for voice_candidate in voice_list if voice_candidate.service == self.name]
        return service_voices

    # the following functions can be overriden if a service requires configuration
    def configuration_options(self):
        return {}

    def configure(self, config):
        self._config = config

    def get_configuration_value_optional(self, key, default_value):
        return self._config.get(key, default_value)

    def get_int_configuration_value(self, key, default_value):
        try:
            return int(self.get_configuration_value_optional(key, default_value))
        except (TypeError, ValueError):
            return default_value
