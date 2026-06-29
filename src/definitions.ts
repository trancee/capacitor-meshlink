/// <reference types='@capacitor/cli' />

declare module '@capacitor/cli' {
  export interface PluginsConfig {
    /**
     * MeshLink can be configured with these options:
     *
     * @example
     * {
     *   "plugins": {
     *     "MeshLink": {
     *       "appId": "com.example.meshlink",
     *       "regulatoryRegion": "EU",
     *       "powerMode": "Balanced",
     *       "deliveryRetryDeadlineMillis": 15000
     *     }
     *   }
     * }
     *
     * @since 1.0.0
     */
    MeshLink?: {
      /**
       * Non-blank mesh or application identifier shared by interoperating peers.
       *
       * @since 1.0.0
       * @example "com.example.meshlink"
       */
      appId: string;
      /**
       * Regulatory region used when MeshLink applies compliance-oriented clamps.
       *
       * @since 1.0.0
       * @default "DEFAULT"
       * @example "EU"
       */
      regulatoryRegion?: RegulatoryRegion;
      /**
       * Requested power-policy tier for the runtime.
       *
       * @since 1.0.0
       * @default "Automatic"
       * @example "Balanced"
       */
      powerMode?: PowerMode;
      /**
       * Maximum retry window in milliseconds while no usable route exists.
       *
       * @since 1.0.0
       * @default 15000
       * @example 15000
       */
      deliveryRetryDeadlineMillis?: number;
    };
  }
}

import type { PermissionState, Plugin, PluginListenerHandle } from '@capacitor/core';

export type MeshLinkState = 'Uninitialized' | 'Configured' | 'Running' | 'Paused' | 'Stopped';

export type DeliveryPriority = 'HIGH' | 'NORMAL' | 'LOW';

export type PeerConnectionState = 'CONNECTED' | 'DISCONNECTED';

export type RegulatoryRegion = 'DEFAULT' | 'EU';

export type PowerMode = 'Automatic' | 'Performance' | 'Balanced' | 'PowerSaver';

/**
 * Base64-encoded binary data serialized as a string for JavaScript callers.
 *
 * @since 1.0.0
 */
export type Base64 = string;

export type SendFailureReason =
  | 'PAYLOAD_TOO_LARGE'
  | 'TRANSFER_TIMED_OUT'
  | 'TRANSFER_ABORTED'
  | 'UNREACHABLE'
  | 'TRUST_FAILURE';

export interface MeshLinkConfig {
  /**
   * Non-blank mesh or application identifier shared by interoperating peers.
   *
   * @since 1.0.0
   * @example "com.example.meshlink"
   */
  appId: string;
  /**
   * Regulatory region used when MeshLink applies compliance-oriented clamps.
   *
   * @since 1.0.0
   * @default "DEFAULT"
   * @example "EU"
   */
  regulatoryRegion?: RegulatoryRegion;
  /**
   * Requested power-policy tier for the runtime.
   *
   * @since 1.0.0
   * @default "Automatic"
   * @example "Balanced"
   */
  powerMode?: PowerMode;
  /**
   * Maximum retry window in milliseconds while no usable route exists.
   *
   * @since 1.0.0
   * @default 15000
   * @example 15000
   */
  deliveryRetryDeadlineMillis?: number;
}

export interface MeshLinkRuntimeSnapshot {
  /**
   * Current runtime state after a lifecycle call.
   *
   * @since 1.0.0
   */
  state: MeshLinkState;
}

export interface PeerId {
  /**
   * Stable peer identifier used by the runtime and emitted events.
   *
   * @since 1.0.0
   */
  value: string;
}

export interface BatterySnapshot {
  /**
   * Battery level clamped into the inclusive 0.0..1.0 range.
   *
   * @since 1.0.0
   * @example
   * {
   *   "level": 0.72,
   *   "isCharging": true
   * }
   */
  level: number;
  /**
   * Whether the device is currently charging.
   *
   * @since 1.0.0
   * @example true
   */
  isCharging: boolean;
}

export interface SendOptions {
  /**
   * The peer identifier to target.
   *
   * @since 1.0.0
   * @example "peer-123"
   */
  peerId: string;
  /**
   * Base64-encoded payload to deliver.
   *
   * @since 1.0.0
   * @example "SGVsbG8="
   */
  payload: Base64;
  /**
   * Optional delivery urgency for routing.
   *
   * @since 1.0.0
   * @example "HIGH"
   */
  priority?: DeliveryPriority;
}

