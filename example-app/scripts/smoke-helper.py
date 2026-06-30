#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

APP_ID = "com.example.plugin"
APK_DEFAULT = Path(__file__).resolve().parents[1] / "android" / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
DEFAULT_MESSAGE = "Hello MeshLink"
PERMISSIONS = [
    "android.permission.BLUETOOTH_SCAN",
    "android.permission.BLUETOOTH_CONNECT",
    "android.permission.BLUETOOTH_ADVERTISE",
    "android.permission.ACCESS_FINE_LOCATION",
    "android.permission.ACCESS_COARSE_LOCATION",
]
PROMPT_ALLOW_LABELS = (
    "while using the app",
    "only this time",
    "allow",
    "allow while using the app",
)


class SmokeError(RuntimeError):
    pass


@dataclass
class UiState:
    fields: dict[str, str]
    buttons: dict[str, str]
    bounds: dict[str, str]
    texts: dict[str, list[str]]


@dataclass
class DeviceReport:
    serial: str
    status: str = "pending"
    issue: str = ""
    peers_expected: Optional[int] = None
    peers_found: set[str] = field(default_factory=set)
    send_attempts: int = 0
    send_successes: int = 0
    notes: list[str] = field(default_factory=list)


@dataclass
class SendAttempt:
    sender: str
    peer_id: str
    receiver: str = "-"
    status: str = "FAIL"
    note: str = ""


@dataclass
class DiscoveredDevice:
    serial: str
    transport_id: Optional[str] = None


