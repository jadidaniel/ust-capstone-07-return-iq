# ReturnIQ UI

Next.js 15 (App Router) frontend for ReturnIQ. Talks to the FastAPI backend (see `../docs/api_contract.md`).

## Run

```
npm install
npm run dev        # add -p <port> to choose a port
```

Backend is expected at http://localhost:8000 (override with `NEXT_PUBLIC_API_URL`).
Sign in at `/login` with a demo user (`analyst.t01`, `manager.t01`, `analyst.t02`, `manager.t02`; password `demo1234`).

Checks: `npx tsc --noEmit`, `npm run lint`, `npm run build`.
