# pychainwallet

Console HD wallet for Bitcoin, Ethereum, USDT, and TRON. One 12-word phrase can hold several accounts. Addresses match MetaMask, Trust Wallet, and TronLink.

The library underneath is [pychainlib](https://pypi.org/project/pychainlib/).

**Requirements:** Python 3.11, 3.12, or 3.13. Python 3.14 is not supported yet: `coincurve` has no ready-made build for it.

## Check out our [website](https://pychainwallet.com)
there you can download .exe, .deb, .dmg files.

## Screenshots

Main menu

<img src="screenshots/console.png" alt="tokens screen" width="560">

ETH info

<img src="screenshots/console-2.png" alt="eth screen" width="560">

## Install from PyPI

The data file stays in `~/pyChainWallet`, so the current directory does not matter.

### Linux and macOS

```bash
python3 -m venv venv
source venv/bin/activate
pip install pychainwallet
pychainwallet
```

### Windows

```bash
py -m venv venv
venv\Scripts\activate
pip install pychainwallet
pychainwallet
```

The same program also starts with `python -m pychainwallet`.

If you want `pychainwallet` to be available from any folder, put the virtual environment on PATH.

Linux and macOS, bash. Run this from the folder where you created `venv`:

```bash
echo "export PATH=\"$PWD/venv/bin:\$PATH\"" >> ~/.bashrc
source ~/.bashrc
```

Linux and macOS, zsh:

```bash
echo "export PATH=\"$PWD/venv/bin:\$PATH\"" >> ~/.zshrc
source ~/.zshrc
```

Windows PowerShell, current user. Run this from the folder where you created `venv`:

```powershell
$bin = (Resolve-Path .\venv\Scripts).Path
[Environment]::SetEnvironmentVariable("Path", $bin + ";" + [Environment]::GetEnvironmentVariable("Path", "User"), "User")
```

Open a new terminal, then run `pychainwallet` from any folder.

## Install from GitHub

```bash
git clone https://github.com/pychainwallet/pychainwallet.git
cd pychainwallet
python3 -m venv venv
source venv/bin/activate
pip install .
pychainwallet
```

On Windows use `venv\Scripts\activate`. To start the wallet from any folder, add this `venv` to PATH as above.

## First start

1. The wallet creates `~/pyChainWallet` and `~/pyChainWallet/logs`. On Windows the folder is under the user home directory.
2. There is no `wallet.dat` yet, so the wallet asks for a password twice. After that it writes the encrypted file.
3. In the wallet list, `n` creates a wallet and `i` imports a phrase. Create and import accept 12 words only.
4. Write a new phrase on paper. Without it the coins cannot be recovered. Later you can show the phrase with `p`. Showing a phrase and deleting a wallet both ask for confirmation.

On later starts the wallet asks only for the password. One `wallet.dat` can be open in one window. If the wallet is already open, a second start prints `The wallet is already open in another window. Close it and start again.` and exits.

If the password is forgotten, `Ctrl+N` on the password screen does not erase the file. After confirmation the old file moves to `~/pyChainWallet/trash/wallet_DD.MM.YYYY.dat`, and the wallet asks for a password for a new file.

## Keys

| Screen | Keys |
| --- | --- |
| Password | `Ctrl+N` forgot password · `Esc` quit |
| Wallet list | `n` create · `i` import · `r` rename · `p` show phrase · `d` delete · `Enter` open · `q` quit |
| Account | `n` new account · `c` pick account · `Enter` or click opens the coin address · `a` add token · `d` remove an added token · `Esc` back |
| Coin address | `c` copy address · `m` copy amount · `s` send · `g` QR · `Esc` back |
| Send | `Enter` or `Preview` builds the preview · `Confirm` signs and broadcasts · `Esc` back |
| Add token | network `eth` or `tron`, then a ticker such as `AAVE` or `USDD`, or a contract address |

The default table shows BTC, ETH, USDT on Ethereum, TRX, and USDT on TRON. Bitcoin is the whole account: receive and change addresses together. The address on the Bitcoin row is the next unused receive address.

## Send

1. Enter the recipient and the amount. An empty amount sends everything left after the fee.
2. Press `Enter` or `Preview`. The wallet checks the address, then shows where, how much, and the fee. Nothing is signed yet.
3. Press `Confirm` to sign and broadcast. The explorer link appears at once. You can close the form; the send continues.

A token fee is paid in the network coin: Ethereum USDT in ETH, TRC-20 in TRX. The amount field accepts digits and one `.` or `,`.

## Files

| Path | What it is |
| --- | --- |
| `~/pyChainWallet/wallet.dat` | phrases, accounts, last balances and history. Encrypted, mode `0600` |
| `~/pyChainWallet/wallet.dat.lock` | one-window lock |
| `~/pyChainWallet/trash/` | previous `wallet.dat` files moved after a forgotten password |
| `~/pyChainWallet/logs/pychainwallet.log` | console log |
| `~/pyChainWallet/logs/textual.log` | Textual window errors |

`WALLET_LOG=DEV` or `WALLET_LOG=PROD` sets the log mode. `WALLET_LOG_MAX_MB` sets the size limit of one log file.

The backup of the wallet is the phrase on paper, not the file.

## Support the project

If pychainwallet is useful to you, you can support development with a donation:

| Network | Address |
| --- | --- |
| BTC | `bc1q8fwudalqs0fta434ukemwytkq3r7seskfxzh0e` |
| ETH | `0x26e655CA3B88d313aF3e2b1819F7d69443D4a917` |
| TRX or USDT | `TMghhAPd3CBrd5o2UaDLgHxxN8fWfosfuf` |
| XMR | `8AjoTA6RLHs2Lr8DoPLHxTRXhz4mF4AT54EDPEDDYLEPAb2s56kP5nWXhTAPUF9oMUMj3JVKuBeNERx38rqxnp2MMGHQ1bT` |

## License

MIT. See [LICENSE](LICENSE).
