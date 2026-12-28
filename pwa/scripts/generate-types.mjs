// Regenerates src/contract/types.ts from the shared JSON Schema.
// Usage: npm run generate:types
import { readFile, writeFile } from 'node:fs/promises';
import { compile } from 'json-schema-to-typescript';

const schemaUrl = new URL('../../contract/sync-file.schema.json', import.meta.url);
const outputUrl = new URL('../src/contract/types.ts', import.meta.url);

const schema = JSON.parse(await readFile(schemaUrl, 'utf-8'));
const types = await compile(schema, 'SyncFile', {
  bannerComment: '/* Generated from contract/sync-file.schema.json by scripts/generate-types.mjs. Do not edit. */',
  additionalProperties: false,
  unreachableDefinitions: true,
  style: { singleQuote: true },
});

await writeFile(outputUrl, types);
console.log(`Wrote ${outputUrl.pathname}`);
