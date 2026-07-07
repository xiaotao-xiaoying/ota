from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


DEFAULT_PORT = "COM5"
SENDER_SCRIPT = "ota_send_app.py"


@dataclass
class State:
    port: str
    bin_path: Path | None
    sender_path: Path
    run: bool
    sender_exists: bool
    bin_exists: bool
    bin_size: int | None


@dataclass
class Decision:
    action: str
    reason: str


def observe(args: argparse.Namespace) -> State:
    sender_path = Path(__file__).with_name(SENDER_SCRIPT)
    bin_path = Path(args.bin_path) if args.bin_path else None

    sender_exists = sender_path.exists()
    bin_exists = bin_path.exists() if bin_path else False
    bin_size = bin_path.stat().st_size if bin_path and bin_exists else None

    return State(
        port=args.port,
        bin_path=bin_path,
        sender_path=sender_path,
        run=args.run,
        sender_exists=sender_exists,
        bin_exists=bin_exists,
        bin_size=bin_size,
    )


def decide(state: State) -> Decision:
    if not state.sender_exists:
        return Decision("stop", f"{SENDER_SCRIPT} was not found")

    if state.bin_path is None:
        return Decision("stop", "app.bin path was not provided")

    if not state.bin_exists:
        return Decision("stop", "app.bin does not exist")

    if state.bin_size == 0:
        return Decision("stop", "app.bin is empty")

    if not state.run:
        return Decision("dry_run", "checks passed; add --run to start OTA")

    return Decision("run_ota", "checks passed; run OTA sender")


def act(decision: Decision, state: State) -> int:
    print_section("observation")
    print(f"port        : {state.port}")
    print(f"sender      : {state.sender_path}")
    print(f"sender ok   : {state.sender_exists}")
    print(f"bin         : {state.bin_path}")
    print(f"bin ok      : {state.bin_exists}")
    print(f"bin size    : {state.bin_size}")

    print_section("decision")
    print(f"action      : {decision.action}")
    print(f"reason      : {decision.reason}")

    if decision.action == "stop":
        print_next_step(decision, state)
        return 1

    if decision.action == "dry_run":
        print_next_step(decision, state)
        return 0

    return run_ota_sender(state)


def run_ota_sender(state: State) -> int:
    assert state.bin_path is not None

    command = [
        sys.executable,
        str(state.sender_path),
        state.port,
        str(state.bin_path),
    ]

    print_section("action")
    print("running ota sender")
    print("press the board reset button when the sender starts waiting")

    result = subprocess.run(command, text=True, capture_output=True)

    if result.stdout:
        print_section("sender stdout")
        print(result.stdout.rstrip())

    if result.stderr:
        print_section("sender stderr")
        print(result.stderr.rstrip())

    print_section("result")
    if result.returncode == 0 and "BOOT_APP: ACK" in result.stdout:
        print("OTA success: app was written and booted")
        return 0

    print("OTA failed")
    print_failure_hint(result.stdout + "\n" + result.stderr)
    return result.returncode or 1


def print_failure_hint(output: str) -> None:
    if "could not open port" in output or "PermissionError" in output:
        print("hint: COM port may be occupied; close serial assistant")
    elif "HELLO failed" in output:
        print("hint: reset was not detected in time, or bootloader is not running")
    elif "ERASE_APP failed" in output:
        print("hint: bootloader received erase command but flash erase failed")
    elif "WRITE_BLOCK" in output:
        print("hint: a block write failed; check CRC, address range, and flash write logic")
    elif "BOOT_APP failed" in output:
        print("hint: app vector table may be invalid or app was linked to the wrong address")
    else:
        print("hint: read the sender output above and match it to the bootloader state")


def print_next_step(decision: Decision, state: State) -> None:
    print_section("next step")

    if decision.action == "dry_run":
        assert state.bin_path is not None
        print("to actually run OTA:")
        print(f'python ota_agent.py {state.port} "{state.bin_path}" --run')
    elif state.bin_path is None:
        print("provide the app.bin path:")
        print(f'python ota_agent.py {state.port} "C:\\path\\to\\app.bin"')
    elif not state.bin_exists:
        print("build the Keil app project first, then pass its Objects\\app.bin path")
    else:
        print("fix the issue above, then run the agent again")


def print_section(title: str) -> None:
    print()
    print(f"== {title} ==")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Minimal OTA agent")
    parser.add_argument("port", nargs="?", default=DEFAULT_PORT)
    parser.add_argument("bin_path", nargs="?")
    parser.add_argument("--run", action="store_true", help="actually run OTA")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    state = observe(args)
    decision = decide(state)
    return act(decision, state)


if __name__ == "__main__":
    raise SystemExit(main())
