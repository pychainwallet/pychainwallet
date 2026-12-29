"""Wallet list. Enter on a row arrives as ListView.Selected, not action_open_wallet."""

from __future__ import annotations

import asyncio

from textual.app import ComposeResult
from textual.binding import Binding
from textual.screen import Screen
from textual.widgets import Footer, Label, ListItem, ListView, Static

from ..walletcore import WalletFileError, WalletServiceError
from ..walletcore.api import WalletCard
from ..walletcore.runtime.journal import log_screen

from .header import WalletHeader
from .account import AccountScreen
from .confirm import ConfirmScreen
from .edit import EditScreen
from .phrase import PhraseScreen


class WalletListScreen(Screen):
    BINDINGS = [
        Binding("n", "new_wallet", "Create"),
        Binding("i", "import_wallet", "Import"),
        Binding("r", "rename_wallet", "Rename"),
        Binding("p", "show_phrase", "Phrase"),
        Binding("d", "delete_wallet", "Delete"),
        Binding("enter", "open_wallet", "Open"),
        Binding("q", "quit", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.wallets: list[WalletCard] = []
        # Resume and delete both reload; the lock prevents double append.
        self._reloading = asyncio.Lock()

    def compose(self) -> ComposeResult:
        yield WalletHeader()
        yield Static("Wallets", id="title")
        yield Static("n create · i import · r rename · p phrase · d delete · enter open", id="hint")
        yield Static("No wallets yet. Press n to create one, or i to import a phrase.", id="empty")
        yield Static("", id="error", markup=False)
        yield ListView(id="wallets")
        yield Footer()

    async def on_mount(self) -> None:
        # ListView.clear/append are async.
        log_screen("WalletListScreen", "opened")
        await self.reload()

    async def on_screen_resume(self) -> None:
        log_screen("WalletListScreen", "on top again, reloading list")
        await self.reload()

    async def reload(self) -> None:
        async with self._reloading:
            await self._reload()

    async def _reload(self) -> None:
        log_screen("WalletListScreen", "→ core.list_wallets()")
        try:
            self.wallets = self.app.core.list_wallets()
        except WalletFileError as err:
            self.query_one("#error", Static).update(f"Wallet file: {err}")
            return
        self.query_one("#error", Static).update("")
        self.query_one("#empty", Static).display = not self.wallets
        view = self.query_one(ListView)
        current = view.index or 0
        await view.clear()
        for index, wallet in enumerate(self.wallets):
            text = f"{wallet.name}    {_accounts_label(wallet.accounts)}"
            await view.append(ListItem(Label(text, markup=False), id=f"w{index}"))
        if self.wallets:
            view.index = min(current, len(self.wallets) - 1)

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        log_screen("WalletListScreen", f"ListView.Selected index={event.index}")
        self._open(event.index)

    def action_new_wallet(self) -> None:
        log_screen("WalletListScreen", "key n → push EditScreen(create)")
        self.app.push_screen(EditScreen("create"))

    def action_import_wallet(self) -> None:
        log_screen("WalletListScreen", "key i → push EditScreen(import)")
        self.app.push_screen(EditScreen("import"))

    def _selected(self) -> WalletCard | None:
        index = self.query_one(ListView).index
        if index is None or not 0 <= index < len(self.wallets):
            return None
        return self.wallets[index]

    def action_show_phrase(self) -> None:
        """Confirm, then show the phrase."""
        wallet = self._selected()
        if wallet is None:
            return

        def show(agreed: bool | None) -> None:
            if not agreed:
                return
            log_screen("WalletListScreen", f"key p → phrase {wallet.name}, phrase not logged")
            try:
                phrase = self.app.core.wallet_phrase(wallet.id)
            except (WalletFileError, WalletServiceError) as err:
                self.query_one("#error", Static).update(f"Wallet file: {err}")
                return
            self.app.push_screen(PhraseScreen(phrase, wallet.id, fresh=False))

        self.app.push_screen(ConfirmScreen(
            f"Show the secret phrase of {wallet.name}? Anyone who sees it can take the money.",
            "Show"), show)

    def action_delete_wallet(self) -> None:
        """Confirm, then delete the selected wallet."""
        wallet = self._selected()
        if wallet is None:
            log_screen("WalletListScreen", "key d, list is empty")
            return

        async def delete(agreed: bool | None) -> None:
            if agreed:
                await self._delete(wallet)

        self.app.push_screen(ConfirmScreen(
            f"Delete {wallet.name}? Its phrase will be erased from this computer. "
            "Without your own copy of the phrase the money is lost forever.",
            "Delete"), delete)

    async def _delete(self, wallet: WalletCard) -> None:
        log_screen("WalletListScreen", f"delete {wallet.name}, id={wallet.id}")
        try:
            self.app.core.delete_wallet(wallet.id)
        except WalletFileError as err:
            self.query_one("#error", Static).update(f"Wallet file: {err}")
            return
        await self.reload()

    def action_rename_wallet(self) -> None:
        index = self.query_one(ListView).index
        if index is None or not self.wallets:
            log_screen("WalletListScreen", "key r, list is empty")
            return
        log_screen("WalletListScreen", f"key r → push EditScreen(rename) index={index}")
        self.app.push_screen(EditScreen("rename", self.wallets[index].id))

    def action_open_wallet(self) -> None:
        index = self.query_one(ListView).index
        if index is None:
            return
        self._open(index)

    def _open(self, index: int | None) -> None:
        if index is None or not self.wallets or not 0 <= index < len(self.wallets):
            return
        wallet = self.wallets[index]
        log_screen(
            "WalletListScreen",
            f"→ push AccountScreen({wallet.name}, id={wallet.id})",
        )
        self.app.push_screen(AccountScreen(wallet.id, wallet.last_account))

    def action_quit(self) -> None:
        log_screen("WalletListScreen", "exit")
        self.app.exit()


def _accounts_label(count: int) -> str:
    return f"{count} {_plural_accounts(count)}"


def _plural_accounts(count: int) -> str:
    return "account" if count == 1 else "accounts"
