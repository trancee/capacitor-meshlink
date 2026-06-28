import { WebPlugin } from '@capacitor/core';

import type { MeshLinkPlugin } from './definitions';

export class MeshLinkWeb extends WebPlugin implements MeshLinkPlugin {
  async echo(options: { value: string }): Promise<{ value: string }> {
    console.log('ECHO', options);
    return options;
  }
}
