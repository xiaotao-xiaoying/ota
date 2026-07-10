import struct
import sys
import time

import serial


PORT = "COM5"
BAUDRATE = 115200

CMD_HELLO = 0xA5
CMD_ERASE_APP = 0xA1
CMD_WRITE_BLOCK = 0xA3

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
    print(f"{action}: ACK")


def main():
    port = sys.argv[1] if len(sys.argv) >= 2 else PORT

    with serial.Serial(port, BAUDRATE, timeout=3) as ser:
        time.sleep(0.2)
        ser.reset_input_buffer()
        ser.reset_output_buffer()

        ser.write(bytes([CMD_HELLO]))
        expect_ack(ser, "HELLO")

        ser.write(bytes([CMD_ERASE_APP]))
        expect_ack(ser, "ERASE_APP")
        time.sleep(1.0)

        address = 0x08004000
        payload = bytes([
            0x11, 0x22, 0x33, 0x44,
            0x55, 0x66, 0x77, 0x88,
            0x99, 0xAA, 0xBB, 0xCC,
            0xDD, 0xEE, 0x12, 0x34,
        ])

        body = struct.pack("<I", address)
        body += struct.pack("<H", len(payload))
        body += payload

        packet = bytes([CMD_WRITE_BLOCK])
        packet += body
        packet += struct.pack("<H", crc16_ccitt(body))

        ser.write(packet)
        expect_ack(ser, f"WRITE_BLOCK 0x{address:08X}, {len(payload)} bytes")


if __name__ == "__main__":
    main()
