import Foundation
import Capacitor
#if canImport(CoreBluetooth)
import CoreBluetooth
#endif
#if canImport(MeshLink)
import MeshLink
#endif

/**
 * Please read the Capacitor iOS Plugin Development Guide
 * here: https://capacitorjs.com/docs/plugins/ios
 */
@objc(MeshLinkPlugin)
public class MeshLinkPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "MeshLinkPlugin"
    public let jsName = "MeshLink"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "create", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "start", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "pause", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "resume", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "stop", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "send", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "forgetPeer", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "updateBattery", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "checkPermissions", returnType: CAPPluginReturnPromise),
        CAPPluginMethod(name: "requestPermissions", returnType: CAPPluginReturnPromise),
    ]

    #if canImport(MeshLink)
    private var runtime: MeshLink.MeshLinkRuntime?
    private var stateTask: Task<Void, Never>?
    private var peerEventsTask: Task<Void, Never>?
    private var diagnosticEventsTask: Task<Void, Never>?
    private var messageTask: Task<Void, Never>?
    #endif

    deinit {
        #if canImport(MeshLink)
        cancelCollectors()
        #endif
    }

    @objc public func create(_ call: CAPPluginCall) {
        #if canImport(MeshLink)
        guard runtime == nil else {
            call.reject("MeshLink runtime already created. Stop and recreate the plugin before creating a new runtime.")
            return
        }

        guard let appId = call.getString("appId")?.trimmingCharacters(in: .whitespacesAndNewlines), !appId.isEmpty else {
            call.reject("create() requires a non-empty appId")
            return
        }

        let retryDeadlineMillis = Int64(call.getInt("deliveryRetryDeadlineMillis") ?? 15_000)
        if retryDeadlineMillis <= 0 {
            call.reject("deliveryRetryDeadlineMillis must be greater than zero")
            return
        }

        let config = makeConfig(
            appId: appId,
            regulatoryRegion: call.getString("regulatoryRegion") ?? "DEFAULT",
            powerMode: call.getString("powerMode") ?? "Automatic",
            deliveryRetryDeadlineMillis: retryDeadlineMillis
        )

        let api = meshLink(config: config)
        runtime = api
        startCollectors(runtime: api)
        call.resolve(["state": mapState(.uninitialized)])
        #else
        call.unavailable("MeshLink is only available when the MeshLink framework is linked into this target.")
        #endif
    }

    @objc public func start(_ call: CAPPluginCall) {
        runRuntimeCall(call) { runtime in
            try await runtime.start()
        } mapResult: { result in
            self.mapStartResult(result)
        }
    }

    @objc public func pause(_ call: CAPPluginCall) {
        runRuntimeCall(call) { runtime in
            try await runtime.pause()
        } mapResult: { result in
            self.mapPauseResult(result)
        }
    }

    @objc public func resume(_ call: CAPPluginCall) {
        runRuntimeCall(call) { runtime in
            try await runtime.resume()
        } mapResult: { result in
            self.mapResumeResult(result)
        }
    }

    @objc public func stop(_ call: CAPPluginCall) {
        runRuntimeCall(call) { runtime in
            try await runtime.stop()
        } mapResult: { result in
            self.mapStopResult(result)
        }
    }

    @objc public func send(_ call: CAPPluginCall) {
        guard let peerId = call.getString("peerId"), !peerId.isEmpty else {
            call.reject("send() requires peerId")
            return
        }
        guard let payloadBase64 = call.getString("payloadBase64"), !payloadBase64.isEmpty else {
            call.reject("send() requires payloadBase64")
            return
        }

        let priority = call.getString("priority") ?? "NORMAL"
        guard let payload = Data(base64Encoded: payloadBase64) else {
            call.reject("payloadBase64 must be valid base64")
            return
        }

        runRuntimeCall(call) { runtime in
            try await runtime.send(
                peerId: PeerId(value: peerId),
                payload: payload.toKotlinByteArray(),
                priority: self.mapPriority(priority)
            )
        } mapResult: { result in
            self.mapSendResult(result)
        }
    }

    @objc public func forgetPeer(_ call: CAPPluginCall) {
        guard let peerId = call.getString("peerId"), !peerId.isEmpty else {
            call.reject("forgetPeer() requires peerId")
            return
        }

        runRuntimeCall(call) { runtime in
            try await runtime.forgetPeer(peerId: PeerId(value: peerId))
        } mapResult: { result in
            self.mapForgetPeerResult(result)
        }
    }

    @objc public func updateBattery(_ call: CAPPluginCall) {
        #if canImport(MeshLink)
        guard let runtime else {
            call.reject("Call create() before using MeshLink.")
            return
        }
        guard let level = call.getFloat("level") else {
            call.reject("updateBattery() requires level")
            return
        }
        guard let isCharging = call.getBoolean("isCharging") else {
            call.reject("updateBattery() requires isCharging")
            return
        }

        runtime.updateBattery(snapshot: BatterySnapshot(level: level, isCharging: isCharging))
        call.resolve()
        #else
        call.unavailable("MeshLink is only available when the MeshLink framework is linked into this target.")
        #endif
    }

    @objc public func checkPermissions(_ call: CAPPluginCall) {
        call.resolve(permissionStatusObject())
    }

    @objc public func requestPermissions(_ call: CAPPluginCall) {
        #if canImport(CoreBluetooth)
        if #available(iOS 13.0, *) {
            _ = CBCentralManager(delegate: nil, queue: nil, options: nil)
        }
        #endif
        call.resolve(permissionStatusObject())
    }

    #if canImport(MeshLink)
    private func runRuntimeCall<T>(
        _ call: CAPPluginCall,
        action: @escaping (MeshLink.MeshLinkRuntime) async throws -> T,
        mapResult: @escaping (T) -> [String: Any]
    ) {
        guard let runtime else {
            call.reject("Call create() before using MeshLink.")
            return
        }

        Task {
            do {
                let result = try await action(runtime)
                call.resolve(mapResult(result))
            } catch {
                call.reject(error.localizedDescription, nil, error)
            }
        }
    }

    private func startCollectors(runtime: MeshLink.MeshLinkRuntime) {
        cancelCollectors()

        stateTask = Task { [weak self] in
            guard let self else { return }
            for await state in runtime.state {
                let payload = self.mapStateEvent(state)
                self.notifyListeners("state", data: payload)
            }
        }

        peerEventsTask = Task { [weak self] in
            guard let self else { return }
            for await event in runtime.peerEvents {
                self.notifyPeerListeners(event)
            }
        }

        diagnosticEventsTask = Task { [weak self] in
            guard let self else { return }
            for await event in runtime.diagnosticEvents {
                self.notifyListeners("diagnosticEvent", data: self.mapDiagnosticEvent(event))
            }
        }

        messageTask = Task { [weak self] in
            guard let self else { return }
            for await message in runtime.messages {
                let payload = self.mapReceiveEvent(message)
                self.notifyListeners("receiveEvent", data: payload)
                self.notifyListeners("message", data: payload)
            }
        }
    }

    private func cancelCollectors() {
        stateTask?.cancel()
        peerEventsTask?.cancel()
        diagnosticEventsTask?.cancel()
        messageTask?.cancel()
        stateTask = nil
        peerEventsTask = nil
        diagnosticEventsTask = nil
        messageTask = nil
    }
    #endif

    private func permissionStatusObject() -> [String: Any] {
        ["bluetooth": bluetoothPermissionState()]
    }

    private func bluetoothPermissionState() -> String {
        #if canImport(CoreBluetooth)
        if #available(iOS 13.0, *) {
            switch CBManager.authorization {
            case .allowedAlways:
                return "granted"
            case .restricted, .denied:
                return "denied"
            case .notDetermined:
                return "prompt"
            @unknown default:
                return "prompt"
            }
        }
        #endif
        return "granted"
    }

    #if canImport(MeshLink)
    private func makeConfig(
        appId: String,
        regulatoryRegion: String,
        powerMode: String,
        deliveryRetryDeadlineMillis: Int64
    ) -> MeshLinkConfig {
        meshLinkConfig { builder in
            builder.appId = appId
            builder.deliveryRetryDeadline = .milliseconds(deliveryRetryDeadlineMillis)
            if let region = mapRegulatoryRegion(regulatoryRegion) {
                builder.regulatoryRegion = region
            }
            if let mode = mapPowerMode(powerMode) {
                builder.powerMode = mode
            }
        }
    }

    private func mapRegulatoryRegion(_ value: String) -> RegulatoryRegion? {
        switch value.lowercased() {
        case "eu":
            return .eu
        case "default":
            return .default
        default:
            return .default
        }
    }

    private func mapPowerMode(_ value: String) -> PowerMode? {
        switch value.lowercased() {
        case "performance":
            return .performance
        case "balanced":
            return .balanced
        case "powersaver":
            return .powerSaver
        default:
            return .automatic
        }
    }

    private func mapPriority(_ value: String) -> MeshLink.DeliveryPriority {
        switch value.lowercased() {
        case "high":
            return .high
        case "low":
            return .low
        default:
            return .normal
        }
    }

    private func mapState(_ value: MeshLink.MeshLinkState) -> String {
        switch onEnum(of: value) {
        case .uninitialized:
            return "Uninitialized"
        case .running:
            return "Running"
        case .paused:
            return "Paused"
        case .stopped:
            return "Stopped"
        }
    }

    private func mapStartResult(_ result: MeshLink.StartResult) -> [String: Any] {
        switch onEnum(of: result) {
        case .started:
            return ["kind": "Started"]
        case .alreadyRunning:
            return ["kind": "AlreadyRunning"]
        case .invalidState(let invalidState):
            return ["kind": "InvalidState", "currentState": mapState(invalidState.currentState)]
        }
    }

    private func mapPauseResult(_ result: MeshLink.PauseResult) -> [String: Any] {
        switch onEnum(of: result) {
        case .paused:
            return ["kind": "Paused"]
        case .alreadyPaused:
            return ["kind": "AlreadyPaused"]
        case .invalidState(let invalidState):
            return ["kind": "InvalidState", "currentState": mapState(invalidState.currentState)]
        }
    }

    private func mapResumeResult(_ result: MeshLink.ResumeResult) -> [String: Any] {
        switch onEnum(of: result) {
        case .resumed:
            return ["kind": "Resumed"]
        case .alreadyRunning:
            return ["kind": "AlreadyRunning"]
        case .invalidState(let invalidState):
            return ["kind": "InvalidState", "currentState": mapState(invalidState.currentState)]
        }
    }

    private func mapStopResult(_ result: MeshLink.StopResult) -> [String: Any] {
        switch onEnum(of: result) {
        case .stopped:
            return ["kind": "Stopped"]
        case .alreadyStopped:
            return ["kind": "AlreadyStopped"]
        }
    }

    private func mapSendResult(_ result: MeshLink.SendResult) -> [String: Any] {
        switch onEnum(of: result) {
        case .sent:
            return ["kind": "Sent"]
        case .notSent(let notSent):
            return ["kind": "NotSent", "reason": mapSendFailureReason(notSent.reason)]
        }
    }

    private func mapForgetPeerResult(_ result: MeshLink.ForgetPeerResult) -> [String: Any] {
        switch onEnum(of: result) {
        case .forgotten:
            return ["kind": "Forgotten"]
        case .notFound:
            return ["kind": "NotFound"]
        }
    }

    private func notifyPeerListeners(_ event: MeshLink.PeerEvent) {
        switch onEnum(of: event) {
        case .found(let found):
            let payload = mapFoundPeerEvent(found)
            notifyListeners("foundPeer", data: payload)
            notifyListeners("peerEvent", data: payload)
        case .stateChanged(let changed):
            let payload = mapPeerStateChangedEvent(changed)
            notifyListeners("peerStateChanged", data: payload)
            notifyListeners("peerEvent", data: payload)
        case .lost(let lost):
            let payload = mapLostPeerEvent(lost)
            notifyListeners("lostPeer", data: payload)
            notifyListeners("peerEvent", data: payload)
        }
    }

    private func mapStateEvent(_ state: MeshLink.MeshLinkState) -> [String: Any] {
        ["state": mapState(state)]
    }

    private func mapFoundPeerEvent(_ event: MeshLink.PeerEvent.Found) -> [String: Any] {
        ["kind": "Found", "peerId": event.peerId.value, "state": mapConnectionState(event.state)]
    }

    private func mapPeerStateChangedEvent(_ event: MeshLink.PeerEvent.StateChanged) -> [String: Any] {
        ["kind": "StateChanged", "peerId": event.peerId.value, "state": mapConnectionState(event.state)]
    }

    private func mapLostPeerEvent(_ event: MeshLink.PeerEvent.Lost) -> [String: Any] {
        ["kind": "Lost", "peerId": event.peerId.value]
    }

    private func mapPeerEvent(_ event: MeshLink.PeerEvent) -> [String: Any] {
        switch onEnum(of: event) {
        case .found(let found):
            return mapFoundPeerEvent(found)
        case .stateChanged(let changed):
            return mapPeerStateChangedEvent(changed)
        case .lost(let lost):
            return mapLostPeerEvent(lost)
        }
    }

    private func mapReceiveEvent(_ message: MeshLink.InboundMessage) -> [String: Any] {
        [
            "originPeerId": message.originPeerId.value,
            "payloadBase64": message.payload.toData().base64EncodedString(),
            "receivedAtEpochMillis": message.receivedAtEpochMillis,
            "priority": mapPriority(message.priority),
        ]
    }

    private func mapConnectionState(_ value: MeshLink.PeerConnectionState) -> String {
        switch onEnum(of: value) {
        case .connected:
            return "CONNECTED"
        case .disconnected:
            return "DISCONNECTED"
        }
    }

    private func mapDiagnosticEvent(_ event: MeshLink.DiagnosticEvent) -> [String: Any] {
        var result: [String: Any] = [
            "code": String(describing: event.code),
            "severity": String(describing: event.severity).uppercased(),
            "stage": event.stage,
            "metadata": event.metadata,
        ]
        if let peerSuffix = event.peerSuffix {
            result["peerSuffix"] = peerSuffix
        }
        if let reason = event.reason {
            result["reason"] = String(describing: reason).uppercased()
        }
        return result
    }

    private func mapSendFailureReason(_ reason: MeshLink.SendFailureReason) -> String {
        switch onEnum(of: reason) {
        case .payloadTooLarge:
            return "PAYLOAD_TOO_LARGE"
        case .transferTimedOut:
            return "TRANSFER_TIMED_OUT"
        case .transferAborted:
            return "TRANSFER_ABORTED"
        case .unreachable:
            return "UNREACHABLE"
        case .trustFailure:
            return "TRUST_FAILURE"
        }
    }
    #endif
}

#if canImport(MeshLink)
private extension Data {
    func toKotlinByteArray() -> KotlinByteArray {
        let kotlinBytes = KotlinByteArray(size: Int32(count))
        for (index, byte) in enumerated() {
            kotlinBytes.set(index: Int32(index), value: Int8(bitPattern: byte))
        }
        return kotlinBytes
    }
}

private extension KotlinByteArray {
    func toData() -> Data {
        var bytes: [UInt8] = []
        bytes.reserveCapacity(Int(size))
        for index in 0..<Int(size) {
            bytes.append(UInt8(bitPattern: get(index: Int32(index))))
        }
        return Data(bytes)
    }
}
#endif
