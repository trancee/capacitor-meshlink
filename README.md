# capacitor-meshlink

Offline-first BLE mesh library for Android and iOS.

MeshLink is a Capacitor bridge for offline-first device-to-device communication. Your app configures the runtime once, starts it when mesh services should be active, and then listens for peer and diagnostic events while sending payloads through the native transport layer.

```mermaid
flowchart TD
  App[Capacitor app]
  JS[MeshLink plugin API]
  Runtime[MeshLink runtime]
  Android[Android native bridge]
  iOS[iOS native bridge]
  Mesh[BLE mesh / local transport]

  App --> JS
  JS -->|create / start / pause / resume / stop| Runtime
  Runtime -->|state, peer, diagnostic events| JS
  Runtime --> Android
  Runtime --> iOS
  Android --> Mesh
  iOS --> Mesh
  Mesh -->|peer discovery and delivery| Runtime
```

## Install

To use npm

```bash
npm install capacitor-meshlink
````

To use yarn

```bash
yarn add capacitor-meshlink
```

Sync native files

```bash
npx cap sync
```

## Configuration

<docgen-config>
<!--Update the source file JSDoc comments and rerun docgen to update the docs below-->

MeshLink can be configured with these options:

| Prop                              | Type                                                          | Description                                                              | Default                  | Since |
| --------------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------------------ | ------------------------ | ----- |
| **`appId`**                       | <code>string</code>                                           | Non-blank mesh or application identifier shared by interoperating peers. |                          | 1.0.0 |
| **`regulatoryRegion`**            | <code><a href="#regulatoryregion">RegulatoryRegion</a></code> | Regulatory region used when MeshLink applies compliance-oriented clamps. | <code>"DEFAULT"</code>   | 1.0.0 |
| **`powerMode`**                   | <code><a href="#powermode">PowerMode</a></code>               | Requested power-policy tier for the runtime.                             | <code>"Automatic"</code> | 1.0.0 |
| **`deliveryRetryDeadlineMillis`** | <code>number</code>                                           | Maximum retry window in milliseconds while no usable route exists.       | <code>15000</code>       | 1.0.0 |

### Examples

In `capacitor.config.json`:

```json
{
  "plugins": {
    "MeshLink": {
      "appId": "com.example.meshlink",
      "regulatoryRegion": "EU",
      "powerMode": "Balanced",
      "deliveryRetryDeadlineMillis": 15000
    }
  }
}
```

In `capacitor.config.ts`:

```ts
/// <reference types="capacitor-meshlink" />

import { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  plugins: {
    MeshLink: {
      appId: "com.example.meshlink",
      regulatoryRegion: "EU",
      powerMode: "Balanced",
      deliveryRetryDeadlineMillis: 15000,
    },
  },
};

