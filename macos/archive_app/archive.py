from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class ArchivedChat:
    id: int
    title: str
    username: Optional[str]
    is_user: bool
    is_group: bool
    is_channel: bool
    input_peer: object

    @property
    def kind(self) -> str:
        if self.is_user:
            return "личный чат"
        if self.is_group:
            return "группа"
        if self.is_channel:
            return "канал"
        return "чат"

    def label(self) -> str:
        handle = f"  @{self.username}" if self.username else ""
        return f"{self.title or 'без названия'}{handle}  ·  {self.kind}"


def chat_from_dialog(dialog) -> ArchivedChat:
    username = getattr(dialog.entity, "username", None) or None
    return ArchivedChat(
        id=dialog.id,
        title=dialog.title or dialog.name or "",
        username=username,
        is_user=bool(dialog.is_user),
        is_group=bool(dialog.is_group),
        is_channel=bool(dialog.is_channel and not dialog.is_group),
        input_peer=dialog.input_entity,
    )


def require_archived(chats: list[ArchivedChat], dialog_id: int) -> ArchivedChat:
    found = [chat for chat in chats if chat.id == dialog_id]
    if not found:
        raise LookupError("Этого чата нет в архиве. Удаление отменено.")
    if len(found) > 1:
        raise LookupError("В архиве несколько чатов с одним id. Удаление отменено.")
    return found[0]


def deletion_summary(chat: ArchivedChat, revoke: bool) -> str:
    title = chat.title or "без названия"
    if chat.is_user and revoke:
        return (
            f"История личного чата «{title}» будет удалена у вас и у собеседника. "
            "Вернуть её нельзя."
        )
    if chat.is_user:
        return (
            f"История личного чата «{title}» будет удалена только у вас. "
            "У собеседника переписка останется."
        )
    scope = "у всех участников" if revoke else "только у вас"
    return (
        f"История «{title}» ({chat.kind}) будет удалена {scope}. "
        "Само сообщество не удаляется, и приложение из него не выходит. "
        "Сервер может отказать, если для этого чата не хватает прав."
    )
