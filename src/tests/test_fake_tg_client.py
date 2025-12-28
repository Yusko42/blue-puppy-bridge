import pytest
from unittest.mock import AsyncMock, Mock

from infrastructure.tg_client_sync_adapter import TgClientSyncAdapterSimple


def test_send_text_message_ok(mocker):
    fake_async_client = Mock()
    fake_async_client.send_text_message = AsyncMock(
        return_value={"message_id": 123}
    )

    # Мокаем TgClient.create
    mocker.patch(
        "infrastructure.tg_client_sync_adapter.TgClient.create",
        AsyncMock(return_value=fake_async_client)
    )

    adapter = TgClientSyncAdapterSimple("fake-token")

    result = adapter.send_text_message("@channel", "hello")

    assert result == {"message_id": 123}
    fake_async_client.send_text_message.assert_awaited_once_with(
        "@channel", "hello", None
    )


def test_send_text_message_raises(mocker):
    fake_async_client = Mock()
    fake_async_client.send_text_message = AsyncMock(
        side_effect=RuntimeError("TG error")
    )

    mocker.patch(
        "infrastructure.tg_client_sync_adapter.TgClient.create",
        AsyncMock(return_value=fake_async_client)
    )

    adapter = TgClientSyncAdapterSimple("fake-token")

    with pytest.raises(RuntimeError):
        adapter.send_text_message("@channel", "boom")
