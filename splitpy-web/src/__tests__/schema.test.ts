import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'

const root = fileURLToPath(new URL('../../', import.meta.url))

describe('API types', () => {
  it('rnf06 committed types are the ones generated from the committed spec', () => {
    // If this fails: npm run generate:api
    const generated = execFileSync(
      `${root}node_modules/.bin/openapi-typescript`,
      ['../docs/openapi.json'],
      { cwd: root, encoding: 'utf8' },
    )
    expect(readFileSync(`${root}src/api/schema.d.ts`, 'utf8')).toBe(generated)
  })
})
