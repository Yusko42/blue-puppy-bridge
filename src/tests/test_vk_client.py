import pytest
from unittest.mock import Mock

import vk_api

from infrastructure.vk_client import VkClient
from infrastructure import exceptions


# ---------- validate_token ----------

def test_validate_token_valid(mocker):
    vk_api_mock = mocker.patch("vk_api.VkApi")
    session = vk_api_mock.return_value
    api = session.get_api.return_value
    api.users.get.return_value = [{"id": 1}]

    assert VkClient.validate_token("valid_token") is True


def test_validate_token_invalid(mocker):
    vk_api_mock = mocker.patch("vk_api.VkApi")
    session = vk_api_mock.return_value
    api = session.get_api.return_value
    api.users.get.side_effect = vk_api.VkApiError("Invalid access_token")

    assert VkClient.validate_token("bad_token") is False


def test_validate_token_other_error(mocker):
    vk_api_mock = mocker.patch("vk_api.VkApi")
    session = vk_api_mock.return_value
    api = session.get_api.return_value
    api.users.get.side_effect = vk_api.VkApiError("Some other error")

    with pytest.raises(vk_api.VkApiError):
        VkClient.validate_token("token")


# ---------- get_posts_from_vk ----------

def test_get_posts_ok(mocker):
    vk = Mock()
    vk.wall.get.return_value = {
        "response": {
            "items": [{"id": 1}, {"id": 2}]
        }
    }

    client = VkClient.__new__(VkClient)
    client._vk = vk
    client._vk_api_version = "5.199"
    client.log = None

    posts = client.get_posts_from_vk("test_group", 2)

    assert posts == [{"id": 1}, {"id": 2}]


def test_get_posts_api_error(mocker):
    vk = Mock()
    vk.wall.get.return_value = {
        "error": {
            "error_code": 100,
            "error_msg": "Bad request"
        }
    }

    client = VkClient.__new__(VkClient)
    client._vk = vk
    client._vk_api_version = "5.199"
    client.log = None

    with pytest.raises(exceptions.VkApiError):
        client.get_posts_from_vk("group", 5)


def test_get_posts_unexpected_format_logged(mocker):
    logger = Mock()
    vk = Mock()
    vk.wall.get.return_value = "unexpected"

    client = VkClient.__new__(VkClient)
    client._vk = vk
    client._vk_api_version = "5.199"
    client.log = logger

    posts = client.get_posts_from_vk("group", 5)

    assert posts == []
    logger.error.assert_called_once()


# ---------- get_video_from_vk ----------

def test_get_video_highest_quality(mocker):
    vk = Mock()
    vk.video.get.return_value = {
        "response": {
            "items": [
                {
                    "files": {
                        "mp4_240": "low.mp4",
                        "mp4_720": "hd.mp4",
                        "mp4_480": "mid.mp4",
                    }
                }
            ]
        }
    }

    client = VkClient.__new__(VkClient)
    client._vk = vk
    client._vk_api_version = "5.199"

    url = client.get_video_from_vk("1", "2")

    assert url == "hd.mp4"


def test_get_video_no_items(mocker):
    vk = Mock()
    vk.video.get.return_value = {"response": {"items": []}}

    client = VkClient.__new__(VkClient)
    client._vk = vk
    client._vk_api_version = "5.199"

    assert client.get_video_from_vk("1", "2") is None
