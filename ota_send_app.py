import argparse
import struct
import time
from pathlib import Path

import serial


DEFAULT_PORT = "COM5"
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


def wait_for_hello(ser, timeout=HELLO_TIMEOUT, retry_interval=HELLO_RETRY_INTERVAL):
    deadline = time.monotonic() + timeout
    old_timeout = ser.timeout
    ser.timeout = retry_interval

    print(f"waiting for bootloader: press reset within {timeout:.0f}s")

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


def parse_args():
    parser = argparse.ArgumentParser(
        description="Send an STM32 app.bin image to the bootloader over UART."
    )
    parser.add_argument(
        "port",
        nargs="?",
        default=DEFAULT_PORT,
        help=f"serial port, default: {DEFAULT_PORT}",
    )
    parser.add_argument(
        "bin_path",
        nargs="?",
        default=DEFAULT_BIN,
        help="path to app.bin",
    )
    parser.add_argument(
        "--baudrate",
        type=int,
        default=BAUDRATE,
        help=f"serial baudrate, default: {BAUDRATE}",
    )
    parser.add_argument(
        "--address",
        type=lambda value: int(value, 0),
        default=APP_ADDR,
        help=f"app flash start address, default: 0x{APP_ADDR:08X}",
    )
    parser.add_argument(
        "--block-size",
        type=int,
        default=BLOCK_SIZE,
        help=f"write block size in bytes, default: {BLOCK_SIZE}",
    )
    parser.add_argument(
        "--hello-timeout",
        type=float,
        default=HELLO_TIMEOUT,
        help=f"seconds to wait for bootloader hello, default: {HELLO_TIMEOUT}",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    port = args.port
    bin_path = Path(args.bin_path)

    image = bin_path.read_bytes()
    if len(image) == 0:
        raise RuntimeError(f"{bin_path} is empty")

    if len(image) % 2:
        image += b"\xFF"

    print(f"port: {port}")
    print(f"baud: {args.baudrate}")
    print(f"addr: 0x{args.address:08X}")
    print(f"bin : {bin_path}")
    print(f"size: {len(image)} bytes")

    with serial.Serial(port, args.baudrate, timeout=3) as ser:
        time.sleep(0.2)
        ser.reset_input_buffer()
        ser.reset_output_buffer()

        wait_for_hello(ser, timeout=args.hello_timeout)
        send_cmd(ser, CMD_ERASE_APP, "ERASE_APP")
        time.sleep(1.0)

        total = len(image)
        for offset in range(0, total, args.block_size):
            chunk = image[offset:offset + args.block_size]
            write_block(ser, args.address + offset, chunk)
            print(f"written: {min(offset + len(chunk), total)}/{total}")

        send_cmd(ser, CMD_BOOT_APP, "BOOT_APP")


if __name__ == "__main__":
    main()
