from domain.entities.enum_source import ChannelResultStatus

# 3.1
def test_create_processed_post_on_first_payload(status_sync_service, processed_post_repo):
    post_id = "post_1"
    channel_id = "ch_1"

    status_sync_service.sync_statuses(
        post_id=post_id,
        channel_id=channel_id,
        payload_index=0,
        success=True,
        message_id="msg_1"
    )

    loaded = processed_post_repo.load(post_id)
    assert loaded is not None
    assert loaded.post_id == post_id
    assert channel_id in loaded.channel_results

# 3.2
def test_multiple_payloads_all_success(status_sync_service, processed_post_repo):
    post_id = "post_2"
    channel_id = "ch_1"

    status_sync_service.sync_statuses(post_id, channel_id, 0, True, message_id="msg_1")
    status_sync_service.sync_statuses(post_id, channel_id, 1, True, message_id="msg_2")

    loaded = processed_post_repo.load(post_id)

    ch = loaded.channel_results[channel_id]
    assert ch.status == ChannelResultStatus.OK
    assert set(ch.message_ids) == {"msg_1", "msg_2"}

#3.3
def test_partial_status(status_sync_service, processed_post_repo):
    post_id = "post_3"
    channel_id = "ch_1"

    status_sync_service.sync_statuses(post_id, channel_id, 0, True, message_id="msg_1")
    status_sync_service.sync_statuses(post_id, channel_id, 1, False, error="timeout")

    loaded = processed_post_repo.load(post_id)
    ch = loaded.channel_results[channel_id]

    assert ch.status == ChannelResultStatus.PARTIAL
    assert "timeout" == ch.last_error

#3.4
def test_idempotent_payload_update(status_sync_service, processed_post_repo):
    post_id = "post_4"
    channel_id = "ch_1"

    status_sync_service.sync_statuses(post_id, channel_id, 0, False, error="err1")
    status_sync_service.sync_statuses(post_id, channel_id, 0, False, error="err1")

    loaded = processed_post_repo.load(post_id)
    ch = loaded.channel_results[channel_id]

    # payload_index=0 должен быть один
    assert len(ch.payload_results) == 1

#3.5
def test_persistence_across_multiple_saves(status_sync_service, processed_post_repo):
    post_id = "post_5"
    channel_id = "ch_1"

    status_sync_service.sync_statuses(post_id, channel_id, 0, True, message_id="msg_1")
    _ = processed_post_repo.load(post_id)

    status_sync_service.sync_statuses(post_id, channel_id, 1, True, message_id="msg_2")

    loaded = processed_post_repo.load(post_id)
    ch = loaded.channel_results[channel_id]

    assert set(ch.message_ids) == {"msg_1", "msg_2"}
