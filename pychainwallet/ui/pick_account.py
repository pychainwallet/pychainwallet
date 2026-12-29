"""Account number picker. Numbers start at 1. Does not write the file."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Button, Footer, Input, Static

from .header import WalletHeader

from ..walletcore.runtime.journal import log_screen, log_screen_error


class PickAccountScreen(Screen[int | None]):
    """Returns the number, or None on Escape."""

    BINDINGS = [
        Binding("escape", "cancel", "Back"),
    ]

    def __init__(self, total: int) -> None:
        super().__init__()
        self.total = total

    def compose(self) -> ComposeResult:
        yield WalletHeader()
        yield Static("Account number", id="title")
        yield Static(f"A number from 1 to {self.total}.", id="hint")
        yield Input(placeholder="number", id="number")
        yield Static("", id="error", markup=False)
        yield Button("Done", id="ok", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        log_screen("PickAccountScreen", f"opened, {self.total} accounts")
        self.query_one("#number", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok":
            self._submit()

    def on_input_submitted(self) -> None:
        self._submit()

    def action_cancel(self) -> None:
        log_screen("PickAccountScreen", "escape, account number unchanged")
        self.dismiss(None)

    def _submit(self) -> None:
        raw = self.query_one("#number", Input).value.strip()
        if not raw.isdigit():
            self._error("enter an account number")
            return
        number = int(raw)
        if not 1 <= number <= self.total:
            self._error(f"no account {number}")
            return
        log_screen("PickAccountScreen", f"selected account {number}")
        self.dismiss(number)

    def _error(self, text: str) -> None:
        log_screen_error("PickAccountScreen", f"showing error: {text}")
        self.query_one("#error", Static).update(text)
