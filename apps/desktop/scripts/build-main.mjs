import { build } from 'esbuild';

await build({
  entryPoints: ['src/main/main.ts', 'src/main/preload.ts'],
  outdir: 'dist-electron',
  bundle: true,
  platform: 'node',
  format: 'cjs',
  target: 'node22',
  external: ['electron', 'uiohook-napi'],
  outExtension: { '.js': '.cjs' },
  logLevel: 'info',
});
