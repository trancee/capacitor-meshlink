package ch.trancee.meshlink

import android.Manifest
import android.util.Base64
import ch.trancee.meshlink.api.MeshLink as MeshLinkRuntime
import ch.trancee.meshlink.api.MeshLinkBootstrap
import ch.trancee.meshlink.api.PeerId
import ch.trancee.meshlink.api.android.meshLinkBootstrap
import ch.trancee.meshlink.api.meshLink
import ch.trancee.meshlink.config.MeshLinkConfig
import ch.trancee.meshlink.config.PowerMode
import ch.trancee.meshlink.config.RegulatoryRegion
import ch.trancee.meshlink.api.BatterySnapshot as MeshBatterySnapshot
import ch.trancee.meshlink.api.DeliveryPriority as MeshDeliveryPriority
import ch.trancee.meshlink.api.ForgetPeerResult
import ch.trancee.meshlink.api.MeshLinkException
import ch.trancee.meshlink.api.MeshLinkState
import ch.trancee.meshlink.api.PeerConnectionState
import ch.trancee.meshlink.api.PeerEvent
import ch.trancee.meshlink.api.ResumeResult
import ch.trancee.meshlink.api.SendResult
import ch.trancee.meshlink.api.StartResult
import ch.trancee.meshlink.api.StopResult
import ch.trancee.meshlink.api.PauseResult
import com.getcapacitor.JSObject
import com.getcapacitor.PermissionState
import com.getcapacitor.annotation.PermissionCallback
import com.getcapacitor.Plugin
import com.getcapacitor.PluginCall
import com.getcapacitor.PluginMethod
import com.getcapacitor.annotation.CapacitorPlugin
import com.getcapacitor.annotation.Permission
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.collect
import kotlinx.coroutines.launch
import kotlin.time.Duration.Companion.milliseconds

