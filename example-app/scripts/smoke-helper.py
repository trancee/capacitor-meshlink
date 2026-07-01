#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional
import threading

APP_ID = "com.example.plugin"
APK_DEFAULT = Path(__file__).resolve().parents[1] / "android" / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk"
REPORTS_DIR = Path(__file__).resolve().parents[1] / "reports"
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
    clickable_texts: dict[str, list[str]]
    checked_texts: dict[str, list[str]]
    descriptions: dict[str, list[str]]


@dataclass
class DeviceReport:
    serial: str
    status: str = "pending"
    issue: str = ""
    peers_expected: Optional[int] = None
    peers_found: set[str] = field(default_factory=set)
    send_attempts: int = 0
    send_successes: int = 0
    discovery_baseline: str = ""
    notes: list[str] = field(default_factory=list)


@dataclass
class SendAttempt:
    sender: str
    peer_id: str
    receiver: str = "-"
    status: str = "FAIL"
    note: str = ""
    trace: str = ""
    receiver_trace: str = ""
    peer_kind: str = ""


@dataclass
class DiscoveredDevice:
    serial: str
    transport_id: Optional[str] = None
    raw_line: str = ""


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

    def dump_ui_xml(self) -> str:
        last_error: Optional[str] = None
        for attempt in range(3):
            try:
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
                return xml[start : end + len("</hierarchy>")]
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired, SmokeError) as exc:
                last_error = str(exc)
                if attempt < 2:
                    time.sleep(0.5 * (attempt + 1))
                    continue
        raise SmokeError(f"[{self.identifier}] uiautomator dump failed after 3 attempts: {last_error or 'unknown error'}")

    def dump_ui(self) -> UiState:
        return parse_ui_xml(self.dump_ui_xml(), self.identifier)

    def tap_bounds(self, bounds: str, x_ratio: float = 0.5, y_ratio: float = 0.5) -> None:
        match = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
        if not match:
            raise SmokeError(f"[{self.identifier}] cannot parse bounds: {bounds}")
        x1, y1, x2, y2 = map(int, match.groups())
        x = int(x1 + (x2 - x1) * x_ratio)
        y = int(y1 + (y2 - y1) * y_ratio)
        self.run(["shell", "input", "tap", str(x), str(y)], timeout=20, check=True)

    def tap_button(self, ui: UiState, label: str) -> None:
        bounds = find_control_bounds(ui, label)
        if not bounds:
            raise SmokeError(
                f"[{self.identifier}] control not found: {label}; buttons={list(ui.buttons.keys())}; "
                f"clickable={list(ui.clickable_texts.keys())}; checked={list(ui.checked_texts.keys())}; "
                f"texts={list(ui.texts.keys())}; descriptions={list(ui.descriptions.keys())}"
            )
        self.tap_bounds(bounds)

    def wait_for(self, predicate: Callable[[UiState], bool], timeout_s: int, label: str, interval_s: float = 1.0) -> UiState:
        deadline = time.time() + timeout_s
        last_state: Optional[UiState] = None
        last_error: Optional[str] = None
        while time.time() < deadline:
            try:
                state = self.dump_ui()
            except SmokeError as exc:
                last_error = str(exc)
                time.sleep(interval_s)
                continue
            last_state = state
            if predicate(state):
                return state
            time.sleep(interval_s)
        state = last_state or self.dump_ui()
        raise SmokeError(
            f"[{self.identifier}] timed out waiting for {label}; "
            f"last_error={last_error!r}; "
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
    parser.add_argument("--peer-chooser-dump", action="store_true", help="Run a peer chooser diagnostic dump on the target/peer pair.")
    parser.add_argument(
        "--devices",
        help="Comma-separated adb serials or transport IDs to include in --all-connected mode.",
    )
    parser.add_argument(
        "--include-remote",
        action="store_true",
        help="Include non-USB devices (wireless, ADB-tls, emulators) in --all-connected mode.",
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
        records.append(
            DiscoveredDevice(
                serial=serial,
                transport_id=transport_id_match.group(1) if transport_id_match else None,
                raw_line=line,
            )
        )
        seen.add(serial)
    return records


def discover_connected_devices() -> list[str]:
    return [record.serial for record in discover_connected_device_records()]


def is_usb_connected(record: DiscoveredDevice) -> bool:
    return "usb:" in record.raw_line


def all_control_labels(ui: UiState) -> list[str]:
    labels: list[str] = []
    for mapping in (ui.buttons, ui.clickable_texts, ui.checked_texts, ui.texts, ui.descriptions):
        labels.extend(mapping.keys())
    return list(dict.fromkeys(labels))


def find_control_bounds(ui: UiState, label: str) -> str:
    target = normalize(label).casefold()
    if not target:
        return ""

    def coerce_bounds(value: list[str] | str) -> str:
        if isinstance(value, list):
            return best_bounds(value)
        return value

    mappings = (ui.buttons, ui.clickable_texts, ui.checked_texts, ui.texts, ui.descriptions)
    for mapping in mappings:
        bounds = mapping.get(label)
        if bounds:
            return coerce_bounds(bounds)

    for mapping in mappings:
        for candidate, bounds in mapping.items():
            if normalize(candidate).casefold() == target and bounds:
                return coerce_bounds(bounds)
    return ""


def permission_granted(ui: UiState) -> bool:
    fields = (
        ui.fields.get("permissionState", ""),
        ui.fields.get("result", ""),
    )
    return any("granted" in normalize(value).casefold() for value in fields)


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


def parse_ui_xml(xml: str, identifier: str) -> UiState:
    root = ET.fromstring(xml)
    fields: dict[str, str] = {}
    buttons: dict[str, str] = {}
    bounds: dict[str, str] = {}
    texts: dict[str, list[str]] = {}
    clickable_texts: dict[str, list[str]] = {}
    checked_texts: dict[str, list[str]] = {}
    descriptions: dict[str, list[str]] = {}
    for node in root.iter("node"):
        resource_id = node.attrib.get("resource-id", "")
        text = node.attrib.get("text", "")
        content_desc = node.attrib.get("content-desc", "")
        cls = node.attrib.get("class", "")
        clickable = node.attrib.get("clickable", "") == "true"
        node_bounds = node.attrib.get("bounds", "")
        if resource_id in {"permissionState", "runtimeState", "lastAction", "result", "peerId", "payload", "priority"}:
            fields[resource_id] = text
            bounds[resource_id] = node_bounds
        if cls == "android.widget.Button":
            buttons[text] = node_bounds
        if text:
            texts.setdefault(text, []).append(node_bounds)
            if clickable:
                clickable_texts.setdefault(text, []).append(node_bounds)
            if cls == "android.widget.CheckedTextView":
                checked_texts.setdefault(text, []).append(node_bounds)
        if content_desc:
            descriptions.setdefault(content_desc, []).append(node_bounds)
    return UiState(fields=fields, buttons=buttons, bounds=bounds, texts=texts, clickable_texts=clickable_texts, checked_texts=checked_texts, descriptions=descriptions)


def format_node_summary(node: ET.Element) -> str:
    parts = [node.attrib.get("class", "node")]
    for key, label in (
        ("resource-id", "id"),
        ("text", "text"),
        ("content-desc", "desc"),
        ("bounds", "bounds"),
        ("clickable", "clickable"),
        ("focusable", "focusable"),
        ("enabled", "enabled"),
        ("selected", "selected"),
        ("checked", "checked"),
    ):
        value = node.attrib.get(key, "")
        if value:
            parts.append(f"{label}={value!r}")
    return " ".join(parts)


def format_node_tree(xml: str) -> str:
    root = ET.fromstring(xml)
    lines: list[str] = []

    def walk(node: ET.Element, depth: int) -> None:
        lines.append(f"{'  ' * depth}{format_node_summary(node)}")
        for child in node:
            if child.tag == "node":
                walk(child, depth + 1)

    for child in root:
        if child.tag == "node":
            walk(child, 0)
    return "\n".join(lines)


def normalize(text: str) -> str:
    return " ".join(text.split())


def truncate(text: str, limit: int = 72) -> str:
    cleaned = normalize(text)
    if len(cleaned) <= limit:
        return cleaned
    if limit <= 1:
        return cleaned[:limit]
    return cleaned[: limit - 1] + "…"


def bounds_area(bounds: str) -> int:
    match = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds)
    if not match:
        return -1
    x1, y1, x2, y2 = map(int, match.groups())
    return max(0, (x2 - x1) * (y2 - y1))


def best_bounds(bounds_list: list[str]) -> str:
    chosen = ""
    chosen_area = -1
    for candidate in bounds_list:
        area = bounds_area(candidate)
        if area > chosen_area:
            chosen = candidate
            chosen_area = area
    return chosen


def smallest_bounds(bounds_list: list[str]) -> str:
    chosen = ""
    chosen_area = sys.maxsize
    for candidate in bounds_list:
        area = bounds_area(candidate)
        if 0 <= area < chosen_area:
            chosen = candidate
            chosen_area = area
    return chosen or best_bounds(bounds_list)


def messaging_tab_snapshot(ui: UiState, sender: str, peer_id: str, attempt_index: int) -> str:
    visible_texts = [text for text in sorted(ui.texts.keys()) if text not in {"Setup", "Permissions", "Messaging", "Send", "Forget", "Battery", "Clear"}]
    visible_descriptions = [text for text in sorted(ui.descriptions.keys()) if text not in visible_texts]
    return (
        f"attempt={attempt_index}; sender={sender}; peer={peer_id}; "
        f"peerId={ui.fields.get('peerId', '')!r}; payload={truncate(ui.fields.get('payload', ''), 40)!r}; "
        f"peerBounds={'yes' if 'peerId' in ui.bounds else 'no'}; "
        f"buttons={list(ui.buttons.keys())[:10]}; texts={visible_texts[:10]}; descriptions={visible_descriptions[:10]}"
    )


def write_report_artifact(name: str, content: str) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / name
    if path.exists():
        stem = path.stem
        suffix = path.suffix
        counter = 1
        while True:
            candidate = REPORTS_DIR / f"{stem}-{counter}{suffix}"
            if not candidate.exists():
                path = candidate
                break
            counter += 1
    path.write_text(content, encoding="utf-8")
    return path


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


PEER_EVENT_LINE_RE = re.compile(r'^\[\d{1,2}:\d{2}:\d{2}\]\s+(peerEvent|peerFound|peerStateChanged|peerLost)\s*$')


def peer_states_from_result(result: str) -> dict[str, str]:
    active: dict[str, str] = {}
    current_event: Optional[str] = None
    block: list[str] = []

    def flush() -> None:
        nonlocal current_event, block
        if not current_event or not block:
            current_event = None
            block = []
            return

        event_name = current_event
        payload_text = "\n".join(block).strip()
        current_event = None
        block = []
        if not payload_text.startswith("{") or not payload_text.endswith("}"):
            return
        try:
            payload = json.loads(payload_text)
        except json.JSONDecodeError:
            return

        peer_id = payload.get("peerId")
        kind = payload.get("kind")
        state = payload.get("state")
        if not isinstance(peer_id, str) or not peer_id:
            return

        if event_name == "peerLost" or kind == "Lost":
            active.pop(peer_id, None)
        elif event_name in {"peerEvent", "peerFound", "peerStateChanged"} and isinstance(state, str):
            if state == "CONNECTED":
                active[peer_id] = state
            elif state == "DISCONNECTED":
                active.pop(peer_id, None)

    for line in result.splitlines():
        match = PEER_EVENT_LINE_RE.match(line.strip())
        if match:
            flush()
            current_event = match.group(1)
            continue
        if current_event is not None:
            block.append(line)

    flush()
    return active


def peer_ids_from_result(result: str) -> set[str]:
    return set(peer_states_from_result(result))


STATIC_UI_TEXTS = {
    "ACTION",
    "BLUETOOTH",
    "Clear",
    "Create runtime",
    "Forget",
    "Log.",
    "Live",
    "Messaging",
    "No peers yet",
    "Permissions",
    "Pause",
    "Ready. Interact above and the latest events will appear here.",
    "Resume",
    "Runtime config",
    "Send",
    "Select a peer",
    "Setup",
    "Start",
    "Stop",
}
TEMPORARY_PEER_PREFIXES = ("bt-", "cb-")


def looks_like_peer_id(text: str) -> bool:
    candidate = text.strip()
    if not candidate or " " in candidate:
        return False
    if candidate in STATIC_UI_TEXTS:
        return False
    if len(candidate) < 6:
        return False
    return bool(re.search(r"[0-9]", candidate) or re.search(r"[._:-]", candidate))


def is_temporary_peer_id(peer_id: str) -> bool:
    return peer_id.startswith(TEMPORARY_PEER_PREFIXES)


def peer_sort_key(peer_id: str) -> tuple[int, str]:
    return (1 if is_temporary_peer_id(peer_id) else 0, peer_id)


def peer_ids_from_ui(ui: UiState) -> set[str]:
    candidates = set(ui.texts.keys()) | set(ui.clickable_texts.keys()) | set(ui.checked_texts.keys())
    peer_ids = {text for text in candidates if looks_like_peer_id(text)}
    peer_ids.update(peer_ids_from_result(ui.fields.get("result", "")))
    selected_peer = ui.fields.get("peerId", "").strip()
    if looks_like_peer_id(selected_peer):
        peer_ids.add(selected_peer)
    return peer_ids


def message_received_count(result: str) -> int:
    return len(re.findall(r"\bmessageReceived\b", result))


def result_tail(result: str, limit: int = 240) -> str:
    if len(result) <= limit:
        return result
    return result[-limit:]


def focus_result_lines(result: str, keywords: tuple[str, ...] = ("messageReceived", "diagnosticEvent", "peerEvent", "peerStateChanged", "peerFound", "peerLost", "HOP", "ROUTE", "DELIVERY", "Sent")) -> str:
    focused = [line for line in result.splitlines() if any(keyword in line for keyword in keywords)]
    if focused:
        return "\n".join(focused[:120])
    tail = result_tail(result, 1600)
    return tail


def receiver_diagnostics_snapshot(devices: list[Device], sender_serial: str) -> str:
    traces: list[str] = []
    for device in devices:
        if device.identifier == sender_serial:
            continue
        try:
            result = device.dump_ui().fields.get("result", "")
        except SmokeError:
            continue
        window = focus_result_lines(result)
        if window.strip():
            traces.append(f"{device.identifier}: {window}")
    return " || ".join(traces)


def append_issue(report: DeviceReport, issue: str) -> None:
    issue = issue.strip()
    if not issue:
        return
    if report.issue:
        report.issue += f"; {issue}"
    else:
        report.issue = issue


def clear_result_log(device: Device, ui: UiState) -> UiState:
    clear_bounds = find_control_bounds(ui, "Clear")
    if not clear_bounds:
        return ui
    device.tap_bounds(clear_bounds)
    time.sleep(1)
    try:
        return device.dump_ui()
    except SmokeError:
        return ui


def wait_for_granted(device: Device, ui: UiState, timeout_s: int = 20) -> UiState:
    if permission_granted(ui):
        return ui

    permissions_bounds = find_control_bounds(ui, "Permissions")
    if not permissions_bounds:
        raise SmokeError(f"[{device.identifier}] permissions tab not found when Bluetooth was not granted")

    device.tap_bounds(permissions_bounds)
    time.sleep(1)
    ui = device.dump_ui()

    request_label = "Request Android permissions"
    request_bounds = find_control_bounds(ui, request_label)
    if not request_bounds:
        # The app may already be granted but the state card hasn't refreshed yet.
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            ui = device.dump_ui()
            if permission_granted(ui):
                return ui
            time.sleep(1)
        raise SmokeError(f"[{device.identifier}] permission request button not found; buttons={list(ui.buttons.keys())}; clickable={list(ui.clickable_texts.keys())}; texts={list(ui.texts.keys())}")

    device.tap_bounds(request_bounds)

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        ui = device.dump_ui()
        if permission_granted(ui):
            return ui
        for label in all_control_labels(ui):
            if label.lower() in PROMPT_ALLOW_LABELS:
                prompt_bounds = find_control_bounds(ui, label)
                if prompt_bounds:
                    device.tap_bounds(prompt_bounds)
                    time.sleep(1)
                    break
        time.sleep(1)

    raise SmokeError(f"[{device.identifier}] Bluetooth grant not observed in the live state after requesting permissions")


def ensure_setup_panel(device: Device, ui: UiState) -> UiState:
    if find_control_bounds(ui, "Create runtime"):
        return ui

    setup_bounds = find_control_bounds(ui, "Setup")
    if not setup_bounds:
        return ui

    device.tap_bounds(setup_bounds)
    try:
        return device.wait_for(
            lambda state: bool(find_control_bounds(state, "Create runtime")),
            timeout_s=10,
            label="Setup tab ready",
        )
    except SmokeError:
        try:
            return device.dump_ui()
        except SmokeError:
            return ui


def create_and_start(device: Device, ui: UiState) -> UiState:
    ui = ensure_setup_panel(device, ui)
    create_bounds = find_control_bounds(ui, "Create runtime")
    if not create_bounds:
        raise SmokeError(f"[{device.identifier}] create runtime control not found; buttons={list(ui.buttons.keys())}; clickable={list(ui.clickable_texts.keys())}; texts={list(ui.texts.keys())}; descriptions={list(ui.descriptions.keys())}")
    device.tap_bounds(create_bounds)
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


def messaging_tab_ready(state: UiState) -> bool:
    return "payload" in state.fields or "peerId" in state.fields


def peer_chooser_ready(state: UiState, peer_id: str) -> bool:
    if peer_id in state.checked_texts:
        return True
    if "Select a peer" in state.checked_texts:
        return True
    return False


def peer_option_visible(state: UiState, peer_id: str) -> bool:
    if state.fields.get("peerId", "") == peer_id:
        return True
    if peer_id in state.checked_texts:
        return True
    if peer_id in state.clickable_texts:
        return True
    if peer_id in state.texts:
        return True
    if peer_id in state.descriptions:
        return True
    return False


def peer_connected_state_visible(state: UiState, peer_id: str) -> bool:
    return peer_id in peer_ids_from_result(state.fields.get("result", ""))



def select_peer(
    device: Device,
    peer_id: str,
    ui: Optional[UiState] = None,
    trace_hook: Optional[Callable[[str], None]] = None,
) -> UiState:
    def capture(prefix: str, state: UiState) -> None:
        if trace_hook:
            trace_hook(f"{prefix}: {messaging_tab_snapshot(state, device.identifier, peer_id, 0)}")

    ui = ui or device.dump_ui()
    if not ui.buttons:
        ui = device.wait_for(lambda state: bool(state.buttons), timeout_s=10, label="app controls ready")
    capture("pre-select", ui)
    if ui.fields.get("peerId", "") == peer_id:
        capture("already-selected", ui)
        return ui

    messaging_bounds = find_control_bounds(ui, "Messaging")
    if messaging_bounds:
        device.tap_bounds(messaging_bounds)
        ui = device.wait_for(
            messaging_tab_ready,
            timeout_s=10,
            label="Messaging tab",
        )
        capture("messaging-open", ui)
    elif "payload" not in ui.fields and "peerId" not in ui.fields:
        raise SmokeError(f"[{device.identifier}] peer select field not visible on Messaging tab")

    if ui.fields.get("peerId", "") == peer_id:
        capture("already-selected", ui)
        return ui

    if peer_id in ui.checked_texts:
        device.tap_bounds(best_bounds(ui.checked_texts[peer_id]))
        ui = device.wait_for(
            lambda state: state.fields.get("peerId", "") == peer_id,
            timeout_s=8,
            label=f"peer selection {peer_id}",
        )
        capture("selected-direct", ui)
        return ui
    if peer_id in ui.clickable_texts:
        device.tap_bounds(best_bounds(ui.clickable_texts[peer_id]))
        ui = device.wait_for(
            lambda state: state.fields.get("peerId", "") == peer_id,
            timeout_s=8,
            label=f"peer selection {peer_id}",
        )
        capture("selected-direct", ui)
        return ui
    if peer_id in ui.texts:
        device.tap_bounds(best_bounds(ui.texts[peer_id]))
        ui = device.wait_for(
            lambda state: state.fields.get("peerId", "") == peer_id,
            timeout_s=8,
            label=f"peer selection {peer_id}",
        )
        capture("selected-direct", ui)
        return ui
    if peer_id in ui.descriptions:
        device.tap_bounds(best_bounds(ui.descriptions[peer_id]))
        ui = device.wait_for(
            lambda state: state.fields.get("peerId", "") == peer_id,
            timeout_s=8,
            label=f"peer selection {peer_id}",
        )
        capture("selected-direct", ui)
        return ui
    for label in (ui.fields.get("peerId", ""), "Select a peer"):
        bounds = ui.texts.get(label) or ui.descriptions.get(label)
        if label and bounds:
            device.tap_bounds(best_bounds(bounds))
            ui = device.wait_for(
                lambda state: state.fields.get("peerId", "") == peer_id,
                timeout_s=8,
                label=f"peer selection {peer_id}",
            )
            capture("selected-direct", ui)
            return ui

    peer_bounds = ui.bounds.get("peerId")
    if not peer_bounds:
        for label in (ui.fields.get("peerId", ""), "Select a peer"):
            bounds = ui.texts.get(label) or ui.descriptions.get(label)
            if label and bounds:
                peer_bounds = best_bounds(bounds)
                break
    if not peer_bounds:
        for label, candidates in ui.texts.items():
            if label in ui.fields.values() and candidates:
                peer_bounds = best_bounds(candidates)
                break
    if not peer_bounds:
        for label, candidates in ui.descriptions.items():
            if label in ui.fields.values() and candidates:
                peer_bounds = best_bounds(candidates)
                break
    if not peer_bounds:
        raise SmokeError(f"[{device.identifier}] peer select field not visible on Messaging tab")

    device.tap_bounds(peer_bounds)
    ui = device.wait_for(
        lambda state: state.fields.get("peerId", "") == peer_id or peer_option_visible(state, peer_id) or peer_id in peer_ids_from_ui(state),
        timeout_s=20,
        label=f"peer options for {peer_id}",
    )
    capture("picker-open", ui)

    if ui.fields.get("peerId", "") == peer_id:
        capture("selected-after-open", ui)
        return ui

    option_bounds = find_control_bounds(ui, peer_id)
    if option_bounds:
        device.tap_bounds(option_bounds)
    else:
        device.run(["shell", "input", "text", peer_id], timeout=20, check=True)
        device.run(["shell", "input", "keyevent", "66"], timeout=20, check=True)
    try:
        ui = device.wait_for(
            lambda state: state.fields.get("peerId", "") == peer_id,
            timeout_s=8,
            label=f"peer selection {peer_id}",
        )
        capture("selected-final", ui)
        return ui
    except SmokeError:
        device.run(["shell", "input", "text", peer_id], timeout=20, check=True)
        device.run(["shell", "input", "keyevent", "66"], timeout=20, check=True)
        ui = device.wait_for(
            lambda state: state.fields.get("peerId", "") == peer_id,
            timeout_s=8,
            label=f"peer selection {peer_id}",
        )
        capture("selected-final", ui)
        return ui


def wait_for_peer_ids(
    device: Device,
    expected_count: int,
    timeout_s: int = 30,
    baseline_result: str = "",
) -> tuple[list[str], Optional[str]]:
    baseline_peer_ids = peer_ids_from_result(baseline_result)
    deadline = time.time() + timeout_s
    latest: set[str] = set()
    while time.time() < deadline:
        try:
            ui = device.dump_ui()
        except SmokeError:
            time.sleep(1)
            continue
        messaging_bounds = find_control_bounds(ui, "Messaging")
        if messaging_bounds and not peer_ids_from_ui(ui):
            device.tap_bounds(messaging_bounds)
            try:
                ui = device.wait_for(
                    lambda state: bool(peer_ids_from_ui(state)),
                    timeout_s=10,
                    label="Messaging peer options",
                )
            except SmokeError:
                ui = device.dump_ui()
        latest = peer_ids_from_ui(ui) - baseline_peer_ids
        if len(latest) >= expected_count:
            return sorted(latest, key=peer_sort_key), None
        time.sleep(1)
    issue = f"peer discovery incomplete: found {len(latest)}/{expected_count} peers within {timeout_s}s"
    return sorted(latest, key=peer_sort_key), issue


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
            try:
                ui = device.dump_ui()
            except SmokeError:
                continue
            current = message_received_count(ui.fields.get("result", ""))
            if current > baselines.get(device.identifier, 0):
                hits.append((device.identifier, current))
        if len(hits) == 1:
            return hits[0][0], None
        if len(hits) > 1:
            return "", f"ambiguous delivery: receivers={', '.join(serial for serial, _ in hits)}"
        time.sleep(1)
    return "", f"messageReceived not observed within {timeout_s}s"


def sanitize_token(text: str) -> str:
    token = re.sub(r"[^A-Za-z0-9]+", "", text).lower()
    return token or "x"


def build_attempt_payload(current_value: str, sender_serial: str, peer_id: str, attempt_index: int) -> tuple[str, str]:
    suffix = f"__{sanitize_token(sender_serial)}_{sanitize_token(peer_id)}_{attempt_index}"
    return f"{current_value}{suffix}", suffix


def append_payload_text(device: Device, ui: UiState, suffix: str) -> UiState:
    bounds = ui.bounds.get("payload")
    if not bounds:
        raise SmokeError(f"[{device.identifier}] payload field not visible on Messaging tab")
    device.tap_bounds(bounds, x_ratio=0.94)
    time.sleep(0.2)
    device.run(["shell", "input", "text", suffix], timeout=20, check=True)
    time.sleep(0.6)
    return device.dump_ui()


def wait_for_receiver_delivery_by_payload(
    devices: list[Device],
    sender_serial: str,
    baselines: dict[str, str],
    expected_payload_b64: str,
    timeout_s: int = 35,
) -> tuple[str, Optional[str]]:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        hits: list[str] = []
        for device in devices:
            if device.identifier == sender_serial:
                continue
            try:
                result = device.dump_ui().fields.get("result", "")
            except SmokeError:
                continue
            if result != baselines.get(device.identifier, "") and "messageReceived" in result and expected_payload_b64 in result:
                hits.append(device.identifier)
        if len(hits) == 1:
            return hits[0], None
        if len(hits) > 1:
            return "", f"ambiguous delivery: receivers={', '.join(hits)}"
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
        ui = clear_result_log(device, ui)
        report.discovery_baseline = ui.fields.get("result", "")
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
    report_status = "FAIL"
    report_peer_id = ""
    report_selected_peer_value = ""
    report_target_before_send = ""
    report_target_after_send = ""
    report_peer_before_send = ""
    report_peer_after_send = ""
    report_note = ""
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
        peer_state = clear_result_log(peer, peer_state)
        peer_state = create_and_start(peer, peer_state)

        target.start_app()
        target_state = target.wait_for(lambda s: bool(s.buttons), timeout_s=25, label="target UI ready")
        target_state = wait_for_granted(target, target_state)
        target_state = clear_result_log(target, target_state)
        target_state = create_and_start(target, target_state)

        target_baseline = ""
        peer_ids, discovery_issue = wait_for_peer_ids(target, 1, 30, target_baseline)
        if not peer_ids:
            raise SmokeError(f"[{target.identifier}] peer did not appear in the live log within 30s")
        report_peer_id = peer_ids[0]
        if discovery_issue:
            print(f"[{target.identifier}] discovery note: {discovery_issue}", flush=True)

        ui_before_send = select_peer(target, report_peer_id)
        target.wait_for(
            lambda state: peer_connected_state_visible(state, report_peer_id),
            timeout_s=20,
            label=f"peer connected {report_peer_id}",
        )
        report_selected_peer_value = ui_before_send.fields.get("peerId", "")
        payload_value = ui_before_send.fields.get("payload") or DEFAULT_MESSAGE
        if not payload_value:
            raise SmokeError(f"[{target.identifier}] payload field is empty on the Messaging tab")

        report_peer_before_send = peer.dump_ui().fields.get("result", "")
        receiver_count = message_received_count(report_peer_before_send)

        ui_before_send = target.dump_ui()
        report_target_before_send = ui_before_send.fields.get("result", "")
        target.tap_button(ui_before_send, "Send")
        target.wait_for(
            lambda s: s.fields.get("lastAction", "").lower().startswith("send complete")
            or "send" in s.fields.get("result", "").lower(),
            timeout_s=35,
            label="sender send result",
        )
        report_target_after_send = target.dump_ui().fields.get("result", "")

        deadline = time.time() + 35
        while time.time() < deadline:
            current = peer.dump_ui().fields.get("result", "")
            report_peer_after_send = current
            if message_received_count(current) > receiver_count:
                report_status = "PASS"
                break
            time.sleep(1)
        else:
            raise SmokeError(f"[{peer.identifier}] messageReceived not observed within 20s")

        print(f"Pair smoke success: target={target.identifier} peer={peer.identifier} peerId={report_peer_id}")
        print("Final gate: receiver log contained messageReceived")
        return 0
    except SmokeError as exc:
        report_note = str(exc)
        print(f"Pair smoke failed: {exc}")
        return 1
    finally:
        try:
            if not report_peer_after_send:
                report_peer_after_send = peer.dump_ui().fields.get("result", "")
        except Exception:
            pass
        try:
            if not report_target_after_send:
                report_target_after_send = target.dump_ui().fields.get("result", "")
        except Exception:
            pass
        report_lines = [
            "# Pair smoke report",
            "",
            f"Target: {target.identifier}",
            f"Peer: {peer.identifier}",
            f"Selected peer id: {report_peer_id or '-'}",
            f"Selected peer value: {report_selected_peer_value or '-'}",
            f"Outcome: {report_status}",
            f"Note: {report_note or '-'}",
            "",
            "## Target before send",
            "```text",
            focus_result_lines(report_target_before_send),
            "```",
            "",
            "## Target after send",
            "```text",
            focus_result_lines(report_target_after_send),
            "```",
            "",
            "## Peer before send",
            "```text",
            focus_result_lines(report_peer_before_send),
            "```",
            "",
            "## Peer after send",
            "```text",
            focus_result_lines(report_peer_after_send),
            "```",
        ]
        write_report_artifact(f"pair-smoke-{time.strftime('%Y%m%d-%H%M%S')}.md", "\n".join(report_lines) + "\n")
        for device in (peer, target):
            try:
                device.force_stop()
            except Exception:
                pass


def run_peer_chooser_diagnostic(target_serial: str, peer_serial: str, apk: Path) -> int:
    target = Device(target_serial)
    peer = Device(peer_serial)
    try:
        for device in (target, peer):
            device.force_stop()
        for device in (peer, target):
            device.install_apk(apk)
            device.grant_permissions()

        peer.start_app()
        peer_state = peer.wait_for(lambda s: bool(s.buttons), timeout_s=25, label="peer UI ready")
        peer_state = wait_for_granted(peer, peer_state)
        peer_state = clear_result_log(peer, peer_state)
        peer_state = create_and_start(peer, peer_state)

        target.start_app()
        target_state = target.wait_for(lambda s: bool(s.buttons), timeout_s=25, label="target UI ready")
        target_state = wait_for_granted(target, target_state)
        target_state = clear_result_log(target, target_state)
        target_state = create_and_start(target, target_state)

        target_baseline = ""
        peer_ids, discovery_issue = wait_for_peer_ids(target, 1, 30, target_baseline)
        if not peer_ids:
            raise SmokeError(f"[{target.identifier}] peer did not appear in the live log within 30s")
        peer_id = peer_ids[0]
        if discovery_issue:
            print(f"[{target.identifier}] discovery note: {discovery_issue}", flush=True)

        pre_ui = target.dump_ui()
        if "Messaging" not in pre_ui.buttons:
            raise SmokeError(f"[{target.identifier}] Messaging tab not available for diagnostic dump")
        target.tap_button(pre_ui, "Messaging")
        pre_select_ui = target.wait_for(
            messaging_tab_ready,
            timeout_s=10,
            label="Messaging tab",
        )
        before_tree = format_node_tree(target.dump_ui_xml())

        selection_error = ""
        selected_peer_value = pre_select_ui.fields.get("peerId", "")
        try:
            selected_ui = select_peer(target, peer_id, pre_select_ui)
            selected_peer_value = selected_ui.fields.get("peerId", "")
            after_tree = format_node_tree(target.dump_ui_xml())
        except SmokeError as exc:
            selection_error = str(exc)
            after_tree = format_node_tree(target.dump_ui_xml())

        report_lines = [
            "# Peer chooser diagnostic",
            "",
            f"Target: {target.identifier}",
            f"Peer device: {peer.identifier}",
            f"Chosen peer id: {peer_id}",
            f"Selected peer value: {selected_peer_value or '-'}",
            f"Selection error: {selection_error or '-'}",
            "",
            "## Before tap",
            "```text",
            before_tree,
            "```",
            "",
            "## After tap",
            "```text",
            after_tree,
            "```",
        ]
        report_path = write_report_artifact(f"peer-chooser-{time.strftime('%Y%m%d-%H%M%S')}.md", "\n".join(report_lines) + "\n")
        print(f"Peer chooser diagnostic written to {report_path}", flush=True)
        if selection_error:
            print(f"PEER_CHOOSER_FAIL {selection_error}")
            return 1
        return 0
    except SmokeError as exc:
        report_path = write_report_artifact(
            f"peer-chooser-{time.strftime('%Y%m%d-%H%M%S')}.md",
            "\n".join([
                "# Peer chooser diagnostic",
                "",
                f"Target: {target.identifier}",
                f"Peer device: {peer.identifier}",
                f"Diagnostic error: {exc}",
            ])
            + "\n",
        )
        print(f"Peer chooser diagnostic written to {report_path}", flush=True)
        print(f"PEER_CHOOSER_FAIL {exc}")
        return 1
    finally:
        for device in (peer, target):
            try:
                device.force_stop()
            except Exception:
                pass


def run_all_connected_mode(apk: Path, selected_serials: Optional[list[str]] = None, include_remote: bool = False) -> int:
    discovered_records = discover_connected_device_records()
    if selected_serials:
        selected_records = resolve_device_selection(selected_serials, discovered_records)
    else:
        selected_records = discovered_records

    if include_remote:
        active_records = selected_records
        skipped_records: list[DiscoveredDevice] = []
    else:
        active_records = [record for record in selected_records if is_usb_connected(record)]
        skipped_records = [record for record in selected_records if not is_usb_connected(record)]

    serials = [record.serial for record in active_records]
    if len(serials) < 2:
        if skipped_records:
            skipped_label = ", ".join(device_label(record) for record in skipped_records)
            raise SmokeError(
                "Need at least two USB-connected adb devices for all-connected smoke; "
                f"re-run with --include-remote to include skipped device(s): {skipped_label}"
            )
        raise SmokeError("Need at least two USB-connected adb devices for all-connected smoke")

    records_by_serial = {record.serial: record for record in discovered_records}
    devices = [Device(serial) for serial in serials]
    device_map = {device.identifier: device for device in devices}
    reports: dict[str, DeviceReport] = {serial: DeviceReport(serial=serial) for serial in serials}
    attempts: list[SendAttempt] = []
    attempts_lock = threading.Lock()
    fatal_error: Optional[str] = None

    def report_label(serial: str) -> str:
        record = records_by_serial.get(serial)
        return device_label(record) if record else serial

    def sender_worker(sender: Device, ready_devices: list[Device]) -> None:
        sender_report = reports[sender.identifier]
        peer_ids = sorted(sender_report.peers_found, key=peer_sort_key)
        if not peer_ids:
            append_issue(sender_report, "no peers discovered; send phase skipped")
            sender_report.status = "partial" if sender_report.status == "ready" else sender_report.status
            return

        for peer_id in peer_ids:
            sender_report.send_attempts += 1
            attempt = SendAttempt(sender=sender.identifier, peer_id=peer_id, peer_kind="temporary" if is_temporary_peer_id(peer_id) else "stable")
            peer_snapshots: list[str] = []

            def record_peer_snapshot(snapshot: str) -> None:
                peer_snapshots.append(snapshot)
                print(f"[{report_label(sender.identifier)} -> {peer_id}] {snapshot}", flush=True)

            try:
                ui_before_peer_select = sender.dump_ui()
                live_peer_ids = peer_ids_from_result(ui_before_peer_select.fields.get("result", ""))
                if peer_id not in live_peer_ids:
                    raise SmokeError(f"[{sender.identifier}] peer {peer_id} is no longer connected; live_peers={sorted(live_peer_ids, key=peer_sort_key)}")
                attempt.trace = messaging_tab_snapshot(ui_before_peer_select, report_label(sender.identifier), peer_id, sender_report.send_attempts)
                print(f"[{report_label(sender.identifier)} -> {peer_id}] pre-select: {attempt.trace}", flush=True)
                ui = select_peer(sender, peer_id, ui_before_peer_select, trace_hook=record_peer_snapshot)
                sender.wait_for(
                    lambda state: peer_connected_state_visible(state, peer_id),
                    timeout_s=20,
                    label=f"peer connected {peer_id}",
                )
                if peer_snapshots:
                    attempt.trace = " || ".join([attempt.trace, *peer_snapshots])
                payload_value = ui.fields.get("payload") or DEFAULT_MESSAGE
                if not payload_value:
                    raise SmokeError(f"[{sender.identifier}] payload field is empty on the Messaging tab")

                attempt_payload, suffix = build_attempt_payload(payload_value, sender.identifier, peer_id, sender_report.send_attempts)
                ui = append_payload_text(sender, ui, suffix)
                if not ui.fields.get("payload", "").endswith(suffix):
                    raise SmokeError(f"[{sender.identifier}] payload field did not update for this send attempt")

                expected_payload_b64 = base64_payload(attempt_payload)
                baselines = {device.identifier: device.dump_ui().fields.get("result", "") for device in ready_devices}
                ui_before_send = sender.dump_ui()
                current_live_peer_ids = peer_ids_from_result(ui_before_send.fields.get("result", ""))
                if peer_id not in current_live_peer_ids:
                    raise SmokeError(
                        f"[{sender.identifier}] peer {peer_id} dropped before send; live_peers={sorted(current_live_peer_ids, key=peer_sort_key)}"
                    )
                sender.tap_button(ui_before_send, "Send")
                sender.wait_for(
                    lambda s: s.fields.get("lastAction", "").lower().startswith("send complete")
                    or "send" in s.fields.get("result", "").lower(),
                    timeout_s=35,
                    label="sender send result",
                )
                receiver_serial, delivery_issue = wait_for_receiver_delivery_by_payload(
                    ready_devices,
                    sender.identifier,
                    baselines,
                    expected_payload_b64,
                    timeout_s=20,
                )
                if delivery_issue:
                    raise SmokeError(delivery_issue)
                attempt.receiver = receiver_serial
                attempt.status = "PASS"
                sender_report.send_successes += 1
                print(f"[{report_label(sender.identifier)} -> {peer_id}] PASS via {report_label(receiver_serial)}", flush=True)
            except SmokeError as exc:
                attempt.note = str(exc)
                append_issue(sender_report, attempt.note)
                sender_report.status = "partial" if sender_report.status == "ready" else sender_report.status
                print(f"[{report_label(sender.identifier)} -> {peer_id}] FAIL: {attempt.note}", flush=True)
            finally:
                attempt.receiver_trace = receiver_diagnostics_snapshot(ready_devices, sender.identifier)
                with attempts_lock:
                    attempts.append(attempt)

    try:
        print(
            f"Discovered {len(discovered_records)} connected device(s); included {len(serials)} USB-connected device(s)"
            + (f"; skipped {len(skipped_records)} non-USB device(s)" if skipped_records else ""),
            flush=True,
        )
        if skipped_records:
            print(
                f"Skipped devices: {', '.join(device_label(record) for record in skipped_records)}",
                flush=True,
            )
        if selected_serials:
            print(f"Selected subset: {', '.join(device_label(records_by_serial[serial]) for serial in serials)}", flush=True)
        print("Installing and starting the app in parallel...", flush=True)

        with ThreadPoolExecutor(max_workers=max(1, min(4, len(devices)))) as executor:
            future_map = {executor.submit(prepare_device, device, apk): device.identifier for device in devices}
            for future in as_completed(future_map):
                serial = future_map[future]
                try:
                    report = future.result()
                except Exception as exc:  # pragma: no cover - defensive
                    report = reports[serial]
                    report.status = "failed"
                    append_issue(report, f"unexpected error: {exc}")
                reports[serial] = report
                print(f"[{report_label(serial)}] {report.status.upper()}", flush=True)

        ready_devices = [device_map[serial] for serial, report in reports.items() if report.status == "ready"]
        if not ready_devices:
            fatal_error = "No device reached the running state"
        else:
            expected_peer_count = max(len(ready_devices) - 1, 0)
            print(f"Waiting for each ready device to discover {expected_peer_count} peer(s)...", flush=True)

            discovery_baselines = {serial: reports[serial].discovery_baseline for serial in (device.identifier for device in ready_devices)}
            with ThreadPoolExecutor(max_workers=max(1, min(4, len(ready_devices)))) as executor:
                future_map = {
                    executor.submit(wait_for_peer_ids, device, expected_peer_count, 30, discovery_baselines[device.identifier]): device.identifier
                    for device in ready_devices
                }
                for future in as_completed(future_map):
                    serial = future_map[future]
                    report = reports[serial]
                    try:
                        peers, issue = future.result()
                        report.peers_found = set(peers)
                        report.peers_expected = expected_peer_count
                        if issue:
                            append_issue(report, issue)
                            if report.status == "ready":
                                report.status = "partial"
                    except SmokeError as exc:
                        append_issue(report, str(exc))
                        report.status = "partial" if report.status == "ready" else report.status

            print("Sending one message to each discovered peer, one peer at a time...", flush=True)
            for sender in ready_devices:
                try:
                    sender_worker(sender, ready_devices)
                except Exception as exc:  # pragma: no cover - defensive
                    append_issue(reports[sender.identifier], f"unexpected sender failure: {exc}")
                    reports[sender.identifier].status = "partial" if reports[sender.identifier].status == "ready" else reports[sender.identifier].status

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
                    report_label(serial),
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
                    report_label(attempt.sender),
                    truncate(attempt.peer_id, 18),
                    attempt.peer_kind or "-",
                    truncate(attempt.receiver, 18),
                    attempt.status,
                    truncate(attempt.note or "-", 96),
                    truncate(attempt.receiver_trace or "-", 120),
                ]
            )
        print()
        print("Send attempts")
        if attempt_rows:
            print(format_markdown_table(["Sender", "Peer", "Kind", "Receiver", "Result", "Note", "Receiver diag"], attempt_rows))
        else:
            print("| none |")

        all_success = all(report.status == "ready" and report.send_attempts == report.send_successes and report.issue == "" for report in reports.values())
        report_lines = [
            "# All-connected smoke report",
            "",
            f"Overall result: {'PASS' if all_success and not fatal_error else 'FAIL'}",
            f"Devices discovered: {len(discovered_records)} | Included: {included_count} | Ready: {ready_count} | Attempts: {len(attempts)} | Successes: {success_count} | Failures: {failure_count}",
        ]
        if fatal_error:
            report_lines.extend(["", f"Fatal error: {fatal_error}"])
        report_lines.extend(["", "## Device summary", format_markdown_table(["Device", "Status", "Peers", "Sends", "Issue"], summary_rows)])
        report_lines.extend([
            "",
            "## Send attempts",
            format_markdown_table(
                ["Sender", "Peer", "Kind", "Receiver", "Result", "Note", "Receiver diag"],
                attempt_rows,
            )
            if attempt_rows
            else "| none |",
        ])
        diagnostic_rows = [
            [
                report_label(attempt.sender),
                truncate(attempt.peer_id, 18),
                truncate(attempt.trace or "-", 160),
                truncate(attempt.receiver_trace or "-", 160),
                truncate(attempt.note or "-", 96),
            ]
            for attempt in attempts
        ]
        if diagnostic_rows:
            report_lines.extend(["", "## Messaging diagnostics", format_markdown_table(["Sender", "Peer", "Pre-send snapshot", "Receiver trace", "Note"], diagnostic_rows)])
        report_path = write_report_artifact(f"all-connected-{time.strftime('%Y%m%d-%H%M%S')}.md", "\n".join(report_lines) + "\n")
        print(f"Report written to {report_path}", flush=True)
        if fatal_error:
            print(f"SMOKE_FAIL {fatal_error}")
            return 1
        return 0 if all_success else 1

    except SmokeError as exc:
        fatal_error = str(exc)
        print(f"SMOKE_FAIL {fatal_error}")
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
    if args.peer_chooser_dump:
        return run_peer_chooser_diagnostic(args.target, args.peer, apk)
    if args.all_connected:
        return run_all_connected_mode(apk, parse_device_filter(args.devices), args.include_remote)
    return run_pair_mode(args.target, args.peer, apk)


if __name__ == "__main__":
    raise SystemExit(main())
