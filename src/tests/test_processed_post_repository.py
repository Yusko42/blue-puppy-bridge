from datetime import datetime, timezone

from domain.entities.processedpost import ProcessedPost, ChannelResult, PayloadResult
from domain.entities.enum_source import Status, ChannelResultStatus


def test_processed_post_idempotent_payload_results(processed_post_repo):
    post_id = "vk_123"
    channel_id = "tg_channel_1"

    # --- 1. insert_if_not_exists ---
    inserted = processed_post_repo.insert_if_not_exists(post_id)
    assert inserted is True

    inserted_again = processed_post_repo.insert_if_not_exists(post_id)
    assert inserted_again is False  # идемпотентность по post_id

    # --- 2. создаём доменный ProcessedPost ---
    pp = ProcessedPost(post_id=post_id)
    pp.started_at = datetime.now(timezone.utc)

    ch = ChannelResult(channel_id=channel_id)

    # payload 0 — успех
    ch.payload_results.append(
        PayloadResult(
            payload_index=0,
            success=True,
            message_id="msg_1",
        )
    )
    ch.message_ids.append("msg_1")

    # payload 1 — ошибка
    ch.payload_results.append(
        PayloadResult(
            payload_index=1,
            success=False,
            error="network error",
        )
    )
    ch.attempts = 1
    ch.status = ChannelResultStatus.PARTIAL
    ch.last_error = "network error"

    pp.channel_results[channel_id] = ch
    pp.status = Status.PROCESSING

    # --- 3. сохраняем ---
    processed_post_repo.save(pp)

    # --- 4. загружаем и проверяем ---
    loaded = processed_post_repo.load(post_id)
    assert loaded is not None
    assert loaded.post_id == post_id

    assert channel_id in loaded.channel_results
    loaded_ch = loaded.channel_results[channel_id]

    assert loaded_ch.attempts == 1
    assert loaded_ch.status == ChannelResultStatus.PARTIAL
    assert loaded_ch.last_error == "network error"

    assert len(loaded_ch.payload_results) == 2

    payloads = {p.payload_index: p for p in loaded_ch.payload_results}

    assert payloads[0].success is True
    assert payloads[0].message_id == "msg_1"

    assert payloads[1].success is False
    assert payloads[1].error == "network error"

    # --- 5. повторно сохраняем тот же payload_index=1 (НЕ должно увеличивать attempts) ---
    pp2 = processed_post_repo.load(post_id)
    ch2 = pp2.channel_results[channel_id]

    ch2.payload_results.append(
        PayloadResult(
            payload_index=1,  # тот же индекс
            success=False,
            error="network error again",
        )
    )

    processed_post_repo.save(pp2)

    loaded_again = processed_post_repo.load(post_id)
    loaded_ch2 = loaded_again.channel_results[channel_id]

    assert len(loaded_ch2.payload_results) == 2  # не 3
    assert loaded_ch2.attempts == 1  # attempts НЕ вырос

    # --- 6. добавляем новый payload_index=2 (успех) ---
    pp3 = processed_post_repo.load(post_id)
    ch3 = pp3.channel_results[channel_id]

    ch3.payload_results.append(
        PayloadResult(
            payload_index=2,
            success=True,
            message_id="msg_2",
        )
    )
    ch3.message_ids.append("msg_2")
    ch3.status = ChannelResultStatus.OK

    processed_post_repo.save(pp3)

    loaded_final = processed_post_repo.load(post_id)
    loaded_ch3 = loaded_final.channel_results[channel_id]

    assert len(loaded_ch3.payload_results) == 3
    assert loaded_ch3.attempts == 1  # не увеличился
    assert set(loaded_ch3.message_ids) == {"msg_1", "msg_2"}
