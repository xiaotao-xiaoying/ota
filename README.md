# STM32 UART OTA Tool

This repository contains a small Python toolchain for learning and testing STM32 UART OTA/IAP updates.

The current protocol sends an `app.bin` file from the PC to an STM32 bootloader over a serial port, writes it to the application flash area, and then asks the bootloader to jump to the app.

## What is included

- `ota_send_app.py` - main PC-side OTA sender.
- `ota_agent.py` - a small learning agent that checks the environment first, then runs OTA only when `--run` is provided.
- `crc16_test.py` - CRC16-CCITT self-test.
- `ota_write_halfword_test.py` - early halfword write test.
- `ota_write_block_test.py` - early block write test.
- `PROJECT_NOTES.md` - personal learning notes and current protocol details.

## Requirements

- Python 3.10+
- `pyserial`
- STM32 bootloader firmware that understands the command protocol below
- A USB-to-TTL adapter connected to the target board UART

Install Python dependency:

```powershell
python -m pip install -r requirements.txt
```

## Default settings

| Item | Value |
| --- | --- |
| Serial port | `COM5` |
| Baudrate | `115200` |
| App start address | `0x08004000` |
| Block size | `128` bytes |
| CRC | CRC16-CCITT, initial value `0xFFFF` |

## Protocol

The PC sends one-byte commands to the bootloader. The bootloader replies with `0x79` when the command succeeds.

| Command | Hex | Meaning |
| --- | --- | --- |
| `HELLO` | `0xA5` | Check whether bootloader is ready |
| `ERASE_APP` | `0xA1` | Erase application flash area |
| `WRITE_HALFWORD` | `0xA2` | Write one halfword, used by early tests |
| `WRITE_BLOCK` | `0xA3` | Write one data block |
| `BOOT_APP` | `0xA4` | Jump to application |

`WRITE_BLOCK` packet format:

```text
A3 + address(4 bytes LE) + length(2 bytes LE) + payload + crc16(2 bytes LE)
```

The CRC is calculated over:

```text
address + length + payload
```

It does not include the command byte `0xA3`.

## Send an app image

Basic usage:

```powershell
python ota_send_app.py COM5 "C:\path\to\app.bin"
```

When the script prints the waiting message, press the board reset button within the timeout window:

```text
waiting for bootloader: press reset within 10s
```

Advanced usage:

```powershell
python ota_send_app.py COM5 "C:\path\to\app.bin" --baudrate 115200 --address 0x08004000 --block-size 128 --hello-timeout 10
```

## Safer dry run through the agent

Check the serial port, sender script, and `app.bin` path without writing flash:

```powershell
python ota_agent.py COM5 "C:\path\to\app.bin"
```

Actually run OTA:

```powershell
python ota_agent.py COM5 "C:\path\to\app.bin" --run
```

## Quick checks

Verify the CRC implementation:

```powershell
python crc16_test.py
```

Expected result:

```text
crc  = 0x29B1
pass
```

## Troubleshooting

- If the serial port cannot be opened, close serial assistant tools that may be occupying the COM port.
- If `HELLO` fails, reset the board while the script is waiting, and confirm the bootloader is flashed correctly.
- If `WRITE_BLOCK` fails, check address range, CRC implementation, flash unlock/erase/write logic, and whether the bootloader expects the same block format.
- If `BOOT_APP` fails, confirm the app is linked to `0x08004000` and that the vector table is valid.

