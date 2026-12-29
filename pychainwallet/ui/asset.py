"""One asset row. QR pane has no scrollbars. Phrase is not held here."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, ScrollableContainer, Vertical
from textual.screen import Screen
from textual.widgets import Footer, Static

from ..walletcore import Holding
from ..walletcore.runtime.journal import log_screen

from ..utils.qr import qr_text
from .header import WalletHeader
from .send import SendScreen


class AssetScreen(Screen):
    BINDINGS = [
        Binding("c", "copy_address", "Copy address"),
        Binding("m", "copy_amount", "Copy amount"),
        Binding("s", "send", "Send"),
        Binding("g", "genqr", "QR"),
        Binding("escape", "back", "Back"),
    ]

    def __init__(self, row: Holding, shown: str | None = None, *,
                 wallet_id: str | int = 0, account_number: int = 1) -> None:
        super().__init__()
        self.row = row
        self.wallet_id = wallet_id
        self.account_number = account_number
        # Shown while the snapshot is empty.
        self._fallback = shown
        self._shown = None
        self._listener = self._on_portfolio

    def compose(self) -> ComposeResult:
        yield WalletHeader()
        yield Static(f"{self.row.symbol} · {self.row.network}", id="title", markup=False)
        # QR pane is not scrollable: a clipped code will not scan.
        with Horizontal(id="top"):
            with ScrollableContainer(id="card"):
                with Vertical(id="details"):
                    yield Static("", id="network", markup=False)
                    yield Static("", id="symbol", markup=False)
                    yield Static("", id="address", markup=False)
                    yield Static("", id="usd", markup=False)
                    yield Static("", id="native", markup=False)
                    yield Static("", id="synced", markup=False)
                    yield Static("", id="branches", markup=False)
            yield Static("", id="qr", markup=False)
        with ScrollableContainer(id="tx-pane"):
            yield Static("Transactions\nnothing", id="tx", markup=False)
        yield Footer()

    def on_mount(self) -> None:
        log_screen("AssetScreen", f"opened {self.row.symbol} {self.row.address}")
        self.portfolio.watch(self._listener)
        self._show_amounts()

    @property
    def portfolio(self):
        return self.app.core.ctx.portfolio

    def on_unmount(self) -> None:
        self.portfolio.unwatch(self._listener)

    def _on_portfolio(self) -> None:
        if self.is_mounted:
            self._show_amounts()

    def _view(self):
        return self.app.core.asset_view(
            self.wallet_id, self.account_number, self.row, self._fallback,
        )

    def _show_amounts(self) -> None:
        view = self._view()
        signature = (view.usd, view.native, view.address, view.branches, view.synced, view.history)
        if signature == self._shown:
            return
        self._shown = signature
        self.query_one("#network", Static).update(f"Network  {self.row.network}")
        self.query_one("#symbol", Static).update(f"Token    {self.row.symbol}")
        self.query_one("#address", Static).update(f"Address  {view.address}")
        self.query_one("#usd", Static).update(f"Dollars  {view.usd}")
        self.query_one("#native", Static).update(f"Amount   {view.native}")
        stamp = self.query_one("#synced", Static)
        if view.synced:
            stamp.display = True
            stamp.update(f"Updated {view.synced}")
        else:
            stamp.display = False
            stamp.update("")
        branches = self.query_one("#branches", Static)
        if view.branches is None:
            branches.display = False
            branches.update("")
        else:
            branches.display = True
            branches.update(view.branches)
        self.query_one("#tx", Static).update(view.history)

    def _copy(self, text: str) -> bool:
        """OSC 52 plus system clipboard. True if the system clipboard accepted the text."""
        self.app.copy_to_clipboard(text)
        return self.app.core.ctx.copy_text(text)

    def _public_address(self) -> str:
        """Public address. Bitcoin: next unused receive address."""
        return self.app.core.public_address(self.row)

    def action_copy_address(self) -> None:
        if self._copy(self._public_address()):
            log_screen("AssetScreen", f"address copied {self.row.symbol}")
            self.notify("Address copied")
            return
        log_screen("AssetScreen", f"address did not reach clipboard, {self.row.symbol}")
        self.notify("Clipboard did not accept the text", severity="error")

    def action_copy_amount(self) -> None:
        bare = self._view().copy_amount
        if not bare:
            self.notify("The amount is not known yet")
            return
        if self._copy(bare):
            log_screen("AssetScreen", f"amount copied {self.row.symbol} {bare}")
            self.notify("Balance copied")
            return
        log_screen("AssetScreen", f"amount did not reach clipboard, {self.row.symbol}")
        self.notify("Clipboard did not accept the text", severity="error")

    def action_genqr(self) -> None:
        qr = self.query_one("#qr", Static)
        picture = qr_text(self._public_address())
        qr.update(picture)
        qr.display = True
        # Height must match the code; CSS 1fr would clip or stretch it.
        self.query_one("#top").styles.height = picture.count("\n") + 1
        log_screen("AssetScreen", f"QR {self.row.symbol}")

    def action_send(self) -> None:
        log_screen("AssetScreen", f"→ push SendScreen {self.row.symbol}")
        self.app.push_screen(SendScreen(self.row, self.wallet_id, self.account_number))

    def action_back(self) -> None:
        log_screen("AssetScreen", "escape → pop")
        self.app.pop_screen()
