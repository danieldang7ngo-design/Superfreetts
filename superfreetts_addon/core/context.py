import uuid

from .. import constants

class AudioRequestContext():
    def __init__(self, audio_request_reason: constants.AudioRequestReason):
        self.audio_request_reason = audio_request_reason
        self.batch_uuid = uuid.uuid4()

    def get_batch_uuid_str(self):
        return self.batch_uuid.hex