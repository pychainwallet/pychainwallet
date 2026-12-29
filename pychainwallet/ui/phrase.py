"""Show the wallet phrase. Phrase is not logged."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Button, Footer, Static

from .header import WalletHeader

from ..walletcore.runtime.journal import log_screen
from .account import AccountScreen


class PhraseScreen(Screen):
    """fresh=True after create; False when requested. Tests read the phrase attribute."""

    BINDINGS = [
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, phrase: str, wallet_id: str, *, fresh: bool = True) -> None:
        super().__init__()
        self.fresh = fresh
        self.phrase = phrase
        self.wallet_id = wallet_id

    def compose(self) -> ComposeResult:
        yield WalletHeader()
        yield Static("Write down the phrase" if self.fresh else "Secret phrase", id="title")
        yield Static(
            "It is already in the wallet file. Keep a copy of your own as well." if self.fresh
            else "Anyone who sees these words can take the money. Do not send them to anyone.",
            id="hint",
        )
        yield Static(self.phrase, id="phrase")
        yield Button("Open wallet" if self.fresh else "Back", id="ok", variant="primary")
        yield Footer()

    def on_mount(self) -> None:
        log_screen(
            "PhraseScreen",
            f"opened, wallet={self.wallet_id}, phrase not logged",
        )

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        # Fresh phrase cannot be dismissed with Escape.
        return not self.fresh if action == "back" else True

    def action_back(self) -> None:
        self.app.pop_screen()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok" and not self.fresh:
            self.action_back()
        elif event.button.id == "ok":
            log_screen(
                "PhraseScreen",
                f"→ switch AccountScreen wallet={self.wallet_id}",
            )
            self.app.switch_screen(AccountScreen(self.wallet_id))
