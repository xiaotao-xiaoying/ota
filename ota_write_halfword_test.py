import struct
import sys
import time

import serial


PORT = "COM5"
BAUDRATE = 115200

CMD_HELLO = 0xA5
CMD_ERASE_APP = 0xA1
CMD_WRITE_HALFWORD = 0xA2

RSP_ACK = 0x79


def expect_ack(ser, action):
    data = ser.read(1)
    if data != bytes([RSP_ACK]):
        got = data.hex(" ").upper() if data else "TIMEOUT"
        raise RuntimeError(f"{action} failed, expected 79, got {got}")
    print(f"{action}: ACK")


def main():
    port = sys.argv[1] if len(sys.argv) >= 2 else PORT

    with serial.Serial(port, BAUDRATE, timeout=2) as ser:
        time.sleep(0.2)
        ser.reset_input_buffer()
        ser.reset_output_buffer()

        ser.write(bytes([CMD_HELLO]))
        expect_ack(ser, "HELLO")

        ser.write(bytes([CMD_ERASE_APP]))
        expect_ack(ser, "ERASE_APP")
        time.sleep(1.0)

        address = 0x08004000
        value = 0x1234
        packet = bytes([CMD_WRITE_HALFWORD])
        packet += struct.pack("<I", address)
        packet += struct.pack("<H", value)

        ser.write(packet)
        expect_ack(ser, f"WRITE_HALFWORD 0x{address:08X}=0x{value:04X}")


if __name__ == "__main__":
    main()
