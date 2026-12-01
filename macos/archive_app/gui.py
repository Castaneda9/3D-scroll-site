import asyncio
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from archive_app.archive import ArchivedChat, deletion_summary
from archive_app.client import TelegramSession, explain_error
from archive_app.config import load_config, parse_api_id, save_config


class Runner:
    def __init__(self, ui: tk.Misc) -> None:
        self.ui = ui
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self._run, name="telegram", daemon=True).start()

    def _run(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def call(self, coro, on_ok, on_err) -> None:
        future = asyncio.run_coroutine_threadsafe(coro, self.loop)

        def done(finished) -> None:
            try:
                result = finished.result()
            except Exception as exc:
                self.ui.after(0, lambda: on_err(exc))
            else:
                self.ui.after(0, lambda: on_ok(result))

        future.add_done_callback(done)


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Архив Telegram")
        self.geometry("560x640")
        self.minsize(480, 560)
        self.session = TelegramSession()
        self.runner = Runner(self)
        self.chats: list[ArchivedChat] = []
        self._build()
        self.after(100, self._boot)

    def _build(self) -> None:
        self.status = tk.StringVar(value="Подключение…")
        self.revoke = tk.BooleanVar(value=False)

        self.credentials = ttk.Frame(self, padding=16)
        self.login = ttk.Frame(self, padding=16)
        self.main = ttk.Frame(self, padding=16)
        self._build_credentials()
        self._build_login()
        self._build_main()

        ttk.Label(self, textvariable=self.status, padding=(16, 0, 16, 12), wraplength=520).pack(
            side=tk.BOTTOM, fill=tk.X
        )

    def _build_credentials(self) -> None:
        saved = load_config()
        ttk.Label(self.credentials, text="Данные приложения с my.telegram.org").pack(anchor=tk.W)
        ttk.Label(
            self.credentials,
            text="Они сохраняются только в config.json на этом компьютере.",
            wraplength=500,
        ).pack(anchor=tk.W, pady=(0, 12))
        self.api_id = tk.StringVar(value=saved["api_id"])
        self.api_hash = tk.StringVar(value=saved["api_hash"])
        ttk.Label(self.credentials, text="api_id").pack(anchor=tk.W)
        ttk.Entry(self.credentials, textvariable=self.api_id).pack(fill=tk.X, pady=(0, 8))
        ttk.Label(self.credentials, text="api_hash").pack(anchor=tk.W)
        ttk.Entry(self.credentials, textvariable=self.api_hash, show="•").pack(fill=tk.X, pady=(0, 12))
        ttk.Button(self.credentials, text="Сохранить и подключиться", command=self._save_credentials).pack(anchor=tk.W)

    def _build_login(self) -> None:
        ttk.Label(self.login, text="Вход в ваш аккаунт").pack(anchor=tk.W)
        ttk.Label(
            self.login,
            text="Код придёт в официальный Telegram. Бот не нужен. Сессия останется на этом Mac.",
            wraplength=500,
        ).pack(anchor=tk.W, pady=(0, 12))
        self.phone = tk.StringVar()
        self.code = tk.StringVar()
        self.password = tk.StringVar()
        ttk.Label(self.login, text="Телефон").pack(anchor=tk.W)
        ttk.Entry(self.login, textvariable=self.phone).pack(fill=tk.X, pady=(0, 8))
        ttk.Button(self.login, text="Прислать код", command=self._send_code).pack(anchor=tk.W, pady=(0, 8))
        ttk.Label(self.login, text="Код").pack(anchor=tk.W)
        ttk.Entry(self.login, textvariable=self.code).pack(fill=tk.X, pady=(0, 8))
        ttk.Button(self.login, text="Войти", command=self._sign_in_code).pack(anchor=tk.W, pady=(0, 8))
        ttk.Label(self.login, text="Облачный пароль, если он включён").pack(anchor=tk.W)
        ttk.Entry(self.login, textvariable=self.password, show="•").pack(fill=tk.X, pady=(0, 8))
        ttk.Button(self.login, text="Подтвердить пароль", command=self._sign_in_password).pack(anchor=tk.W)

    def _build_main(self) -> None:
        ttk.Label(self.main, text="Архив").pack(anchor=tk.W)
        ttk.Label(
            self.main,
            text="Секретные чаты официального приложения сюда не попадают: они не хранятся в облаке.",
            wraplength=500,
        ).pack(anchor=tk.W, pady=(0, 8))
        self.listbox = tk.Listbox(self.main, activestyle="dotbox")
        self.listbox.pack(fill=tk.BOTH, expand=True, pady=(0, 8))
        ttk.Checkbutton(
            self.main,
            text="Удалить историю и у собеседника (личный чат)",
            variable=self.revoke,
        ).pack(anchor=tk.W, pady=(0, 8))
        buttons = ttk.Frame(self.main)
        buttons.pack(fill=tk.X)
        ttk.Button(buttons, text="Обновить", command=self._refresh).pack(side=tk.LEFT)
        ttk.Button(buttons, text="Удалить выбранный чат", command=self._delete).pack(side=tk.LEFT, padx=8)
        ttk.Button(buttons, text="Выйти из этой сессии", command=self._logout).pack(side=tk.RIGHT)

    def _show(self, frame: ttk.Frame) -> None:
        for item in (self.credentials, self.login, self.main):
            item.pack_forget()
        frame.pack(fill=tk.BOTH, expand=True)

    def _boot(self) -> None:
        saved = load_config()
        if not saved["api_id"] or not saved["api_hash"]:
            self.status.set("Введите api_id и api_hash.")
            self._show(self.credentials)
            return
        self._connect(saved["api_id"], saved["api_hash"])

    def _save_credentials(self) -> None:
        try:
            parse_api_id(self.api_id.get())
        except ValueError as exc:
            self.status.set(str(exc))
            return
        if not self.api_hash.get().strip():
            self.status.set("Нужен api_hash.")
            return
        save_config(self.api_id.get(), self.api_hash.get())
        self._connect(self.api_id.get(), self.api_hash.get())

    def _connect(self, api_id: str, api_hash: str) -> None:
        self.status.set("Подключение к Telegram…")
        try:
            parsed = parse_api_id(api_id)
        except ValueError as exc:
            self.status.set(str(exc))
            self._show(self.credentials)
            return

        def ok(authorized: bool) -> None:
            if authorized:
                self.status.set("Вход выполнен. Загружаю архив…")
                self._show(self.main)
                self._refresh()
            else:
                self.status.set("Сессии ещё нет. Войдите по номеру телефона.")
                self._show(self.login)

        self.runner.call(self.session.connect(parsed, api_hash.strip()), ok, self._fail)

    def _send_code(self) -> None:
        phone = self.phone.get().strip()
        if not phone:
            self.status.set("Введите номер телефона.")
            return
        self.status.set("Запрашиваю код…")
        self.runner.call(self.session.send_code(phone), lambda _: self.status.set("Код отправлен в Telegram."), self._fail)

    def _sign_in_code(self) -> None:
        code = self.code.get().strip()
        if not code:
            self.status.set("Введите код.")
            return
        self.status.set("Проверяю код…")

        def ok(result: str) -> None:
            if result == "password":
                self.status.set("Нужен облачный пароль двухэтапной проверки.")
                return
            self.status.set("Вход выполнен. Загружаю архив…")
            self.password.set("")
            self._show(self.main)
            self._refresh()

        self.runner.call(self.session.sign_in_code(code), ok, self._fail)

    def _sign_in_password(self) -> None:
        password = self.password.get()
        if not password:
            self.status.set("Введите облачный пароль.")
            return
        self.status.set("Проверяю облачный пароль…")

        def ok(_result) -> None:
            self.password.set("")
            self.status.set("Вход выполнен. Загружаю архив…")
            self._show(self.main)
            self._refresh()

        self.runner.call(self.session.sign_in_password(password), ok, self._fail)

    def _refresh(self) -> None:
        self.status.set("Загружаю архив…")

        def ok(chats: list[ArchivedChat]) -> None:
            self.chats = chats
            self.listbox.delete(0, tk.END)
            for chat in chats:
                self.listbox.insert(tk.END, chat.label())
            if chats:
                self.status.set(f"В архиве {len(chats)}.")
            else:
                self.status.set("Архив пуст.")

        self.runner.call(self.session.list_archived(), ok, self._fail)

    def _selected(self) -> ArchivedChat | None:
        selection = self.listbox.curselection()
        if not selection:
            self.status.set("Сначала выберите чат в списке.")
            return None
        index = selection[0]
        if index >= len(self.chats):
            self.status.set("Список устарел. Нажмите «Обновить».")
            return None
        return self.chats[index]

    def _delete(self) -> None:
        chat = self._selected()
        if chat is None:
            return
        revoke = bool(self.revoke.get()) and chat.is_user
        warning = deletion_summary(chat, revoke)
        if self.revoke.get() and not chat.is_user:
            warning += " Галочка про удаление у собеседника для группы и канала не применяется."
        if not messagebox.askokcancel("Удалить чат", warning, parent=self):
            self.status.set("Удаление отменено.")
            return
        self.status.set("Удаляю…")

        def ok(deleted: ArchivedChat) -> None:
            self.status.set(f"Удалено у вас: {deleted.title or 'чат'}.")
            self._refresh()

        self.runner.call(self.session.delete_archived(chat.id, revoke), ok, self._fail)

    def _logout(self) -> None:
        if not messagebox.askokcancel(
            "Выход",
            "Будет завершена только сессия этого приложения. Официальный Telegram на других устройствах останется.",
            parent=self,
        ):
            return
        self.status.set("Выхожу…")

        def ok(_result) -> None:
            self.chats = []
            self.listbox.delete(0, tk.END)
            self.status.set("Сессия этого приложения завершена.")
            self._show(self.login)

        self.runner.call(self.session.log_out(), ok, self._fail)

    def _fail(self, exc: Exception) -> None:
        self.status.set(explain_error(exc))


def run() -> None:
    App().mainloop()
