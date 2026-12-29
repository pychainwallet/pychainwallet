"""Textual app root."""

from __future__ import annotations

import sys
from pathlib import Path

from rich.segment import Segments
from rich.traceback import Traceback
from textual.app import App

from .walletcore.api import WalletCore
from .walletcore.context import AppContext
from .walletcore.paths import ensure_data_dir, logs_dir, system_name, wallet_file
from .walletcore.runtime import journal
from .walletcore.runtime.journal import (
    log_screen,
    log_textual_error,
    setup_business_log,
    setup_textual_log,
    trim_logs,
)
from .walletcore.single import AlreadyOpen, InstanceLock

from .clipboard import copy_text
from .ui.style import NIGHT, THEME_NAME
from .ui.unlock import UnlockScreen
from .ui.wallet_list import WalletListScreen

__all__ = ["WalletApp", "main", "setup_business_log", "default_context", "wallet_path"]

_LOG_NAME = "pychainwallet.log"


def wallet_path() -> Path:
    """~/pyChainWallet/wallet.dat."""
    system_name()
    ensure_data_dir()
    return wallet_file()


def default_context() -> AppContext:
    """Live context: real network, system clipboard, password required."""
    return AppContext(copy_text=copy_text)


class WalletApp(App):
    """Root. Tests inject context, store, loader, history. lock=None uses context.require_password."""

    TITLE = "pyChain Wallet"
    CSS_PATH = "ui/style/wallet.tcss"
    # Command palette adds widgets and noise in Textual's internal log.
    ENABLE_COMMAND_PALETTE = False

    def __init__(self, path: Path | None = None, *, context: AppContext | None = None,
                 store=None, loader=None, history=None, lock: bool | None = None) -> None:
        super().__init__()
        # Register before run: wallet.tcss uses $primary, $surface.
        self.register_theme(NIGHT)
        self.theme = THEME_NAME
        self.path = path or wallet_path()
        ctx = context or default_context()
        if loader is not None:
            ctx.loader = _simple_loader(loader)
        if history is not None:
            ctx.history = history
        self.core = WalletCore(self.path, context=ctx, store=store)
        self.ctx = self.core.ctx
        self.daemon = self.core.daemon
        self.lock = self.ctx.require_password if lock is None else lock
        setup_business_log(name=_LOG_NAME)
        setup_textual_log(journal._LOG_DIR or logs_dir())

    def on_mount(self) -> None:
        log_screen("\n\n\n\nWalletApp", f"start, file {self.path.name}")
        self.core.start()
        log_screen(
            "WalletApp",
            "Textual internal log (Prune, Unmount) is off: TEXTUAL_LOG is unset; see pyChainWallet/logs",
        )
        if self.lock:
            self.push_screen(UnlockScreen())
        else:
            self.push_screen(WalletListScreen())

    def _handle_exception(self, error: Exception) -> None:
        """Log type and stack to textual.log. Locals are omitted."""
        log_textual_error("unhandled window error", error)
        super()._handle_exception(error)

    def _fatal_error(self) -> None:
        """Fatal exit without locals. A phrase can be in a frame, and the terminal keeps history."""
        self.bell()
        traceback = Traceback(show_locals=False, width=None)
        self._exit_renderables.append(Segments(self.console.render(traceback, self.console.options)))
        self._close_messages_no_wait()

    async def on_unmount(self) -> None:
        """Cancel daemon tasks and close client sockets."""
        await self.core.stop()
        log_screen("WalletApp", "exit: daemon stopped, clients closed")


def _simple_loader(loader):
    """Adapt loader(rows, put, force=...) used by screen tests."""

    async def adapted(_ctx, rows, put, *, force: bool = False, **_rest):
        await loader(rows, put, force=force)

    return adapted


def main() -> None:
    """Second launch on the same wallet.dat prints AlreadyOpen and exits 1."""
    system_name()
    ensure_data_dir()
    journal._LOG_DIR = logs_dir()
    trim_logs(journal._LOG_DIR)
    path = wallet_file()
    try:
        with InstanceLock(path):
            WalletApp(path).run()
    except AlreadyOpen as err:
        print(err, file=sys.stderr)
        raise SystemExit(1) from None
