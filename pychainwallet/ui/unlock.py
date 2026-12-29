"""Password screen. Password is not logged."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Button, Footer, Input, Static

from ..walletcore import WalletFileError
from ..walletcore.runtime.journal import log_screen, log_screen_error

from .confirm import ConfirmScreen
from .header import WalletHeader
from .wallet_list import WalletListScreen


class UnlockScreen(Screen):
    """Password for wallet.dat."""

    BINDINGS = [
        Binding("escape", "quit", "Quit", priority=True),
        # Not a letter: password input would swallow it.
        Binding("ctrl+n", "new_wallet", "Forgot password", priority=True),
    ]

    def compose(self) -> ComposeResult:
        fresh = not self.app.core.file_exists()
        if fresh:
            title = "Password for a new wallet"
            hint = (
                "Set a password first. It will lock wallet.dat. "
                "Then you can create a wallet. Repeat the password in the second field."
            )
        else:
            title = "Open wallet"
            hint = "Password for wallet.dat."
        yield WalletHeader()
        yield Static(title, id="title")
        yield Static(hint, id="hint")
        yield Input(placeholder="password", password=True, id="password")
        if fresh:
            yield Input(placeholder="password again", password=True, id="again")
        yield Static("", id="error", markup=False)
        yield Button("Continue" if fresh else "Open", id="ok", variant="primary")
        yield Footer()

    def action_quit(self) -> None:
        log_screen("UnlockScreen", "exit")
        self.app.exit()

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        if action == "new_wallet":
            return self.app.core.file_exists()
        return True

    def action_new_wallet(self) -> None:
        """Confirm, then move the current file to trash."""
        if not self.app.core.file_exists():
            return
        self.app.push_screen(
            ConfirmScreen(
                "The wallet cannot be opened without the password. "
                "Move the current file to trash and create a new one?",
                "Create new",
            ),
            self._park,
        )

    def _park(self, agreed: bool | None) -> None:
        if not agreed:
            return
        try:
            self.app.core.park_wallet()
        except WalletFileError as err:
            self._error(str(err))
            return
        log_screen("UnlockScreen", "old file moved to trash, asking for a new password")
        self.app.switch_screen(UnlockScreen())

    def on_mount(self) -> None:
        fresh = not self.app.core.file_exists()
        log_screen("UnlockScreen", "new file" if fresh else "file already exists")
        self.query_one("#password", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok":
            self._submit()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if not self.app.core.file_exists() and event.input.id == "password":
            self.query_one("#again", Input).focus()
            return
        self._submit()

    def _submit(self) -> None:
        secret = self.query_one("#password", Input).value
        try:
            if not self.app.core.file_exists():
                again = self.query_one("#again", Input).value
                if secret == "" or again == "":
                    self._error("password is empty")
                    return
                if secret != again:
                    self._error("passwords do not match")
                    return
                log_screen("UnlockScreen", "creating file, password not logged")
                self.app.core.create_file(secret)
            else:
                if secret == "":
                    self._error("password is empty")
                    return
                log_screen("UnlockScreen", "opening file")
                self.app.core.open_file(secret)
        except WalletFileError as err:
            self._error(str(err))
            return
        log_screen("UnlockScreen", "password accepted, opening list")
        self.app.switch_screen(WalletListScreen())

    def _error(self, text: str) -> None:
        log_screen_error("UnlockScreen", f"showing error: {text}")
        self.query_one("#error", Static).update(text)
