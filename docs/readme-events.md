### Events

| Listener | Payload | Notes |
| --- | --- | --- |
| `state` | `StateEvent` | Emits the current `MeshLinkState` as `{ state }`. |
| `messageReceived` | `MessageReceivedEvent` | Emits received peer data as `{ originPeerId, payload, receivedAtEpochMillis, priority }`. |
| `peerFound` | `PeerFoundEvent` | Emits `{ kind: 'Found', peerId, state }` when a peer becomes visible. |
| `peerStateChanged` | `PeerStateChangedEvent` | Emits `{ kind: 'StateChanged', peerId, state }` when a visible peer changes state. |
| `peerLost` | `PeerLostEvent` | Emits `{ kind: 'Lost', peerId }` when a peer leaves view. |
| `peerEvent` | `PeerEvent` | Generic union of peer lifecycle events for shared handlers. |
| `diagnosticEvent` | `DiagnosticEvent` | Emits operator-facing runtime diagnostics. |

### Listener examples

```ts
await MeshLink.addListener('messageReceived', (event) => {
  console.log('message from', event.originPeerId, event.receivedAtEpochMillis);
});
```

```ts
await MeshLink.addListener('peerFound', (event) => {
  console.log('found peer', event.peerId, event.state);
});
```

```ts
await MeshLink.addListener('peerStateChanged', (event) => {
  console.log('peer state changed', event.peerId, event.state);
});
```

```ts
await MeshLink.addListener('peerLost', (event) => {
  console.log('lost peer', event.peerId);
});
```

```ts
await MeshLink.addListener('peerEvent', (event) => {
  console.log('peer event', event.kind);
});
```

```ts
await MeshLink.addListener('diagnosticEvent', (event) => {
  console.log('diagnostic', event.code, event.severity);
});
```

### Usage examples

```ts
await MeshLink.create({
  appId: 'com.example.meshlink',
  regulatoryRegion: 'DEFAULT',
  powerMode: 'Automatic',
  deliveryRetryDeadlineMillis: 15_000,
});
```

```ts
const payload = btoa('hello mesh');

await MeshLink.send({
  peerId: 'peer-123456',
  payload,
  priority: 'NORMAL',
});
```

```ts
const permissionStatus = await MeshLink.checkPermissions();

if (permissionStatus.bluetooth !== 'granted') {
  await MeshLink.requestPermissions();
}
```

```ts
const startResult = await MeshLink.start();

if (startResult.kind === 'InvalidState') {
  console.log('cannot start from', startResult.currentState);
}
```

```ts
const pauseResult = await MeshLink.pause();
const resumeResult = await MeshLink.resume();
const stopResult = await MeshLink.stop();

console.log(pauseResult.kind, resumeResult.kind, stopResult.kind);
```
