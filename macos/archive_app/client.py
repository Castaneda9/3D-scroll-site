from telethon import TelegramClient, functions
from telethon.errors import (
    ApiIdInvalidError,
    FloodWaitError,
    PasswordHashInvalidError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    RPCError,
    SessionPasswordNeededError,
)

from archive_app.archive import ArchivedChat, chat_from_dialog, require_archived
from archive_app.config import SESSION_PATH, DATA_DIR


def explain_error(exc: Exception) -> str:
    if isinstance(exc, FloodWaitError):
        return f"Telegram просит подождать {exc.seconds} с и повторить."
    if isinstance(exc, ApiIdInvalidError):
        return "Telegram не принял api_id или api_hash."
    if isinstance(exc, PhoneNumberInvalidError):
        return "Номер не принят. Нужен международный формат, например +971501234567."
    if isinstance(exc, PhoneCodeInvalidError):
        return "Код из Telegram неверный."
    if isinstance(exc, PhoneCodeExpiredError):
        return "Код устарел. Запросите новый."
    if isinstance(exc, PasswordHashInvalidError):
        return "Облачный пароль неверный."
    if isinstance(exc, SessionPasswordNeededError):
        return "На аккаунте включена двухэтапная проверка."
    if isinstance(exc, LookupError):
        return str(exc)
    if isinstance(exc, RPCError):
        return f"Telegram ответил: {exc.__class__.__name__}."
    return str(exc) or exc.__class__.__name__


class TelegramSession:
    def __init__(self) -> None:
        self.client: TelegramClient | None = None
        self.phone: str | None = None
        self.phone_code_hash: str | None = None

    async def connect(self, api_id: int, api_hash: str) -> bool:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if self.client is not None:
            await self.client.disconnect()
        self.client = TelegramClient(str(SESSION_PATH), api_id, api_hash)
        await self.client.connect()
        return await self.client.is_user_authorized()

    async def send_code(self, phone: str) -> None:
        sent = await self._client().send_code_request(phone)
        self.phone = phone
        self.phone_code_hash = sent.phone_code_hash

    async def sign_in_code(self, code: str) -> str:
        if not self.phone or not self.phone_code_hash:
            raise RuntimeError("Сначала запросите код.")
        try:
            await self._client().sign_in(
                phone=self.phone,
                code=code.strip(),
                phone_code_hash=self.phone_code_hash,
            )
        except SessionPasswordNeededError:
            return "password"
        return "ok"

    async def sign_in_password(self, password: str) -> None:
        await self._client().sign_in(password=password)

    async def list_archived(self) -> list[ArchivedChat]:
        dialogs = await self._client().get_dialogs(archived=True)
        return [chat_from_dialog(dialog) for dialog in dialogs]

    async def delete_archived(self, dialog_id: int, revoke: bool) -> ArchivedChat:
        chat = require_archived(await self.list_archived(), dialog_id)
        await self._client()(
            functions.messages.DeleteHistoryRequest(
                peer=chat.input_peer,
                max_id=0,
                just_clear=False,
                revoke=revoke,
            )
        )
        return chat

    async def log_out(self) -> None:
        client = self.client
        self.client = None
        self.phone = None
        self.phone_code_hash = None
        if client is not None:
            await client.log_out()

    def _client(self) -> TelegramClient:
        if self.client is None:
            raise RuntimeError("Нет подключения к Telegram.")
        return self.client
