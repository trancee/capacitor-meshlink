export interface MeshLinkPlugin {
  echo(options: { value: string }): Promise<{ value: string }>;
}
