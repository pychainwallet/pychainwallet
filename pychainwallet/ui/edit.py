"""Create, import, or rename. Core calls are synchronous."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Button, Footer, Input, Static

from .header import WalletHeader

from ..walletcore import WalletFileError, WalletServiceError
from ..walletcore.runtime.journal import log_screen, log_screen_error

from .account import AccountScreen
from .phrase import PhraseScreen


class EditScreen(Screen):
    BINDINGS = [
        Binding("escape", "cancel", "Back"),
    ]

    def __init__(self, mode: str, wallet_id: str | None = None) -> None:
        super().__init__()
        self.mode = mode
        self.wallet_id = wallet_id

    def compose(self) -> ComposeResult:
        titles = {"create": "New wallet", "import": "Import phrase", "rename": "New name"}
        hints = {
            "create": "The name is one word. The wallet is created with 12 words.",
            "import": (
                "The name is one word. The phrase is 12 words. "
                "The created date is required, format DD.MM.YYYY, for example 01.11.2026. "
                "Bitcoin history and the Monero scan start from that date."
            ),
            "rename": "The old phrase and accounts stay. Only the name changes.",
        }
        yield WalletHeader()
        yield Static(titles[self.mode], id="title")
        yield Static(hints[self.mode], id="hint")
        yield Input(placeholder="wallet name", id="name")
        if self.mode == "import":
            yield Input(placeholder="12 words, separated by spaces", id="phrase")
            yield Input(placeholder="DD.MM.YYYY", id="created")
        yield Static("", id="error", markup=False)
        buttons = {"create": "Create", "import": "Import", "rename": "Save"}
        yield Button(buttons[self.mode], id="ok", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        log_screen("EditScreen", f"opened, mode={self.mode}")
        self.query_one("#name", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok":
            log_screen("EditScreen", "Done button")
            self._submit()

    def on_input_submitted(self) -> None:
        log_screen("EditScreen", "Enter in field")
        self._submit()

    def action_cancel(self) -> None:
        log_screen("EditScreen", "escape, closing without saving")
        self.dismiss()

    def _submit(self) -> None:
        name = self.query_one("#name", Input).value
        try:
            if self.mode == "rename":
                self._rename(name)
            elif self.mode == "create":
                self._create(name)
            else:
                self._import(name)
        except WalletFileError as err:
            self._error(f"Wallet file: {err}")
        except WalletServiceError as err:
            self._error(str(err))

    def _create(self, name: str) -> None:
        log_screen("EditScreen", "→ core.create_wallet()")
        phrase, wallet_id = self.app.core.create_wallet(name)
        # switch_screen replaces this window; the list stays underneath.
        log_screen("EditScreen", "phrase created, opening PhraseScreen (phrase not logged)")
        self.app.switch_screen(PhraseScreen(phrase, wallet_id))

    def _import(self, name: str) -> None:
        raw = self.query_one("#phrase", Input).value
        created = self.query_one("#created", Input).value
        log_screen("EditScreen", "→ core.import_wallet()")
        wallet_id = self.app.core.import_wallet(name, raw, created)
        log_screen("EditScreen", f"import done, switch AccountScreen wallet={wallet_id}")
        self.app.switch_screen(AccountScreen(wallet_id))

    def _rename(self, name: str) -> None:
        if self.wallet_id is None:
            raise WalletServiceError("no such wallet")
        log_screen("EditScreen", "→ core.rename_wallet()")
        self.app.core.rename_wallet(self.wallet_id, name)
        log_screen("EditScreen", "name saved, returning to list")
        self.dismiss()

    def _error(self, text: str) -> None:
        log_screen_error("EditScreen", f"showing error: {text}")
        self.query_one("#error", Static).update(text)
