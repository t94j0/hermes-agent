"""Discord bot ingress can be scoped independently from human channel access."""

from types import SimpleNamespace

import pytest

from gateway.config import PlatformConfig
from plugins.platforms.discord.adapter import DiscordAdapter, discord


class _Channel:
    def __init__(self, channel_id: int) -> None:
        self.id = channel_id
        self.name = "automation"
        self.guild = SimpleNamespace(id=1, name="Test Server")
        self.parent_id = None


@pytest.fixture
def adapter(monkeypatch: pytest.MonkeyPatch) -> DiscordAdapter:
    for name in (
        "DISCORD_ALLOW_BOTS",
        "DISCORD_BOTS_REQUIRE_INLINE_MENTION",
        "DISCORD_ALLOWED_BOT_USERS",
        "DISCORD_ALLOWED_BOT_CHANNELS",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DISCORD_ALLOW_BOTS", "mentions")
    config = PlatformConfig(
        enabled=True,
        token="***",
        extra={
            "bots_require_inline_mention": True,
            "allowed_bot_users": ["12345"],
            "allowed_bot_channels": ["222"],
        },
    )
    value = DiscordAdapter(config)
    value._client = SimpleNamespace(user=SimpleNamespace(id=99999, bot=True))
    return value


def _message(*, author_id: int = 12345, channel_id: int = 222) -> SimpleNamespace:
    bot = SimpleNamespace(id=author_id, bot=True, name="Automation")
    return SimpleNamespace(
        id=777,
        author=bot,
        channel=_Channel(channel_id),
        content="<@99999> process this event",
        mentions=[SimpleNamespace(id=99999, bot=True)],
        type=discord.MessageType.default,
    )


def test_configured_bot_author_is_admitted(adapter: DiscordAdapter) -> None:
    assert adapter._discord_message_admission(_message(), claim=False)[0] is True


def test_unconfigured_bot_author_is_rejected(adapter: DiscordAdapter) -> None:
    assert (
        adapter._discord_message_admission(
            _message(author_id=54321), claim=False
        )[0]
        is False
    )


def test_configured_bot_channel_is_admitted(adapter: DiscordAdapter) -> None:
    assert adapter._discord_message_admission(_message(), claim=False)[0] is True


def test_unconfigured_bot_channel_is_rejected(adapter: DiscordAdapter) -> None:
    assert (
        adapter._discord_message_admission(
            _message(channel_id=333), claim=False
        )[0]
        is False
    )


def test_string_bot_allowlists_are_supported(adapter: DiscordAdapter) -> None:
    adapter.config.extra["allowed_bot_users"] = "12345, 67890"
    adapter.config.extra["allowed_bot_channels"] = "222, 444"

    assert adapter._discord_message_admission(_message(), claim=False)[0] is True


def test_environment_bot_allowlists_are_supported(
    monkeypatch: pytest.MonkeyPatch,
    adapter: DiscordAdapter,
) -> None:
    adapter.config.extra.pop("allowed_bot_users")
    adapter.config.extra.pop("allowed_bot_channels")
    monkeypatch.setenv("DISCORD_ALLOWED_BOT_USERS", "12345, 67890")
    monkeypatch.setenv("DISCORD_ALLOWED_BOT_CHANNELS", "222, 444")

    assert adapter._discord_message_admission(_message(), claim=False)[0] is True


def test_environment_bot_allowlists_reject_other_bot(
    monkeypatch: pytest.MonkeyPatch,
    adapter: DiscordAdapter,
) -> None:
    adapter.config.extra.pop("allowed_bot_users")
    adapter.config.extra.pop("allowed_bot_channels")
    monkeypatch.setenv("DISCORD_ALLOWED_BOT_USERS", "12345")
    monkeypatch.setenv("DISCORD_ALLOWED_BOT_CHANNELS", "222")

    assert (
        adapter._discord_message_admission(
            _message(author_id=54321), claim=False
        )[0]
        is False
    )
