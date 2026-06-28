import { WebPlugin } from '@capacitor/core';

import type {
  BatterySnapshot,
  ForgetPeerOptions,
  ForgetPeerResult,
  MeshLinkConfig,
  MeshLinkPermissionStatus,
  MeshLinkPlugin,
  MeshLinkRuntimeSnapshot,
  PauseResult,
  ResumeResult,
  SendOptions,
  SendResult,
  StartResult,
  StopResult,
} from './definitions';

export class MeshLinkWeb extends WebPlugin implements MeshLinkPlugin {
  private nativeOnly(): never {
    throw this.unavailable('MeshLink is only available on Android and iOS.');
  }

  async create(_config: MeshLinkConfig): Promise<MeshLinkRuntimeSnapshot> {
    return this.nativeOnly();
  }

  async start(): Promise<StartResult> {
    return this.nativeOnly();
  }

  async pause(): Promise<PauseResult> {
    return this.nativeOnly();
  }

  async resume(): Promise<ResumeResult> {
    return this.nativeOnly();
  }

  async stop(): Promise<StopResult> {
    return this.nativeOnly();
  }

  async send(_options: SendOptions): Promise<SendResult> {
    return this.nativeOnly();
  }

  async forgetPeer(_options: ForgetPeerOptions): Promise<ForgetPeerResult> {
    return this.nativeOnly();
  }

  async updateBattery(_snapshot: BatterySnapshot): Promise<void> {
    return this.nativeOnly();
  }

  async checkPermissions(): Promise<MeshLinkPermissionStatus> {
    return this.nativeOnly();
  }

  async requestPermissions(): Promise<MeshLinkPermissionStatus> {
    return this.nativeOnly();
  }
}