class Device:
    def __init__(self, identifier: str):
        self.identifier = identifier
        if identifier.isdigit():
            self.adb = ["adb", "-t", identifier]
        else:
            self.adb = ["adb", "-s", identifier]

    def run(self, args: list[str], timeout: int = 30, check: bool = False) -> subprocess.CompletedProcess[str]:
        proc = subprocess.run(self.adb + args, capture_output=True, text=True, timeout=timeout)
        if check and proc.returncode != 0:
            raise SmokeError(
                f"[{self.identifier}] command failed: {args} rc={proc.returncode} stdout={proc.stdout.strip()} stderr={proc.stderr.strip()}"
            )
        return proc

    def force_stop(self) -> None:
        self.run(["shell", "am", "force-stop", APP_ID], timeout=20)

    def start_app(self) -> None:
        self.run(["shell", "am", "start", "-n", f"{APP_ID}/.MainActivity"], timeout=30, check=True)

    def install_apk(self, apk: Path) -> None:
        if not apk.exists():
            raise SmokeError(f"APK not found: {apk}")
        self.run(["install", "-r", str(apk)], timeout=300, check=True)

    def grant_permissions(self) -> list[str]:
        failures: list[str] = []
        for permission in PERMISSIONS:
            proc = self.run(["shell", "pm", "grant", APP_ID, permission], timeout=20)
            if proc.returncode != 0:
                failures.append(permission)
        return failures

    def dump_ui(self) -> UiState:
        xml = subprocess.check_output(
            self.adb + ["exec-out", "uiautomator", "dump", "/dev/tty"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        start = xml.find("<?xml")
        end = xml.rfind("</hierarchy>")
        if start == -1 or end == -1:
            raise SmokeError(f"[{self.identifier}] uiautomator dump missing hierarchy markers")
        root = ET.fromstring(xml[start : end + len("</hierarchy>")])
        fields: dict[str, str] = {}
        buttons: dict[str, str] = {}
        bounds: dict[str, str] = {}
        texts: dict[str, list[str]] = {}
        for node in root.iter("node"):
            resource_id = node.attrib.get("resource-id", "")
            text = node.attrib.get("text", "")
            cls = node.attrib.get("class", "")
            node_bounds = node.attrib.get("bounds", "")
            if resource_id in {"permissionState", "runtimeState", "lastAction", "result", "peerId", "payload", "priority"}:
                fields[resource_id] = text
                bounds[resource_id] = node_bounds
            if cls == "android.widget.Button":
                buttons[text] = node_bounds
            if text:
                texts.setdefault(text, []).append(node_bounds)
        return UiState(fields=fields, buttons=buttons, bounds=bounds, texts=texts)

    def tap_bounds(self, bounds: str) -> None:
        match = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
        if not match:
            raise SmokeError(f"[{self.identifier}] cannot parse bounds: {bounds}")
        x1, y1, x2, y2 = map(int, match.groups())
        self.run(["shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2)], timeout=20, check=True)

    def tap_button(self, ui: UiState, label: str) -> None:
        if label not in ui.buttons:
            raise SmokeError(f"[{self.identifier}] button not found: {label}; buttons={list(ui.buttons.keys())}")
        self.tap_bounds(ui.buttons[label])

    def wait_for(self, predicate: Callable[[UiState], bool], timeout_s: int, label: str, interval_s: float = 1.0) -> UiState:
        deadline = time.time() + timeout_s
        last_state: Optional[UiState] = None
        while time.time() < deadline:
            state = self.dump_ui()
            last_state = state
            if predicate(state):
                return state
            time.sleep(interval_s)
        state = last_state or self.dump_ui()
        raise SmokeError(
            f"[{self.identifier}] timed out waiting for {label}; "
            f"last={{permissionState={state.fields.get('permissionState')!r}, runtimeState={state.fields.get('runtimeState')!r}, lastAction={state.fields.get('lastAction')!r}}}; "
            f"buttons={list(state.buttons.keys())[:12]}"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run MeshLink smoke flows against connected adb devices.")
    parser.add_argument("--target", default="29", help="Target device identifier (adb transport id or serial). Default: 29")
    parser.add_argument("--peer", default="1f1dad34", help="Peer device identifier (adb transport id or serial). Default: 1f1dad34")
    parser.add_argument("--message", default=DEFAULT_MESSAGE, help="Payload text to send during pair mode.")
    parser.add_argument("--apk", default=str(APK_DEFAULT), help="Path to the debug APK to install on devices.")
    parser.add_argument("--all-connected", action="store_true", help="Run the multi-device smoke across every connected adb device.")
    parser.add_argument(
        "--devices",
        help="Comma-separated adb serials or transport IDs to include in --all-connected mode.",
    )
    return parser.parse_args()


def parse_device_filter(raw: Optional[str]) -> list[str]:
    if not raw:
        return []
    seen: set[str] = set()
    ordered: list[str] = []
    for item in raw.split(","):
        serial = item.strip()
        if not serial or serial in seen:
            continue
        ordered.append(serial)
        seen.add(serial)
    return ordered


def discover_connected_device_records() -> list[DiscoveredDevice]:
    proc = subprocess.run(["adb", "devices", "-l"], capture_output=True, text=True, timeout=30, check=True)
    records: list[DiscoveredDevice] = []
    seen: set[str] = set()
    for line in proc.stdout.splitlines()[1:]:
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        if state != "device" or serial in seen:
            continue
        transport_id_match = re.search(r"transport_id:(\d+)", line)
        records.append(DiscoveredDevice(serial=serial, transport_id=transport_id_match.group(1) if transport_id_match else None))
        seen.add(serial)
    return records


def discover_connected_devices() -> list[str]:
    return [record.serial for record in discover_connected_device_records()]


def resolve_device_selection(
    selected_serials: Optional[list[str]],
    records: list[DiscoveredDevice],
) -> list[DiscoveredDevice]:
    if not selected_serials:
        return records

    by_serial = {record.serial: record for record in records}
    by_transport = {record.transport_id: record for record in records if record.transport_id}
    chosen: list[DiscoveredDevice] = []
    missing: list[str] = []
    seen: set[str] = set()

    for token in selected_serials:
        record = by_serial.get(token) or by_transport.get(token)
        if record is None:
            missing.append(token)
            continue
        if record.serial in seen:
            continue
        chosen.append(record)
        seen.add(record.serial)

    if missing:
        raise SmokeError(f"Requested device(s) not connected: {', '.join(missing)}")
    return chosen


def device_label(record: DiscoveredDevice) -> str:
    if record.transport_id:
        return f"{record.serial} (t:{record.transport_id})"
    return record.serial


def normalize(text: str) -> str:
    return " ".join(text.split())


def truncate(text: str, limit: int = 72) -> str:
    cleaned = normalize(text)
    if len(cleaned) <= limit:
        return cleaned
    if limit <= 1:
        return cleaned[:limit]
    return cleaned[: limit - 1] + "…"


def format_markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    safe_rows = [[cell.replace("|", "\\|").replace("\n", " ") for cell in row] for row in rows]
    widths = [len(header) for header in headers]
    for row in safe_rows:
        for idx, cell in enumerate(row):
            widths[idx] = max(widths[idx], len(cell))
    header_line = "| " + " | ".join(headers[i].ljust(widths[i]) for i in range(len(headers))) + " |"
    separator = "| " + " | ".join("-" * widths[i] for i in range(len(headers))) + " |"
    lines = [header_line, separator]
    for row in safe_rows:
        lines.append("| " + " | ".join(row[i].ljust(widths[i]) for i in range(len(headers))) + " |")
    return "\n".join(lines)


def base64_payload(message: str) -> str:
    return base64.b64encode(message.encode("utf-8")).decode("ascii")


def peer_ids_from_result(result: str) -> set[str]:
    return set(re.findall(r'"peerId"\s*:\s*"([^"]+)"', result))


def message_received_count(result: str) -> int:
    return len(re.findall(r"\bmessageReceived\b", result))


def result_tail(result: str, limit: int = 240) -> str:
    if len(result) <= limit:
        return result
    return result[-limit:]


def append_issue(report: DeviceReport, issue: str) -> None:
    issue = issue.strip()
    if not issue:
        return
    if report.issue:
        report.issue += f"; {issue}"
    else:
        report.issue = issue


def wait_for_granted(device: Device, ui: UiState, timeout_s: int = 20) -> UiState:
    if "Bluetooth: granted" in ui.fields.get("result", ""):
        return ui

    if "Permissions" not in ui.buttons:
        raise SmokeError(f"[{device.identifier}] permissions tab not found when Bluetooth was not granted")

    device.tap_button(ui, "Permissions")
    time.sleep(1)
    ui = device.dump_ui()

    request_label = "Request Android permissions"
    if request_label not in ui.buttons:
        # The app may already be granted but the result log hasn't refreshed yet.
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            ui = device.dump_ui()
            if "Bluetooth: granted" in ui.fields.get("result", ""):
                return ui
            time.sleep(1)
        raise SmokeError(f"[{device.identifier}] permission request button not found; buttons={list(ui.buttons.keys())}")

    device.tap_button(ui, request_label)

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        ui = device.dump_ui()
        if "Bluetooth: granted" in ui.fields.get("result", ""):
            return ui
        for label in list(ui.buttons.keys()):
            if label.lower() in PROMPT_ALLOW_LABELS:
                device.tap_button(ui, label)
                time.sleep(1)
                break
        time.sleep(1)

    raise SmokeError(f"[{device.identifier}] Bluetooth grant not observed in the live log after requesting permissions")


def create_and_start(device: Device, ui: UiState) -> UiState:
    device.tap_button(ui, "Create runtime")
    ui = device.wait_for(
        lambda s: s.fields.get("runtimeState") == "Configured" or "Configured" in s.fields.get("result", ""),
        timeout_s=10,
        label="runtime configured",
    )
    device.tap_button(ui, "Start")
    ui = device.wait_for(
        lambda s: s.fields.get("runtimeState") == "Running" or s.fields.get("lastAction", "").lower().startswith("start complete"),
        timeout_s=10,
        label="runtime running",
    )
    return ui


def select_peer(device: Device, peer_id: str) -> UiState:
    ui = device.dump_ui()
    if ui.fields.get("peerId", "") == peer_id:
        return ui

    device.tap_button(ui, "Messaging")
    time.sleep(1)
    ui = device.dump_ui()
    if ui.fields.get("peerId", "") == peer_id:
        return ui

    peer_bounds = ui.bounds.get("peerId")
    if not peer_bounds:
        raise SmokeError(f"[{device.identifier}] peer select field not visible on Messaging tab")

    device.tap_bounds(peer_bounds)
    time.sleep(1)
    ui = device.dump_ui()

    if peer_id in ui.texts:
        device.tap_bounds(ui.texts[peer_id][0])
        time.sleep(1)
        ui = device.dump_ui()
    elif peer_id in ui.buttons:
        device.tap_bounds(ui.buttons[peer_id])
        time.sleep(1)
        ui = device.dump_ui()

    if ui.fields.get("peerId", "") != peer_id:
        raise SmokeError(f"[{device.identifier}] peer not selected; peerId field={ui.fields.get('peerId', '')!r}")
    return ui


def wait_for_peer_ids(device: Device, expected_count: int, timeout_s: int = 30) -> tuple[list[str], Optional[str]]:
    deadline = time.time() + timeout_s
    latest: set[str] = set()
    while time.time() < deadline:
        ui = device.dump_ui()
        latest = peer_ids_from_result(ui.fields.get("result", ""))
        if len(latest) >= expected_count:
            return sorted(latest), None
        time.sleep(1)
    issue = f"peer discovery incomplete: found {len(latest)}/{expected_count} peers within {timeout_s}s"
    return sorted(latest), issue


def wait_for_receiver_delivery(
    devices: list[Device],
    sender_serial: str,
    baselines: dict[str, int],
    timeout_s: int = 20,
) -> tuple[str, Optional[str]]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        hits: list[tuple[str, int]] = []
        for device in devices:
            if device.identifier == sender_serial:
                continue
            ui = device.dump_ui()
            current = message_received_count(ui.fields.get("result", ""))
            if current > baselines.get(device.identifier, 0):
                hits.append((device.identifier, current))
        if len(hits) == 1:
            return hits[0][0], None
        if len(hits) > 1:
            return "", f"ambiguous delivery: receivers={', '.join(serial for serial, _ in hits)}"
        time.sleep(1)
    return "", f"messageReceived not observed within {timeout_s}s"


def prepare_device(device: Device, apk: Path) -> DeviceReport:
    report = DeviceReport(serial=device.identifier)
    try:
        device.force_stop()
        device.install_apk(apk)
        grant_failures = device.grant_permissions()
        if grant_failures:
            report.notes.append(f"pm grant failed for {', '.join(grant_failures)}")
        device.start_app()
        ui = device.wait_for(lambda s: bool(s.buttons), timeout_s=30, label="app controls ready")
        ui = wait_for_granted(device, ui)
        ui = create_and_start(device, ui)
        report.status = "ready"
        report.notes.append(f"runtime={ui.fields.get('runtimeState', '')}")
    except SmokeError as exc:
        report.status = "failed"
        append_issue(report, str(exc))
    except Exception as exc:  # pragma: no cover - defensive
        report.status = "failed"
        append_issue(report, f"unexpected error: {exc}")
    return report


def run_pair_mode(target_serial: str, peer_serial: str, apk: Path) -> int:
    target = Device(target_serial)
    peer = Device(peer_serial)
    try:
        for device in (target, peer):
            device.force_stop()
        for device in (peer, target):
            device.install_apk(apk)
            device.grant_permissions()

        peer_ui = peer.start_app()  # type: ignore[assignment]
        _ = peer_ui
        peer_state = peer.wait_for(lambda s: bool(s.buttons), timeout_s=25, label="peer UI ready")
        peer_state = wait_for_granted(peer, peer_state)
        peer_state = create_and_start(peer, peer_state)

        target.start_app()
        target_state = target.wait_for(lambda s: bool(s.buttons), timeout_s=25, label="target UI ready")
        target_state = wait_for_granted(target, target_state)
        target_state = create_and_start(target, target_state)

        peer_ids = peer_ids_from_result(target_state.fields.get("result", ""))
        if not peer_ids:
            raise SmokeError(f"[{target.identifier}] peer did not appear in the live log within 30s")
        peer_id = sorted(peer_ids)[0]

        ui_before_send = select_peer(target, peer_id)
        payload_value = ui_before_send.fields.get("payload") or DEFAULT_MESSAGE
        if not payload_value:
            raise SmokeError(f"[{target.identifier}] payload field is empty on the Messaging tab")

        receiver_baseline = peer.dump_ui().fields.get("result", "")
        receiver_count = message_received_count(receiver_baseline)

        ui_before_send = target.dump_ui()
        target.tap_button(ui_before_send, "Send")
        target.wait_for(
            lambda s: "Sent" in s.fields.get("result", ""),
            timeout_s=10,
            label="sender send result",
        )

        deadline = time.time() + 20
        while time.time() < deadline:
            current = peer.dump_ui().fields.get("result", "")
            if message_received_count(current) > receiver_count:
                break
            time.sleep(1)
        else:
            raise SmokeError(f"[{peer.identifier}] messageReceived not observed within 20s")

        print(f"Pair smoke success: target={target.identifier} peer={peer.identifier} peerId={peer_id}")
        print("Final gate: receiver log contained messageReceived")
        return 0
    except SmokeError as exc:
        print(f"Pair smoke failed: {exc}")
        return 1
    finally:
        for device in (peer, target):
            try:
                device.force_stop()
            except Exception:
                pass


def run_all_connected_mode(apk: Path, selected_serials: Optional[list[str]] = None) -> int:
    discovered_records = discover_connected_device_records()
    if selected_serials:
        selected_records = resolve_device_selection(selected_serials, discovered_records)
        serials = [record.serial for record in selected_records]
    else:
        selected_records = discovered_records
        serials = [record.serial for record in discovered_records]

    if len(serials) < 2:
        raise SmokeError("Need at least two connected adb devices for all-connected smoke")

    records_by_serial = {record.serial: record for record in discovered_records}
    devices = [Device(serial) for serial in serials]
    device_map = {device.identifier: device for device in devices}
    reports: dict[str, DeviceReport] = {}
    attempts: list[SendAttempt] = []

    try:
        print(f"Discovered {len(discovered_records)} connected device(s)", flush=True)
        if selected_serials:
            print(f"Selected subset: {', '.join(device_label(records_by_serial[serial]) for serial in serials)}", flush=True)
        print("Installing and starting the app in parallel...", flush=True)

        with ThreadPoolExecutor(max_workers=min(8, len(devices))) as executor:
            future_map = {executor.submit(prepare_device, device, apk): device.identifier for device in devices}
            for future in as_completed(future_map):
                serial = future_map[future]
                report = future.result()
                reports[serial] = report
                print(f"[{device_label(records_by_serial[serial])}] {report.status.upper()}", flush=True)

        ready_devices = [device_map[serial] for serial, report in reports.items() if report.status == "ready"]
        if not ready_devices:
            raise SmokeError("No device reached the running state")

        expected_peer_count = max(len(ready_devices) - 1, 0)
        print(f"Waiting for each ready device to discover {expected_peer_count} peer(s)...", flush=True)

        for device in ready_devices:
            report = reports[device.identifier]
            peers, issue = wait_for_peer_ids(device, expected_peer_count, timeout_s=30)
            report.peers_found = set(peers)
            report.peers_expected = expected_peer_count
            if issue:
                append_issue(report, issue)
                if report.status == "ready":
                    report.status = "partial"

        print("Sending one message to each discovered peer, one peer at a time...", flush=True)
        for sender in ready_devices:
            sender_report = reports[sender.identifier]
            peer_ids = sorted(sender_report.peers_found)
            if not peer_ids:
                append_issue(sender_report, "no peers discovered; send phase skipped")
                sender_report.status = "partial" if sender_report.status == "ready" else sender_report.status
                continue

            for peer_id in peer_ids:
                sender_report.send_attempts += 1
                baselines = {device.identifier: message_received_count(device.dump_ui().fields.get("result", "")) for device in ready_devices}
                attempt = SendAttempt(sender=sender.identifier, peer_id=peer_id)
                try:
                    select_peer(sender, peer_id)
                    ui = sender.dump_ui()
                    payload_value = ui.fields.get("payload") or DEFAULT_MESSAGE
                    if not payload_value:
                        raise SmokeError(f"[{sender.identifier}] payload field is empty on the Messaging tab")
                    ui_before_send = sender.dump_ui()
                    sender.tap_button(ui_before_send, "Send")
                    sender.wait_for(
                        lambda s: "Sent" in s.fields.get("result", ""),
                        timeout_s=10,
                        label="sender send result",
                    )
                    receiver_serial, delivery_issue = wait_for_receiver_delivery(ready_devices, sender.identifier, baselines, timeout_s=20)
                    if delivery_issue:
                        raise SmokeError(delivery_issue)
                    attempt.receiver = receiver_serial
                    attempt.status = "PASS"
                    sender_report.send_successes += 1
                    print(f"[{device_label(records_by_serial[sender.identifier])} -> {peer_id}] PASS via {device_label(records_by_serial[receiver_serial])}", flush=True)
                except SmokeError as exc:
                    attempt.note = str(exc)
                    append_issue(sender_report, attempt.note)
                    sender_report.status = "partial" if sender_report.status == "ready" else sender_report.status
                    print(f"[{device_label(records_by_serial[sender.identifier])} -> {peer_id}] FAIL: {attempt.note}", flush=True)
                attempts.append(attempt)

        for report in reports.values():
            if report.status == "ready" and report.peers_expected is not None:
                if len(report.peers_found) < report.peers_expected:
                    report.status = "partial"
                elif report.send_attempts and report.send_successes != report.send_attempts:
                    report.status = "partial"
            if report.status == "pending":
                report.status = "failed"

        print()
        print("All-connected smoke report")
        included_count = len(serials)
        ready_count = len(ready_devices)
        success_count = sum(1 for attempt in attempts if attempt.status == "PASS")
        failure_count = sum(1 for attempt in attempts if attempt.status != "PASS")
        print(
            f"Devices discovered: {len(discovered_records)} | Included: {included_count} | Ready: {ready_count} | "
            f"Attempts: {len(attempts)} | Successes: {success_count} | Failures: {failure_count}"
        )
        print()

        summary_rows = []
        for serial in serials:
            report = reports.get(serial, DeviceReport(serial=serial, status="failed", issue="no report"))
            peers_cell = "n/a"
            if report.peers_expected is not None:
                peers_cell = f"{len(report.peers_found)}/{report.peers_expected}"
            sends_cell = f"{report.send_successes}/{report.send_attempts}"
            issue = report.issue or "-"
            summary_rows.append(
                [
                    device_label(records_by_serial[serial]),
                    report.status.upper(),
                    peers_cell,
                    sends_cell,
                    truncate(issue, 80),
                ]
            )
        print("Device summary")
        print(format_markdown_table(["Device", "Status", "Peers", "Sends", "Issue"], summary_rows))

        attempt_rows = []
        for attempt in attempts:
            attempt_rows.append(
                [
                    device_label(records_by_serial[attempt.sender]),
                    truncate(attempt.peer_id, 18),
                    truncate(attempt.receiver, 18),
                    attempt.status,
                    truncate(attempt.note or "-", 96),
                ]
            )
        print()
        print("Send attempts")
        if attempt_rows:
            print(format_markdown_table(["Sender", "Peer", "Receiver", "Result", "Note"], attempt_rows))
        else:
            print("| none |")

        all_success = all(report.status == "ready" and report.send_attempts == report.send_successes and report.issue == "" for report in reports.values())
        return 0 if all_success else 1

    except SmokeError as exc:
        print(f"SMOKE_FAIL {exc}")
        return 1
    finally:
        for device in devices:
            try:
                device.force_stop()
            except Exception:
                pass
        for device in devices:
            try:
                proc = device.run(["shell", "pidof", APP_ID], timeout=20)
                print(f"STOPPED {device.identifier} rc={proc.returncode} pid={proc.stdout.strip()}")
            except Exception:
                pass



def main() -> int:
    args = parse_args()
    apk = Path(args.apk).expanduser().resolve()
    if args.all_connected:
        return run_all_connected_mode(apk, parse_device_filter(args.devices))
    return run_pair_mode(args.target, args.peer, apk)


if __name__ == "__main__":
    raise SystemExit(main())
