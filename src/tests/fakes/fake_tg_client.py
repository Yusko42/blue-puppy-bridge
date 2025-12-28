import asyncio
from infrastructure.tg_client import TgClient

class TgClientSyncAdapterSimple:
    def __init__(self, token: str):
        self._client = asyncio.run(TgClient.create(token))

    def send_text_message(self, channel_id, text, entities=None):
        return asyncio.run(
            self._client.send_text_message(channel_id, text, entities)
        )
