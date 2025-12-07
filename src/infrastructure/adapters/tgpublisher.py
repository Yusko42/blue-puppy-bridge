from domain.ports.i_tgpublisher import ITgPublisher
from domain.tg_iface import ITgClient

from domain.entities.payload import Payload

class TgPublisher(ITgPublisher):
    def __init__(self, tg_client: ITgClient):
        self.tg_client = tg_client

    def send_post(self, tg_domain: str, payload: Payload):
        pass