export interface ForgetPeerOptions {
  /**
   * The peer identifier to forget.
   *
   * @since 1.0.0
   * @example "peer-123"
   */
  peerId: string;
}

export interface StartResultStarted {
  /**
   * The runtime has transitioned into a running state.
   *
   * @since 1.0.0
   */
  kind: 'Started';
}

export interface StartResultAlreadyRunning {
  /**
   * The runtime was already running when `start()` was called.
   *
   * @since 1.0.0
   */
  kind: 'AlreadyRunning';
}

export interface StartResultInvalidState {
  /**
   * The runtime is in a state that does not allow a hard start.
   *
   * @since 1.0.0
   */
  kind: 'InvalidState';
  /**
   * The state observed at the time of the call.
   *
   * @since 1.0.0
   */
  currentState: MeshLinkState;
}

export type StartResult =
  | StartResultStarted
  | StartResultAlreadyRunning
  | StartResultInvalidState;

export interface PauseResultPaused {
  /**
   * The runtime has transitioned into a paused state.
   *
   * @since 1.0.0
   */
  kind: 'Paused';
}

export interface PauseResultAlreadyPaused {
  /**
   * The runtime was already paused when `pause()` was called.
   *
   * @since 1.0.0
   */
  kind: 'AlreadyPaused';
}

export interface PauseResultInvalidState {
  /**
   * The runtime is in a state that does not allow pausing.
   *
   * @since 1.0.0
   */
  kind: 'InvalidState';
  /**
   * The state observed at the time of the call.
   *
   * @since 1.0.0
   */
  currentState: MeshLinkState;
}

export type PauseResult =
  | PauseResultPaused
  | PauseResultAlreadyPaused
  | PauseResultInvalidState;

export interface ResumeResultResumed {
  /**
   * The runtime has transitioned back into a running state.
   *
   * @since 1.0.0
   */
  kind: 'Resumed';
}

export interface ResumeResultAlreadyRunning {
  /**
   * The runtime was already running when `resume()` was called.
   *
   * @since 1.0.0
   */
  kind: 'AlreadyRunning';
}

export interface ResumeResultInvalidState {
  /**
   * The runtime is in a state that does not allow resuming.
   *
   * @since 1.0.0
   */
  kind: 'InvalidState';
  /**
   * The state observed at the time of the call.
   *
   * @since 1.0.0
   */
  currentState: MeshLinkState;
}

export type ResumeResult =
  | ResumeResultResumed
  | ResumeResultAlreadyRunning
  | ResumeResultInvalidState;

export interface StopResultStopped {
  /**
   * The runtime has fully stopped.
   *
   * @since 1.0.0
   */
  kind: 'Stopped';
}

export interface StopResultAlreadyStopped {
  /**
   * The runtime was already stopped when `stop()` was called.
   *
   * @since 1.0.0
   */
  kind: 'AlreadyStopped';
}

export type StopResult = StopResultStopped | StopResultAlreadyStopped;

export interface SendResultSent {
  /**
   * The payload was accepted for delivery.
   *
   * @since 1.0.0
   */
  kind: 'Sent';
}

export interface SendResultNotSent {
  /**
   * The payload was not accepted for delivery.
   *
   * @since 1.0.0
   */
  kind: 'NotSent';
  /**
   * Explains why the payload could not be delivered.
   *
   * @since 1.0.0
   */
  reason: SendFailureReason;
}

export type SendResult = SendResultSent | SendResultNotSent;

export interface ForgetPeerResultForgotten {
  /**
   * The peer trust state was removed.
   *
   * @since 1.0.0
   */
  kind: 'Forgotten';
}

export interface ForgetPeerResultNotFound {
  /**
   * No pinned trust state existed for the peer.
   *
   * @since 1.0.0
   */
  kind: 'NotFound';
}

export type ForgetPeerResult = ForgetPeerResultForgotten | ForgetPeerResultNotFound;

export interface PeerFoundEvent {
  /**
   * Indicates a peer has been discovered.
   *
   * @since 1.0.0
   */
  kind: 'Found';
  /**
   * Stable peer identifier.
   *
   * @since 1.0.0
   */
  peerId: string;
  /**
   * Current peer connection state.
   *
   * @since 1.0.0
   */
  state: PeerConnectionState;
}

export interface PeerStateChangedEvent {
  /**
   * Indicates a peer’s connection state changed.
   *
   * @since 1.0.0
   */
  kind: 'StateChanged';
  /**
   * Stable peer identifier.
   *
   * @since 1.0.0
   */
  peerId: string;
  /**
   * Current peer connection state.
   *
   * @since 1.0.0
   */
  state: PeerConnectionState;
}

