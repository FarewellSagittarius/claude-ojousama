# Hardware Buddy (M5StickC PLUS2) — approve from her bubble

The pet can answer Claude's permission requests itself (批准 / 拒绝 on her speech bubble):

| Source | Path |
|---|---|
| Claude Code (terminal) | `PermissionRequest` HTTP hook → `127.0.0.1:47233/permission`, held until you click (≤110 s, then Claude Code shows its own dialog). Install via the tray: 「连接 Claude Code」. |
| Claude Desktop (Cowork / Code) | Desktop → BLE → M5StickC PLUS2 (Hardware Buddy) → USB serial → `app/buddy_serial.py` → pet. Your click goes back the same way. |

Cloud sessions (claude.ai web / phone) have no external approval interface, so they can't be answered here.

## Firmware

Based on [TaoXieSZ/claude-code-buddy](https://github.com/TaoXieSZ/claude-code-buddy) (MIT) at `38fc2a8`,
env `m5stickc-plus2-claude`. `buddy-firmware.patch` adds:

- **USB-serial side channel**: `@prompt {id,tool,hint,msg}`, `@clear {id}`, `@state {total,running,waiting,msg,ble}`
  (on change + every 10 s), `@ack` / `@stale`; accepts `!perm <id> once|deny` and `!ping`.
- **Pairing crash fix**: with the clawd GIFs loaded the internal heap fell to ~9 KB and Bluedroid panicked
  (NULL deep-copy in `btc_gatts` WRITE_EVT) right after `auth ok`. `startBt()` now releases the Classic-BT
  controller memory and starts the controller in BLE-only mode (~43 KB free). Enabling PSRAM
  (`-DBOARD_HAS_PSRAM`) did not work on this board/core (corrupt SPIRAM heap at boot).

```
git clone https://github.com/TaoXieSZ/claude-code-buddy && cd claude-code-buddy && git checkout 38fc2a8
git apply <this repo>/hardware/buddy-firmware.patch
pio run -e m5stickc-plus2-claude -t upload          # set upload_port for your machine
mkdir -p data/characters && cp -r characters/clawd data/characters/
pio run -e m5stickc-plus2-claude -t uploadfs        # without this the stick shows no character
```

## Pairing on Windows

1. Claude Desktop: Help → Troubleshooting → Enable Developer Mode.
2. Windows Settings → Bluetooth & devices → Add device → Bluetooth → `Claude-XXXX`; type the 6-digit
   code shown on the stick (Hardware Buddy itself never pops a passkey box on Windows).
3. Claude Desktop: Developer → Open Hardware Buddy… → Connect.

If it loops `auth FAIL` (keys out of sync): remove the device in Windows, clear the stick's NVS
(`esptool.py --chip esp32 --port COMx erase_region 0x9000 0x5000`), pair again.

## Pet side

`app/local.json` (git-ignored) tells the pet which Python has `pyserial`:

```json
{ "python": "D:\\AI\\buddy\\pio-venv\\Scripts\\python.exe" }
```

Optional `"buddyPort": "COM5"`; otherwise USB-UART bridges (WCH / Silicon Labs) answering `!ping` are probed.
Anything else holding the COM port (serial monitor, `pio upload`) blocks the bridge; it retries every few seconds.
