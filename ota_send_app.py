import struct
import sys
import time
from pathlib import Path

import serial


PORT = "COM5"
BAUDRATE = 115200
APP_ADDR = 0x08004000
BLOCK_SIZE = 128
HELLO_TIMEOUT = 10.0
HELLO_RETRY_INTERVAL = 0.1

DEFAULT_BIN = (
    r"C:\Users\35548\Desktop\学习\02_app_0x08004000"
    r"\2-1STM32工程模板\Objects\app.bin"
)

CMD_HELLO = 0xA5
CMD_ERASE_APP = 0xA1
CMD_WRITE_BLOCK = 0xA3
CMD_BOOT_APP = 0xA4

RSP_ACK = 0x79


def crc16_ccitt(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def expect_ack(ser, action):
    data = ser.read(1)
    if data != bytes([RSP_ACK]):
        got = data.hex(" ").upper() if data else "TIMEOUT"
        raise RuntimeError(f"{action} failed, expected 79, got {got}")


def send_cmd(ser, cmd, action):
    ser.write(bytes([cmd]))
    expect_ack(ser, action)
    print(f"{action}: ACK")


def wait_for_hello(ser):
    deadline = time.monotonic() + HELLO_TIMEOUT
    old_timeout = ser.timeout
    ser.timeout = HELLO_RETRY_INTERVAL

    print(f"waiting for bootloader: press reset within {HELLO_TIMEOUT:.0f}s")

    try:
        while time.monotonic() < deadline:
            ser.reset_input_buffer()
            ser.write(bytes([CMD_HELLO]))

            data = ser.read(1)
            if data == bytes([RSP_ACK]):
                print("HELLO: ACK")
                return

        raise RuntimeError("HELLO failed, bootloader did not answer")
    finally:
        ser.timeout = old_timeout


def write_block(ser, address, payload):
    body = struct.pack("<I", address)
    body += struct.pack("<H", len(payload))
    body += payload
    crc = crc16_ccitt(body)

    packet = bytes([CMD_WRITE_BLOCK])
    packet += body
    packet += struct.pack("<H", crc)

    ser.write(packet)
    expect_ack(ser, f"WRITE_BLOCK 0x{address:08X}, {len(payload)} bytes")


def main():
    port = sys.argv[1] if len(sys.argv) >= 2 else PORT
    bin_path = Path(sys.argv[2]) if len(sys.argv) >= 3 else Path(DEFAULT_BIN)

    image = bin_path.read_bytes()
    if len(image) == 0:
        raise RuntimeError(f"{bin_path} is empty")

    if len(image) % 2:
        image += b"\xFF"

    print(f"port: {port}")
    print(f"bin : {bin_path}")
    print(f"size: {len(image)} bytes")

    with serial.Serial(port, BAUDRATE, timeout=3) as ser:
        time.sleep(0.2)
        ser.reset_input_buffer()
        ser.reset_output_buffer()

        wait_for_hello(ser)
        send_cmd(ser, CMD_ERASE_APP, "ERASE_APP")
        time.sleep(1.0)

        total = len(image)
        for offset in range(0, total, BLOCK_SIZE):
            chunk = image[offset:offset + BLOCK_SIZE]
            write_block(ser, APP_ADDR + offset, chunk)
            print(f"written: {min(offset + len(chunk), total)}/{total}")

        send_cmd(ser, CMD_BOOT_APP, "BOOT_APP")


if __name__ == "__main__":
    main()