export interface PeerLostEvent {
  /**
   * Indicates a peer is no longer reachable.
   *
   * @since 1.0.0
   */
  kind: 'Lost';
  /**
   * Stable peer identifier.
   *
   * @since 1.0.0
   */
  peerId: string;
}

export type PeerEvent = PeerFoundEvent | PeerStateChangedEvent | PeerLostEvent;

export interface MessageReceivedEvent {
  /**
   * The peer that originated the message.
   *
   * @since 1.0.0
   */
  originPeerId: string;
  /**
   * Base64-encoded message payload.
   *
   * @since 1.0.0
   */
  payload: Base64;
  /**
   * Epoch timestamp in milliseconds when the message was handled.
   *
   * @since 1.0.0
   */
  receivedAtEpochMillis: number;
  /**
   * Delivery priority used for the message.
   *
   * @since 1.0.0
   */
  priority: DeliveryPriority;
}


export interface StateEvent {
  state: MeshLinkState;
}

export type DiagnosticSeverity = 'DEBUG' | 'INFO' | 'WARN' | 'ERROR';

export type DiagnosticReason =
  | 'STATE_CHANGE'
  | 'TRUST_FAILURE'
  | 'ROUTE_CHANGE'
  | 'DELIVERY_RETRY'
  | 'DELIVERY_FAILURE'
  | 'TRANSFER_FAILURE'
  | 'POWER_CHANGE'
  | 'SIZE_LIMIT'
  | 'TRANSPORT_CHANGE';

export interface DiagnosticMetadata {
  /**
   * Additional diagnostic context keyed by a stable string.
   *
   * ```typescript
   * const metadata: DiagnosticMetadata = {
   *   routeId: 'route-42',
   *   hopCount: '3',
   * };
   * ```
   *
   * @since 1.0.0
   */
  [key: string]: string;
}

export interface DiagnosticEvent {
  /**
   * Stable diagnostic code for filtering and support.
   *
   * @since 1.0.0
   */
  code: string;
  /**
   * Severity of the diagnostic condition.
   *
   * @since 1.0.0
   */
  severity: DiagnosticSeverity;
  /**
   * Lifecycle stage or subsystem that emitted the event.
   *
   * @since 1.0.0
   */
  stage: string;
  /**
   * Optional peer suffix used for anonymized correlation.
   *
   * @since 1.0.0
   */
  peerSuffix?: string;
  /**
   * Optional machine-readable reason for the diagnostic.
   *
   * @since 1.0.0
   */
  reason?: DiagnosticReason;
  /**
   * Additional key/value metadata for debugging.
   *
   * ```typescript
   * const metadata = {
   *   routeId: 'route-42',
   *   hopCount: '3',
   * };
   * ```
   *
   * @since 1.0.0
   */
  metadata: DiagnosticMetadata;
}

export interface MeshLinkPermissionStatus {
  /**
   * Bluetooth permission state reported by the host platform.
   *
   * @since 1.0.0
   */
  bluetooth: PermissionState;
}

export interface MeshLinkPlugin extends Plugin {
  addListener(
    eventName: 'state',
    listenerFunc: (event: StateEvent) => void,
  ): Promise<PluginListenerHandle>;
  addListener(
    eventName: 'messageReceived',
    listenerFunc: (event: MessageReceivedEvent) => void,
  ): Promise<PluginListenerHandle>;
  addListener(
    eventName: 'peerFound',
    listenerFunc: (event: PeerFoundEvent) => void,
  ): Promise<PluginListenerHandle>;
  addListener(
    eventName: 'peerStateChanged',
    listenerFunc: (event: PeerStateChangedEvent) => void,
  ): Promise<PluginListenerHandle>;
  addListener(
    eventName: 'peerLost',
    listenerFunc: (event: PeerLostEvent) => void,
  ): Promise<PluginListenerHandle>;
  addListener(
    eventName: 'peerEvent',
    listenerFunc: (event: PeerEvent) => void,
  ): Promise<PluginListenerHandle>;
  addListener(
    eventName: 'diagnosticEvent',
    listenerFunc: (event: DiagnosticEvent) => void,
  ): Promise<PluginListenerHandle>;

  /**
   * Creates a runtime from configuration and begins emitting bridge events.
   *
   * ```typescript
   * const snapshot = await MeshLink.create({
   *   appId: 'com.example.meshlink',
   *   regulatoryRegion: 'EU',
   * });
   * console.log(`MeshLink started in ${snapshot.state} state`);
   * ```
   *
   * @example
   * const snapshot = await MeshLink.create({
   *   appId: 'com.example.meshlink',
   *   regulatoryRegion: 'EU',
   * });
   */
  create(config: MeshLinkConfig): Promise<MeshLinkRuntimeSnapshot>;

