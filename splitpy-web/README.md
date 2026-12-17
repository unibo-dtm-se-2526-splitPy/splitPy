# splitpy-web

Single-page application for splitPy: React + TypeScript, consuming the REST API under /api/v1.

## Development

Requires Node.js 22 LTS.

    npm install
    npm run dev

The dev server listens on http://localhost:5173 and forwards `/api` to the API on
http://localhost:8000 (start it with `docker compose up` from the repository root).

Other scripts:

    npm run build    # type check and production bundle in dist/
    npm run lint     # oxlint
    npm run preview  # serve the production bundle
