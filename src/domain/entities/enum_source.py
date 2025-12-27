from enum import Enum

class Platform(Enum):
    VK = 'VK'
    TG = 'TG'

class AttachmentType(Enum):
    PHOTO = 'photo'
    VIDEO = 'video'
    DOC = 'doc'
    POLL = 'poll'
    LINK = 'link'

class TgMediaType(Enum):
    TEXT = "text"
    MEDIA_ALBUM = "media_album"
    ANIMATION = 'animation'
    DOC = 'document'
    POLL = 'poll'

class Status(Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"     # Some post were sent, not every post

class ChannelResultStatus(Enum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    OK = "OK"
    FAILED = "FAILED"
    PARTIAL = "PARTIAL"