  /**
   * Starts MeshLink when the current lifecycle state permits a new hard run.
   *
   * ```typescript
   * const result = await MeshLink.start();
   * switch (result.kind) {
   *   case 'Started':
   *     break;
   *   case 'AlreadyRunning':
   *     break;
   *   case 'InvalidState':
   *     console.warn(`Cannot start from ${result.currentState}`);
   *     break;
   * }
   * ```
   *
   * @example
   * const result = await MeshLink.start();
   */
  start(): Promise<StartResult>;

  /**
   * Pauses MeshLink when the runtime is currently running.
   *
   * ```typescript
   * const result = await MeshLink.pause();
   * switch (result.kind) {
   *   case 'Paused':
   *   case 'AlreadyPaused':
   *     break;
   *   case 'InvalidState':
   *     console.warn(`Cannot pause from ${result.currentState}`);
   *     break;
   * }
   * ```
   *
   * @example
   * const result = await MeshLink.pause();
   */
  pause(): Promise<PauseResult>;

  /**
   * Resumes MeshLink when the runtime is currently paused.
   *
   * ```typescript
   * const result = await MeshLink.resume();
   * switch (result.kind) {
   *   case 'Resumed':
   *   case 'AlreadyRunning':
   *     break;
   *   case 'InvalidState':
   *     console.warn(`Cannot resume from ${result.currentState}`);
   *     break;
   * }
   * ```
   *
   * @example
   * const result = await MeshLink.resume();
   */
  resume(): Promise<ResumeResult>;

  /**
   * Stops MeshLink, clears in-memory runtime state, and ends the current hard run.
   *
   * ```typescript
   * const result = await MeshLink.stop();
   * if (result.kind === 'AlreadyStopped') {
   *   return;
   * }
   * ```
   *
   * @example
   * const result = await MeshLink.stop();
   */
  stop(): Promise<StopResult>;

  /**
   * Sends a payload toward a peer using the requested delivery priority.
   *
   * ```typescript
   * const result = await MeshLink.send({
   *   peerId: 'peer-123',
   *   payload: 'SGVsbG8=',
   *   priority: 'HIGH',
   * });
   * if (result.kind === 'NotSent') {
   *   console.warn(`Send failed: ${result.reason}`);
   * }
   * ```
   *
   * @example
   * const result = await MeshLink.send({
   *   peerId: 'peer-123',
   *   payload: 'SGVsbG8=',
   *   priority: 'HIGH',
   * });
   */
  send(options: SendOptions): Promise<SendResult>;

  /**
   * Removes the pinned trust state for one peer, if one exists.
   *
   * ```typescript
   * const result = await MeshLink.forgetPeer({
   *   peerId: 'peer-123',
   * });
   * if (result.kind === 'NotFound') {
   *   return;
   * }
   * ```
   *
   * @example
   * const result = await MeshLink.forgetPeer({
   *   peerId: 'peer-123',
   * });
   */
  forgetPeer(options: ForgetPeerOptions): Promise<ForgetPeerResult>;

  /**
   * Feeds battery information into the runtime's shared power-policy logic.
   *
   * ```typescript
   * await MeshLink.updateBattery({
   *   level: 0.72,
   *   isCharging: true,
   * });
   * ```
   *
   * @example
   * await MeshLink.updateBattery({
   *   level: 0.72,
   *   isCharging: true,
   * });
   */
  updateBattery(snapshot: BatterySnapshot): Promise<void>;

  /**
   * Reports the current Bluetooth-related permission state for the host app.
   *
   * ```typescript
   * const permissions = await MeshLink.checkPermissions();
   * if (permissions.bluetooth !== 'granted') {
   *   // Prompt the user or disable MeshLink-dependent UI.
   * }
   * ```
   *
   * @example
   * const permissions = await MeshLink.checkPermissions();
   */
  checkPermissions(): Promise<MeshLinkPermissionStatus>;

  /**
   * Prompts for Bluetooth-related permissions when supported on the platform.
   *
   * ```typescript
   * const permissions = await MeshLink.requestPermissions();
   * if (permissions.bluetooth !== 'granted') {
   *   // Keep the user on a setup screen and explain why Bluetooth is needed.
   * }
   * ```
   *
   * @example
   * const permissions = await MeshLink.requestPermissions();
   */
  requestPermissions(): Promise<MeshLinkPermissionStatus>;
}