@CapacitorPlugin(
    name = "MeshLink",
    permissions = [
        Permission(
            alias = "bluetooth",
            strings = [
                Manifest.permission.BLUETOOTH_SCAN,
                Manifest.permission.BLUETOOTH_CONNECT,
                Manifest.permission.BLUETOOTH_ADVERTISE,
                Manifest.permission.ACCESS_FINE_LOCATION,
                Manifest.permission.ACCESS_COARSE_LOCATION,
            ],
        ),
    ],
)
class MeshLinkPlugin : Plugin() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    private var runtime: MeshLinkRuntime? = null
    private var stateJob: Job? = null
    private var peerEventsJob: Job? = null
    private var diagnosticEventsJob: Job? = null
    private var messageJob: Job? = null

    override fun handleOnDestroy() {
        clearCollectors()
        runtime = null
        scope.cancel()
        super.handleOnDestroy()
    }

    @PluginMethod
    fun create(call: PluginCall) {
        if (runtime != null) {
            call.reject("MeshLink runtime already created. Stop and destroy the plugin before creating a new runtime.")
            return
        }

        val config = try {
            buildConfig(call)
        } catch (error: Throwable) {
            call.reject(error.message ?: "Invalid MeshLink config.", error as? Exception)
            return
        }

        scope.launch {
            try {
                val createdRuntime = meshLink(config, meshLinkBootstrap(getContext().applicationContext))
                runtime = createdRuntime
                startCollectors(createdRuntime)
                call.resolve(runtimeSnapshot(createdRuntime))
            } catch (error: Throwable) {
                call.reject(error.message ?: "Failed to create MeshLink runtime.", error as? Exception)
            }
        }
    }

    @PluginMethod
    fun start(call: PluginCall) {
        runRuntimeCall(call) { runtime ->
            mapStartResult(runtime.start())
        }
    }

    @PluginMethod
    fun pause(call: PluginCall) {
        runRuntimeCall(call) { runtime ->
            mapPauseResult(runtime.pause())
        }
    }

    @PluginMethod
    fun resume(call: PluginCall) {
        runRuntimeCall(call) { runtime ->
            mapResumeResult(runtime.resume())
        }
    }

    @PluginMethod
    fun stop(call: PluginCall) {
        runRuntimeCall(call) { runtime ->
            mapStopResult(runtime.stop())
        }
    }

    @PluginMethod
    fun send(call: PluginCall) {
        val peerId = call.getString("peerId")
        val payloadString = call.getString("payload")
        val priority = call.getString("priority") ?: "NORMAL"

        if (peerId.isNullOrBlank()) {
            call.reject("send() requires peerId")
            return
        }
        if (payloadString.isNullOrBlank()) {
            call.reject("send() requires payload")
            return
        }

        val payload = try {
            Base64.decode(payloadString, Base64.DEFAULT)
        } catch (error: IllegalArgumentException) {
            call.reject("payload must be valid base64.", error)
            return
        }

        val meshPriority = try {
            mapPriority(priority)
        } catch (error: Throwable) {
            call.reject(error.message ?: "Invalid priority.", error as? Exception)
            return
        }

        runRuntimeCall(call) { runtime ->
            mapSendResult(runtime.send(PeerId(peerId), payload, meshPriority))
        }
    }

    @PluginMethod
    fun forgetPeer(call: PluginCall) {
        val peerId = call.getString("peerId")
        if (peerId.isNullOrBlank()) {
            call.reject("forgetPeer() requires peerId")
            return
        }

        runRuntimeCall(call) { runtime ->
            mapForgetPeerResult(runtime.forgetPeer(PeerId(peerId)))
        }
    }

    @PluginMethod
    fun updateBattery(call: PluginCall) {
        val level = call.getFloat("level")
        val isCharging = call.getBoolean("isCharging")
        if (level == null) {
            call.reject("updateBattery() requires level")
            return
        }
        if (isCharging == null) {
            call.reject("updateBattery() requires isCharging")
            return
        }

        runRuntimeCall(call) { runtime ->
            runtime.updateBattery(MeshBatterySnapshot(level = level, isCharging = isCharging))
            JSObject()
        }
    }

    @PluginMethod
    override fun checkPermissions(call: PluginCall) {
        call.resolve(permissionStatusObject())
    }

    @PluginMethod
    override fun requestPermissions(call: PluginCall) {
        requestPermissionForAlias("bluetooth", call, PERMISSION_CALLBACK)
    }

    @PermissionCallback
    private fun bluetoothPermissionsCallback(call: PluginCall) {
        call.resolve(permissionStatusObject())
    }

    private fun runRuntimeCall(call: PluginCall, action: suspend (MeshLinkRuntime) -> JSObject?) {
        val currentRuntime = runtime
        if (currentRuntime == null) {
            call.reject("Call create() before using MeshLink.")
            return
        }

        scope.launch {
            try {
                val result = action(currentRuntime)
                if (result != null) {
                    call.resolve(result)
                }
            } catch (error: Throwable) {
                call.reject(error.message ?: "MeshLink runtime call failed.", error as? Exception)
            }
        }
    }

    private suspend fun startCollectors(runtime: MeshLinkRuntime) {
        clearCollectors()
        stateJob = scope.launch {
            runtime.state.collect { state ->
                val payload = mapStateEvent(state)
                notifyListeners("state", payload)
            }
        }
        peerEventsJob = scope.launch {
            runtime.peerEvents.collect { event ->
                notifyPeerListeners(event)
            }
        }
        diagnosticEventsJob = scope.launch {
            runtime.diagnosticEvents.collect { event ->
                notifyListeners("diagnosticEvent", mapDiagnosticEvent(event))
            }
        }
        messageJob = scope.launch {
            runtime.messages.collect { message ->
                val payload = mapMessageReceivedEvent(message)
                notifyListeners("messageReceived", payload)
            }
        }
    }

    private fun clearCollectors() {
        stateJob?.cancel()
        peerEventsJob?.cancel()
        diagnosticEventsJob?.cancel()
        messageJob?.cancel()
        stateJob = null
        peerEventsJob = null
        diagnosticEventsJob = null
        messageJob = null
    }

    private fun buildConfig(call: PluginCall): MeshLinkConfig {
        val appId = call.getString("appId")?.trim().orEmpty()
        if (appId.isBlank()) {
            throw MeshLinkException.InvalidConfiguration("appId must not be blank")
        }

        val regulatoryRegion = when ((call.getString("regulatoryRegion") ?: "DEFAULT").uppercase()) {
            "EU" -> RegulatoryRegion.EU
            else -> RegulatoryRegion.DEFAULT
        }

        val powerMode = when ((call.getString("powerMode") ?: "Automatic").lowercase()) {
            "performance" -> PowerMode.Performance
            "balanced" -> PowerMode.Balanced
            "powersaver" -> PowerMode.PowerSaver
            else -> PowerMode.Automatic
        }

        val deliveryRetryDeadlineMillis = call.getInt("deliveryRetryDeadlineMillis")?.toLong() ?: 15_000L
        if (deliveryRetryDeadlineMillis <= 0L) {
            throw MeshLinkException.InvalidConfiguration(
                "deliveryRetryDeadlineMillis must be greater than zero"
            )
        }

        return ch.trancee.meshlink.config.meshLinkConfig {
            this.appId = appId
            this.regulatoryRegion = regulatoryRegion
            this.powerMode = powerMode
            this.deliveryRetryDeadline = deliveryRetryDeadlineMillis.milliseconds
        }
    }

    private fun runtimeSnapshot(runtime: MeshLinkRuntime): JSObject {
        return JSObject().put("state", mapState(runtime.state.value))
    }

    private fun permissionStatusObject(): JSObject {
        return JSObject().put("bluetooth", permissionStateToJs(getPermissionState("bluetooth")))
    }

    private fun mapState(state: MeshLinkState): String {
        return when (state) {
            MeshLinkState.Uninitialized -> if (runtime != null) "Configured" else "Uninitialized"
            MeshLinkState.Configured -> "Configured"
            MeshLinkState.Running -> "Running"
            MeshLinkState.Paused -> "Paused"
            MeshLinkState.Stopped -> "Stopped"
        }
    }

    private fun mapPriority(priority: String): MeshDeliveryPriority {
        return when (priority.uppercase()) {
            "HIGH" -> MeshDeliveryPriority.HIGH
            "LOW" -> MeshDeliveryPriority.LOW
            else -> MeshDeliveryPriority.NORMAL
        }
    }

    private fun mapDeliveryPriority(priority: MeshDeliveryPriority): String {
        return when (priority) {
            MeshDeliveryPriority.HIGH -> "HIGH"
            MeshDeliveryPriority.NORMAL -> "NORMAL"
            MeshDeliveryPriority.LOW -> "LOW"
        }
    }

    private fun mapPeerConnectionState(state: PeerConnectionState): String {
        return when (state) {
            PeerConnectionState.CONNECTED -> "CONNECTED"
            PeerConnectionState.DISCONNECTED -> "DISCONNECTED"
        }
    }

    private fun mapStartResult(result: StartResult): JSObject {
        return when (result) {
            is StartResult.Started -> JSObject().put("kind", "Started")
            is StartResult.AlreadyRunning -> JSObject().put("kind", "AlreadyRunning")
            is StartResult.InvalidState -> JSObject()
                .put("kind", "InvalidState")
                .put("currentState", mapState(result.currentState))
        }
    }

    private fun mapPauseResult(result: PauseResult): JSObject {
        return when (result) {
            is PauseResult.Paused -> JSObject().put("kind", "Paused")
            is PauseResult.AlreadyPaused -> JSObject().put("kind", "AlreadyPaused")
            is PauseResult.InvalidState -> JSObject()
                .put("kind", "InvalidState")
                .put("currentState", mapState(result.currentState))
        }
    }

    private fun mapResumeResult(result: ResumeResult): JSObject {
        return when (result) {
            is ResumeResult.Resumed -> JSObject().put("kind", "Resumed")
            is ResumeResult.AlreadyRunning -> JSObject().put("kind", "AlreadyRunning")
            is ResumeResult.InvalidState -> JSObject()
                .put("kind", "InvalidState")
                .put("currentState", mapState(result.currentState))
        }
    }

    private fun mapStopResult(result: StopResult): JSObject {
        return when (result) {
            is StopResult.Stopped -> JSObject().put("kind", "Stopped")
            is StopResult.AlreadyStopped -> JSObject().put("kind", "AlreadyStopped")
        }
    }

    private fun mapSendResult(result: SendResult): JSObject {
        return when (result) {
            is SendResult.Sent -> JSObject().put("kind", "Sent")
            is SendResult.NotSent -> JSObject()
                .put("kind", "NotSent")
                .put("reason", result.reason.name)
        }
    }

    private fun mapForgetPeerResult(result: ForgetPeerResult): JSObject {
        return when (result) {
            is ForgetPeerResult.Forgotten -> JSObject().put("kind", "Forgotten")
            is ForgetPeerResult.NotFound -> JSObject().put("kind", "NotFound")
        }
    }

    private fun notifyPeerListeners(event: PeerEvent) {
        when (event) {
            is PeerEvent.Found -> {
                val found = mapPeerFoundEvent(event)
                notifyListeners("peerFound", found)
                notifyListeners("peerEvent", mapPeerEvent(event))
            }
            is PeerEvent.StateChanged -> {
                val stateChanged = mapPeerStateChangedEvent(event)
                notifyListeners("peerStateChanged", stateChanged)
                notifyListeners("peerEvent", mapPeerEvent(event))
            }
            is PeerEvent.Lost -> {
                val lost = mapPeerLostEvent(event)
                notifyListeners("peerLost", lost)
                notifyListeners("peerEvent", mapPeerEvent(event))
            }
        }
    }

    private fun mapStateEvent(state: MeshLinkState): JSObject {
        return JSObject().put("state", mapState(state))
    }

    private fun mapPeerFoundEvent(event: PeerEvent.Found): JSObject {
        return JSObject()
            .put("kind", "Found")
            .put("peerId", event.peerId.value)
            .put("state", mapPeerConnectionState(event.state))
    }

    private fun mapPeerStateChangedEvent(event: PeerEvent.StateChanged): JSObject {
        return JSObject()
            .put("kind", "StateChanged")
            .put("peerId", event.peerId.value)
            .put("state", mapPeerConnectionState(event.state))
    }

    private fun mapPeerLostEvent(event: PeerEvent.Lost): JSObject {
        return JSObject()
            .put("kind", "Lost")
            .put("peerId", event.peerId.value)
    }

    private fun mapPeerEvent(event: PeerEvent): JSObject {
        return when (event) {
            is PeerEvent.Found -> mapPeerFoundEvent(event)
            is PeerEvent.StateChanged -> mapPeerStateChangedEvent(event)
            is PeerEvent.Lost -> mapPeerLostEvent(event)
        }
    }

    private fun mapMessageReceivedEvent(message: ch.trancee.meshlink.api.InboundMessage): JSObject {
        return JSObject()
            .put("originPeerId", message.originPeerId.value)
            .put("payload", Base64.encodeToString(message.payload, Base64.NO_WRAP))
            .put("receivedAtEpochMillis", message.receivedAtEpochMillis)
            .put("priority", mapDeliveryPriority(message.priority))
    }

    private fun mapDiagnosticEvent(event: ch.trancee.meshlink.diagnostics.DiagnosticEvent): JSObject {
        val js = JSObject()
            .put("code", event.code.name)
            .put("severity", event.severity.name)
            .put("stage", event.stage)
            .put("metadata", JSObject())
        event.peerSuffix?.let { js.put("peerSuffix", it) }
        event.reason?.let { js.put("reason", it.name) }
        val metadata = JSObject()
        event.metadata.forEach { (key, value) -> metadata.put(key, value) }
        js.put("metadata", metadata)
        return js
    }

    private fun permissionStateToJs(permissionState: PermissionState): String {
        return permissionState.toString()
    }

    companion object {
        private const val PERMISSION_CALLBACK = "bluetoothPermissionsCallback"
    }
}
