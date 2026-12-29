"""Add-token form. Lookup is queued to the daemon."""

from __future__ import annotations

import asyncio

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Button, Footer, Input, Static

from .header import WalletHeader

from ..walletcore.runtime.journal import log_screen


class AddTokenScreen(Screen):
    """Network and query. Daemon reply goes under the button."""

    BINDINGS = [
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, wallet_id: str, account_number: int) -> None:
        super().__init__()
        self.wallet_id = wallet_id
        self.account_number = account_number
        self._future: asyncio.Future | None = None

    def compose(self) -> ComposeResult:
        yield WalletHeader()
        yield Static("Add token", id="title")
        yield Static(
            "First the network: eth or tron. Then a name from the lookup table "
            "(USDT, USDD, AAVE, …) or a contract address.",
            id="hint",
        )
        yield Input(placeholder="eth or tron", id="network")
        yield Input(placeholder="name or contract address", id="query")
        yield Button("Find", id="find", variant="primary")
        yield Static("", id="status", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        log_screen("AddTokenScreen", f"opened account {self.account_number}")
        self.query_one("#network", Input).focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "find":
            self._start()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "network":
            self.query_one("#query", Input).focus()
            return
        self._start()

    def action_back(self) -> None:
        if self._future is not None and not self._future.done():
            self._future.cancel()
        self.dismiss(False)

    def _start(self) -> None:
        network = self.query_one("#network", Input).value.strip().lower()
        query = self.query_one("#query", Input).value.strip()
        if network in ("btc", "bitcoin"):
            self.query_one("#status", Static).update("Bitcoin has no contract tokens")
            return
        if network not in ("eth", "ethereum", "tron", "trx"):
            self.query_one("#status", Static).update("Enter the network: eth or tron")
            return
        if not query:
            self.query_one("#status", Static).update("Enter a name or a contract address")
            return
        if self._future is not None and not self._future.done():
            return
        log_screen("AddTokenScreen", "token lookup handed to daemon")
        self.query_one("#status", Static).update("Looking up the token…")
        self.query_one("#find", Button).disabled = True
        future: asyncio.Future = asyncio.get_running_loop().create_future()
        self._future = future
        self.app.core.daemon.find_token(
            self.app.path, self.wallet_id, self.account_number, network, query, future,
        )
        self.run_worker(self._wait(future), exclusive=True)

    async def _wait(self, future: asyncio.Future) -> None:
        try:
            kind, text = await future
        except asyncio.CancelledError:
            return
        if not self.is_mounted:
            return
        self.query_one("#find", Button).disabled = False
        if kind == "ok":
            log_screen("AddTokenScreen", "token added")
            self.dismiss(True)
            return
        self.query_one("#status", Static).update(text)
