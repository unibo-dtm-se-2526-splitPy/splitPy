# splitpy-web

Single-page application for splitPy: React + TypeScript, consuming the REST API under /api/v1.

## Development

Requires Node.js 22 LTS.

    npm install
    npm run dev

The dev server listens on http://localhost:5173 and forwards `/api` to the API on
http://localhost:8000 (start it with `docker compose up` from the repository root).

Other scripts:

    npm run build         # type check and production bundle in dist/
    npm run lint          # oxlint
    npm test              # vitest
    npm run preview       # serve the production bundle
    npm run generate:api  # regenerate src/api/schema.d.ts from docs/openapi.json

## API client

`src/api/client.ts` wraps openapi-fetch with the types generated from the committed spec
(`docs/openapi.json`), and sends the token as `Authorization: Bearer`. When the API changes,
export the spec again and run `npm run generate:api`: a test fails while the two are out of step.
