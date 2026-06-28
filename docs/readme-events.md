### Events

| Listener | Payload | Notes |
| --- | --- | --- |
| `state` | `StateEvent` | Emits the current `MeshLinkState` as `{ state }`. |
| `receiveEvent` | `ReceiveEvent` | Emits received peer data; `message` is a compatibility alias. |
| `foundPeer` | `FoundPeerEvent` | Emits `{ kind: 'Found', peerId, state }` when a peer becomes visible. |
| `peerStateChanged` | `PeerStateChangedEvent` | Emits `{ kind: 'StateChanged', peerId, state }` when a visible peer changes state. |
| `lostPeer` | `LostPeerEvent` | Emits `{ kind: 'Lost', peerId }` when a peer leaves view. |
| `peerEvent` | `PeerEvent` | Generic union of peer lifecycle events for shared handlers. |
| `diagnosticEvent` | `DiagnosticEvent` | Emits operator-facing runtime diagnostics. |

### Listener examples

```ts
await MeshLink.addListener('state', ({ state }) => {
  console.log('state:', state);
});
```

```ts
await MeshLink.addListener('receiveEvent', ({ originPeerId, payloadBase64 }) => {
  console.log('received from', originPeerId, payloadBase64);
});
```

```ts
await MeshLink.addListener('foundPeer', ({ peerId, state }) => {
  console.log('found peer', peerId, state);
});
```

```ts
await MeshLink.addListener('peerStateChanged', ({ peerId, state }) => {
  console.log('peer state changed', peerId, state);
});
```

```ts
await MeshLink.addListener('lostPeer', ({ peerId }) => {
  console.log('lost peer', peerId);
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
const payloadBase64 = btoa('hello mesh');

await MeshLink.send({
  peerId: 'peer-123456',
  payloadBase64,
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