export default config;
```

</docgen-config>

## Smoke test

Use the example app’s smoke helper to verify either a two-device end-to-end flow or every connected adb device at once.

Two-device mode:

```bash
cd example-app
npm run smoke -- --target 29 --peer 1f1dad34
```

All-connected mode:

```bash
cd example-app
npm run smoke -- --all-connected
```

Optional remote devices:

```bash
cd example-app
npm run smoke -- --all-connected --include-remote
```

Subset mode:

```bash
cd example-app
npm run smoke -- --all-connected --devices 29,1f1dad34
```

Two-device mode installs the debug APK on both devices, brings the peer up first, then runs the target through permissions, runtime creation, mesh start, peer discovery, and send. All-connected mode installs on every USB-connected adb device in parallel by default, starts the mesh on all of them, waits for peer discovery, then sends to each discovered peer one by one and prints a summary table plus a send-attempt table.

In both modes, the final success gate is the receiver’s live `messageReceived` log entry; `DELIVERY_SUCCEEDED` diagnostics are supporting evidence, not the gate itself.

Use adb transport IDs or serials from `adb devices -l` for `--target` and `--peer`, and `--devices` to narrow the all-connected run.

## API

<docgen-index>

* [`addListener('state', ...)`](#addlistenerstate-)
* [`addListener('messageReceived', ...)`](#addlistenermessagereceived-)
* [`addListener('peerFound', ...)`](#addlistenerpeerfound-)
* [`addListener('peerStateChanged', ...)`](#addlistenerpeerstatechanged-)
* [`addListener('peerLost', ...)`](#addlistenerpeerlost-)
* [`addListener('peerEvent', ...)`](#addlistenerpeerevent-)
* [`addListener('diagnosticEvent', ...)`](#addlistenerdiagnosticevent-)
* [`create(...)`](#create)
* [`start()`](#start)
* [`pause()`](#pause)
* [`resume()`](#resume)
* [`stop()`](#stop)
* [`send(...)`](#send)
* [`forgetPeer(...)`](#forgetpeer)
* [`updateBattery(...)`](#updatebattery)
* [`checkPermissions()`](#checkpermissions)
* [`requestPermissions()`](#requestpermissions)
* [Interfaces](#interfaces)
* [Type Aliases](#type-aliases)

</docgen-index>

<docgen-api>
<!--Update the source file JSDoc comments and rerun docgen to update the docs below-->

### addListener('state', ...)

```typescript
addListener(eventName: 'state', listenerFunc: (event: StateEvent) => void) => Promise<PluginListenerHandle>
```

| Param              | Type                                                                  |
| ------------------ | --------------------------------------------------------------------- |
| **`eventName`**    | <code>'state'</code>                                                  |
| **`listenerFunc`** | <code>(event: <a href="#stateevent">StateEvent</a>) =&gt; void</code> |

**Returns:** <code>Promise&lt;<a href="#pluginlistenerhandle">PluginListenerHandle</a>&gt;</code>

--------------------


### addListener('messageReceived', ...)

```typescript
addListener(eventName: 'messageReceived', listenerFunc: (event: MessageReceivedEvent) => void) => Promise<PluginListenerHandle>
```

| Param              | Type                                                                                      |
| ------------------ | ----------------------------------------------------------------------------------------- |
| **`eventName`**    | <code>'messageReceived'</code>                                                            |
| **`listenerFunc`** | <code>(event: <a href="#messagereceivedevent">MessageReceivedEvent</a>) =&gt; void</code> |

**Returns:** <code>Promise&lt;<a href="#pluginlistenerhandle">PluginListenerHandle</a>&gt;</code>

--------------------


### addListener('peerFound', ...)

```typescript
addListener(eventName: 'peerFound', listenerFunc: (event: PeerFoundEvent) => void) => Promise<PluginListenerHandle>
```

| Param              | Type                                                                          |
| ------------------ | ----------------------------------------------------------------------------- |
| **`eventName`**    | <code>'peerFound'</code>                                                      |
| **`listenerFunc`** | <code>(event: <a href="#peerfoundevent">PeerFoundEvent</a>) =&gt; void</code> |

**Returns:** <code>Promise&lt;<a href="#pluginlistenerhandle">PluginListenerHandle</a>&gt;</code>

--------------------


### addListener('peerStateChanged', ...)

```typescript
addListener(eventName: 'peerStateChanged', listenerFunc: (event: PeerStateChangedEvent) => void) => Promise<PluginListenerHandle>
```

| Param              | Type                                                                                        |
| ------------------ | ------------------------------------------------------------------------------------------- |
| **`eventName`**    | <code>'peerStateChanged'</code>                                                             |
| **`listenerFunc`** | <code>(event: <a href="#peerstatechangedevent">PeerStateChangedEvent</a>) =&gt; void</code> |

**Returns:** <code>Promise&lt;<a href="#pluginlistenerhandle">PluginListenerHandle</a>&gt;</code>

--------------------


### addListener('peerLost', ...)

```typescript
addListener(eventName: 'peerLost', listenerFunc: (event: PeerLostEvent) => void) => Promise<PluginListenerHandle>
```

| Param              | Type                                                                        |
| ------------------ | --------------------------------------------------------------------------- |
| **`eventName`**    | <code>'peerLost'</code>                                                     |
| **`listenerFunc`** | <code>(event: <a href="#peerlostevent">PeerLostEvent</a>) =&gt; void</code> |

**Returns:** <code>Promise&lt;<a href="#pluginlistenerhandle">PluginListenerHandle</a>&gt;</code>

--------------------


### addListener('peerEvent', ...)

```typescript
addListener(eventName: 'peerEvent', listenerFunc: (event: PeerEvent) => void) => Promise<PluginListenerHandle>
```

| Param              | Type                                                                |
| ------------------ | ------------------------------------------------------------------- |
| **`eventName`**    | <code>'peerEvent'</code>                                            |
| **`listenerFunc`** | <code>(event: <a href="#peerevent">PeerEvent</a>) =&gt; void</code> |

**Returns:** <code>Promise&lt;<a href="#pluginlistenerhandle">PluginListenerHandle</a>&gt;</code>

--------------------


### addListener('diagnosticEvent', ...)

```typescript
addListener(eventName: 'diagnosticEvent', listenerFunc: (event: DiagnosticEvent) => void) => Promise<PluginListenerHandle>
```

| Param              | Type                                                                            |
| ------------------ | ------------------------------------------------------------------------------- |
| **`eventName`**    | <code>'diagnosticEvent'</code>                                                  |
| **`listenerFunc`** | <code>(event: <a href="#diagnosticevent">DiagnosticEvent</a>) =&gt; void</code> |

**Returns:** <code>Promise&lt;<a href="#pluginlistenerhandle">PluginListenerHandle</a>&gt;</code>

--------------------


### create(...)

```typescript
create(config: MeshLinkConfig) => Promise<MeshLinkRuntimeSnapshot>
```

Creates a runtime from configuration and begins emitting bridge events.

```typescript
const snapshot = await MeshLink.create({
  appId: 'com.example.meshlink',
  regulatoryRegion: 'EU',
});
console.log(`MeshLink started in ${snapshot.state} state`);
```

| Param        | Type                                                      |
| ------------ | --------------------------------------------------------- |
| **`config`** | <code><a href="#meshlinkconfig">MeshLinkConfig</a></code> |

**Returns:** <code>Promise&lt;<a href="#meshlinkruntimesnapshot">MeshLinkRuntimeSnapshot</a>&gt;</code>

--------------------


### start()

```typescript
start() => Promise<StartResult>
```

Starts MeshLink when the current lifecycle state permits a new hard run.

```typescript
const result = await MeshLink.start();
switch (result.kind) {
  case 'Started':
    break;
  case 'AlreadyRunning':
    break;
  case 'InvalidState':
    console.warn(`Cannot start from ${result.currentState}`);
    break;
}
```

**Returns:** <code>Promise&lt;<a href="#startresult">StartResult</a>&gt;</code>

--------------------


### pause()

```typescript
pause() => Promise<PauseResult>
```

Pauses MeshLink when the runtime is currently running.

```typescript
const result = await MeshLink.pause();
switch (result.kind) {
  case 'Paused':
  case 'AlreadyPaused':
    break;
  case 'InvalidState':
    console.warn(`Cannot pause from ${result.currentState}`);
    break;
}
```

**Returns:** <code>Promise&lt;<a href="#pauseresult">PauseResult</a>&gt;</code>

--------------------


### resume()

```typescript
resume() => Promise<ResumeResult>
```

Resumes MeshLink when the runtime is currently paused.

```typescript
const result = await MeshLink.resume();
switch (result.kind) {
  case 'Resumed':
  case 'AlreadyRunning':
    break;
  case 'InvalidState':
    console.warn(`Cannot resume from ${result.currentState}`);
    break;
}
```

**Returns:** <code>Promise&lt;<a href="#resumeresult">ResumeResult</a>&gt;</code>

--------------------


### stop()

```typescript
stop() => Promise<StopResult>
```

Stops MeshLink, clears in-memory runtime state, and ends the current hard run.

```typescript
const result = await MeshLink.stop();
if (result.kind === 'AlreadyStopped') {
  return;
}
```

**Returns:** <code>Promise&lt;<a href="#stopresult">StopResult</a>&gt;</code>

--------------------


### send(...)

```typescript
send(options: SendOptions) => Promise<SendResult>
```

Sends a payload toward a peer using the requested delivery priority.

```typescript
const result = await MeshLink.send({
  peerId: 'peer-123',
  payload: 'SGVsbG8=',
  priority: 'HIGH',
});
if (result.kind === 'NotSent') {
  console.warn(`Send failed: ${result.reason}`);
}
```

| Param         | Type                                                |
| ------------- | --------------------------------------------------- |
| **`options`** | <code><a href="#sendoptions">SendOptions</a></code> |

**Returns:** <code>Promise&lt;<a href="#sendresult">SendResult</a>&gt;</code>

--------------------


### forgetPeer(...)

```typescript
forgetPeer(options: ForgetPeerOptions) => Promise<ForgetPeerResult>
```

Removes the pinned trust state for one peer, if one exists.

```typescript
const result = await MeshLink.forgetPeer({
  peerId: 'peer-123',
});
if (result.kind === 'NotFound') {
  return;
}
```

| Param         | Type                                                            |
| ------------- | --------------------------------------------------------------- |
| **`options`** | <code><a href="#forgetpeeroptions">ForgetPeerOptions</a></code> |

**Returns:** <code>Promise&lt;<a href="#forgetpeerresult">ForgetPeerResult</a>&gt;</code>

--------------------


### updateBattery(...)

```typescript
updateBattery(snapshot: BatterySnapshot) => Promise<void>
```

Feeds battery information into the runtime's shared power-policy logic.

```typescript
await MeshLink.updateBattery({
  level: 0.72,
  isCharging: true,
});
```

| Param          | Type                                                        |
| -------------- | ----------------------------------------------------------- |
| **`snapshot`** | <code><a href="#batterysnapshot">BatterySnapshot</a></code> |

--------------------


### checkPermissions()

```typescript
checkPermissions() => Promise<MeshLinkPermissionStatus>
```

Reports the current Bluetooth-related permission state for the host app.

```typescript
const permissions = await MeshLink.checkPermissions();
if (permissions.bluetooth !== 'granted') {
  // Prompt the user or disable MeshLink-dependent UI.
}
```

**Returns:** <code>Promise&lt;<a href="#meshlinkpermissionstatus">MeshLinkPermissionStatus</a>&gt;</code>

--------------------


### requestPermissions()

```typescript
requestPermissions() => Promise<MeshLinkPermissionStatus>
```

Prompts for Bluetooth-related permissions when supported on the platform.

```typescript
const permissions = await MeshLink.requestPermissions();
if (permissions.bluetooth !== 'granted') {
  // Keep the user on a setup screen and explain why Bluetooth is needed.
}
```

**Returns:** <code>Promise&lt;<a href="#meshlinkpermissionstatus">MeshLinkPermissionStatus</a>&gt;</code>

--------------------


### Interfaces


#### PluginListenerHandle

| Prop         | Type                                      |
| ------------ | ----------------------------------------- |
| **`remove`** | <code>() =&gt; Promise&lt;void&gt;</code> |


#### StateEvent

| Prop        | Type                                                    |
| ----------- | ------------------------------------------------------- |
| **`state`** | <code><a href="#meshlinkstate">MeshLinkState</a></code> |


#### MessageReceivedEvent

| Prop                        | Type                                                          | Description                                                   | Since |
| --------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------- | ----- |
| **`originPeerId`**          | <code>string</code>                                           | The peer that originated the message.                         | 1.0.0 |
| **`payload`**               | <code><a href="#base64">Base64</a></code>                     | <a href="#base64">Base64</a>-encoded message payload.         | 1.0.0 |
| **`receivedAtEpochMillis`** | <code>number</code>                                           | Epoch timestamp in milliseconds when the message was handled. | 1.0.0 |
| **`priority`**              | <code><a href="#deliverypriority">DeliveryPriority</a></code> | Delivery priority used for the message.                       | 1.0.0 |


#### PeerFoundEvent

| Prop         | Type                                                                | Description                           | Since |
| ------------ | ------------------------------------------------------------------- | ------------------------------------- | ----- |
| **`kind`**   | <code>'Found'</code>                                                | Indicates a peer has been discovered. | 1.0.0 |
| **`peerId`** | <code>string</code>                                                 | Stable peer identifier.               | 1.0.0 |
| **`state`**  | <code><a href="#peerconnectionstate">PeerConnectionState</a></code> | Current peer connection state.        | 1.0.0 |


#### PeerStateChangedEvent

| Prop         | Type                                                                | Description                                  | Since |
| ------------ | ------------------------------------------------------------------- | -------------------------------------------- | ----- |
| **`kind`**   | <code>'StateChanged'</code>                                         | Indicates a peer’s connection state changed. | 1.0.0 |
| **`peerId`** | <code>string</code>                                                 | Stable peer identifier.                      | 1.0.0 |
| **`state`**  | <code><a href="#peerconnectionstate">PeerConnectionState</a></code> | Current peer connection state.               | 1.0.0 |


#### PeerLostEvent

| Prop         | Type                | Description                              | Since |
| ------------ | ------------------- | ---------------------------------------- | ----- |
| **`kind`**   | <code>'Lost'</code> | Indicates a peer is no longer reachable. | 1.0.0 |
| **`peerId`** | <code>string</code> | Stable peer identifier.                  | 1.0.0 |


#### DiagnosticEvent

| Prop             | Type                                                              | Description                                                                                                              | Since |
| ---------------- | ----------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | ----- |
| **`code`**       | <code>string</code>                                               | Stable diagnostic code for filtering and support.                                                                        | 1.0.0 |
| **`severity`**   | <code><a href="#diagnosticseverity">DiagnosticSeverity</a></code> | Severity of the diagnostic condition.                                                                                    | 1.0.0 |
| **`stage`**      | <code>string</code>                                               | Lifecycle stage or subsystem that emitted the event.                                                                     | 1.0.0 |
| **`peerSuffix`** | <code>string</code>                                               | Optional peer suffix used for anonymized correlation.                                                                    | 1.0.0 |
| **`reason`**     | <code><a href="#diagnosticreason">DiagnosticReason</a></code>     | Optional machine-readable reason for the diagnostic.                                                                     | 1.0.0 |
| **`metadata`**   | <code><a href="#diagnosticmetadata">DiagnosticMetadata</a></code> | Additional key/value metadata for debugging. ```typescript const metadata = { routeId: 'route-42', hopCount: '3', }; ``` | 1.0.0 |


#### DiagnosticMetadata


#### MeshLinkRuntimeSnapshot

| Prop        | Type                                                    | Description                                   | Since |
| ----------- | ------------------------------------------------------- | --------------------------------------------- | ----- |
| **`state`** | <code><a href="#meshlinkstate">MeshLinkState</a></code> | Current runtime state after a lifecycle call. | 1.0.0 |


#### MeshLinkConfig

| Prop                              | Type                                                          | Description                                                              | Default                  | Since |
| --------------------------------- | ------------------------------------------------------------- | ------------------------------------------------------------------------ | ------------------------ | ----- |
| **`appId`**                       | <code>string</code>                                           | Non-blank mesh or application identifier shared by interoperating peers. |                          | 1.0.0 |
| **`regulatoryRegion`**            | <code><a href="#regulatoryregion">RegulatoryRegion</a></code> | Regulatory region used when MeshLink applies compliance-oriented clamps. | <code>"DEFAULT"</code>   | 1.0.0 |
| **`powerMode`**                   | <code><a href="#powermode">PowerMode</a></code>               | Requested power-policy tier for the runtime.                             | <code>"Automatic"</code> | 1.0.0 |
| **`deliveryRetryDeadlineMillis`** | <code>number</code>                                           | Maximum retry window in milliseconds while no usable route exists.       | <code>15000</code>       | 1.0.0 |


#### StartResultStarted

| Prop       | Type                   | Description                                        | Since |
| ---------- | ---------------------- | -------------------------------------------------- | ----- |
| **`kind`** | <code>'Started'</code> | The runtime has transitioned into a running state. | 1.0.0 |


#### StartResultAlreadyRunning

| Prop       | Type                          | Description                                                | Since |
| ---------- | ----------------------------- | ---------------------------------------------------------- | ----- |
| **`kind`** | <code>'AlreadyRunning'</code> | The runtime was already running when `start()` was called. | 1.0.0 |


#### StartResultInvalidState

| Prop               | Type                                                    | Description                                                 | Since |
| ------------------ | ------------------------------------------------------- | ----------------------------------------------------------- | ----- |
| **`kind`**         | <code>'InvalidState'</code>                             | The runtime is in a state that does not allow a hard start. | 1.0.0 |
| **`currentState`** | <code><a href="#meshlinkstate">MeshLinkState</a></code> | The state observed at the time of the call.                 | 1.0.0 |


#### PauseResultPaused

| Prop       | Type                  | Description                                       | Since |
| ---------- | --------------------- | ------------------------------------------------- | ----- |
| **`kind`** | <code>'Paused'</code> | The runtime has transitioned into a paused state. | 1.0.0 |


#### PauseResultAlreadyPaused

| Prop       | Type                         | Description                                               | Since |
| ---------- | ---------------------------- | --------------------------------------------------------- | ----- |
| **`kind`** | <code>'AlreadyPaused'</code> | The runtime was already paused when `pause()` was called. | 1.0.0 |


#### PauseResultInvalidState

| Prop               | Type                                                    | Description                                            | Since |
| ------------------ | ------------------------------------------------------- | ------------------------------------------------------ | ----- |
| **`kind`**         | <code>'InvalidState'</code>                             | The runtime is in a state that does not allow pausing. | 1.0.0 |
| **`currentState`** | <code><a href="#meshlinkstate">MeshLinkState</a></code> | The state observed at the time of the call.            | 1.0.0 |


#### ResumeResultResumed

| Prop       | Type                   | Description                                             | Since |
| ---------- | ---------------------- | ------------------------------------------------------- | ----- |
| **`kind`** | <code>'Resumed'</code> | The runtime has transitioned back into a running state. | 1.0.0 |


#### ResumeResultAlreadyRunning

| Prop       | Type                          | Description                                                 | Since |
| ---------- | ----------------------------- | ----------------------------------------------------------- | ----- |
| **`kind`** | <code>'AlreadyRunning'</code> | The runtime was already running when `resume()` was called. | 1.0.0 |


#### ResumeResultInvalidState

| Prop               | Type                                                    | Description                                             | Since |
| ------------------ | ------------------------------------------------------- | ------------------------------------------------------- | ----- |
| **`kind`**         | <code>'InvalidState'</code>                             | The runtime is in a state that does not allow resuming. | 1.0.0 |
| **`currentState`** | <code><a href="#meshlinkstate">MeshLinkState</a></code> | The state observed at the time of the call.             | 1.0.0 |


#### StopResultStopped

| Prop       | Type                   | Description                    | Since |
| ---------- | ---------------------- | ------------------------------ | ----- |
| **`kind`** | <code>'Stopped'</code> | The runtime has fully stopped. | 1.0.0 |


#### StopResultAlreadyStopped

| Prop       | Type                          | Description                                               | Since |
| ---------- | ----------------------------- | --------------------------------------------------------- | ----- |
| **`kind`** | <code>'AlreadyStopped'</code> | The runtime was already stopped when `stop()` was called. | 1.0.0 |


#### SendResultSent

| Prop       | Type                | Description                            | Since |
| ---------- | ------------------- | -------------------------------------- | ----- |
| **`kind`** | <code>'Sent'</code> | The payload was accepted for delivery. | 1.0.0 |


#### SendResultNotSent

| Prop         | Type                                                            | Description                                      | Since |
| ------------ | --------------------------------------------------------------- | ------------------------------------------------ | ----- |
| **`kind`**   | <code>'NotSent'</code>                                          | The payload was not accepted for delivery.       | 1.0.0 |
| **`reason`** | <code><a href="#sendfailurereason">SendFailureReason</a></code> | Explains why the payload could not be delivered. | 1.0.0 |


#### SendOptions

| Prop           | Type                                                          | Description                                              | Since |
| -------------- | ------------------------------------------------------------- | -------------------------------------------------------- | ----- |
| **`peerId`**   | <code>string</code>                                           | The peer identifier to target.                           | 1.0.0 |
| **`payload`**  | <code><a href="#base64">Base64</a></code>                     | <a href="#base64">Base64</a>-encoded payload to deliver. | 1.0.0 |
| **`priority`** | <code><a href="#deliverypriority">DeliveryPriority</a></code> | Optional delivery urgency for routing.                   | 1.0.0 |


#### ForgetPeerResultForgotten

| Prop       | Type                     | Description                       | Since |
| ---------- | ------------------------ | --------------------------------- | ----- |
| **`kind`** | <code>'Forgotten'</code> | The peer trust state was removed. | 1.0.0 |


#### ForgetPeerResultNotFound

| Prop       | Type                    | Description                                 | Since |
| ---------- | ----------------------- | ------------------------------------------- | ----- |
| **`kind`** | <code>'NotFound'</code> | No pinned trust state existed for the peer. | 1.0.0 |


#### ForgetPeerOptions

| Prop         | Type                | Description                    | Since |
| ------------ | ------------------- | ------------------------------ | ----- |
| **`peerId`** | <code>string</code> | The peer identifier to forget. | 1.0.0 |


#### BatterySnapshot

| Prop             | Type                 | Description                                              | Since |
| ---------------- | -------------------- | -------------------------------------------------------- | ----- |
| **`level`**      | <code>number</code>  | Battery level clamped into the inclusive 0.0..1.0 range. | 1.0.0 |
| **`isCharging`** | <code>boolean</code> | Whether the device is currently charging.                | 1.0.0 |


#### MeshLinkPermissionStatus

| Prop            | Type                                                        | Description                                               | Since |
| --------------- | ----------------------------------------------------------- | --------------------------------------------------------- | ----- |
| **`bluetooth`** | <code><a href="#permissionstate">PermissionState</a></code> | Bluetooth permission state reported by the host platform. | 1.0.0 |


### Type Aliases


#### MeshLinkState

<code>'Uninitialized' | 'Configured' | 'Running' | 'Paused' | 'Stopped'</code>


#### Base64

<a href="#base64">Base64</a>-encoded binary data serialized as a string for JavaScript callers.

<code>string</code>


#### DeliveryPriority

<code>'HIGH' | 'NORMAL' | 'LOW'</code>


#### PeerConnectionState

<code>'CONNECTED' | 'DISCONNECTED'</code>


#### PeerEvent

<code><a href="#peerfoundevent">PeerFoundEvent</a> | <a href="#peerstatechangedevent">PeerStateChangedEvent</a> | <a href="#peerlostevent">PeerLostEvent</a></code>


#### DiagnosticSeverity

<code>'DEBUG' | 'INFO' | 'WARN' | 'ERROR'</code>


#### DiagnosticReason

<code>'STATE_CHANGE' | 'TRUST_FAILURE' | 'ROUTE_CHANGE' | 'DELIVERY_RETRY' | 'DELIVERY_FAILURE' | 'TRANSFER_FAILURE' | 'POWER_CHANGE' | 'SIZE_LIMIT' | 'TRANSPORT_CHANGE'</code>


#### RegulatoryRegion

<code>'DEFAULT' | 'EU'</code>


#### PowerMode

<code>'Automatic' | 'Performance' | 'Balanced' | 'PowerSaver'</code>


#### StartResult

<code><a href="#startresultstarted">StartResultStarted</a> | <a href="#startresultalreadyrunning">StartResultAlreadyRunning</a> | <a href="#startresultinvalidstate">StartResultInvalidState</a></code>


#### PauseResult

<code><a href="#pauseresultpaused">PauseResultPaused</a> | <a href="#pauseresultalreadypaused">PauseResultAlreadyPaused</a> | <a href="#pauseresultinvalidstate">PauseResultInvalidState</a></code>


#### ResumeResult

<code><a href="#resumeresultresumed">ResumeResultResumed</a> | <a href="#resumeresultalreadyrunning">ResumeResultAlreadyRunning</a> | <a href="#resumeresultinvalidstate">ResumeResultInvalidState</a></code>


#### StopResult

<code><a href="#stopresultstopped">StopResultStopped</a> | <a href="#stopresultalreadystopped">StopResultAlreadyStopped</a></code>


#### SendResult

<code><a href="#sendresultsent">SendResultSent</a> | <a href="#sendresultnotsent">SendResultNotSent</a></code>


#### SendFailureReason

<code>'PAYLOAD_TOO_LARGE' | 'TRANSFER_TIMED_OUT' | 'TRANSFER_ABORTED' | 'UNREACHABLE' | 'TRUST_FAILURE'</code>


#### ForgetPeerResult

<code><a href="#forgetpeerresultforgotten">ForgetPeerResultForgotten</a> | <a href="#forgetpeerresultnotfound">ForgetPeerResultNotFound</a></code>


#### PermissionState

<code>'prompt' | 'prompt-with-rationale' | 'granted' | 'denied'</code>

</docgen-api>
