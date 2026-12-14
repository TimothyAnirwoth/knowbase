# Knowbase frontend

Next.js 15 App Router application using React 19 and TypeScript.

## Setup

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Set `NEXT_PUBLIC_API_URL` to the FastAPI API root (default: `http://localhost:8000/api/v1`). The backend must allow the frontend origin through its CORS configuration.

## Included workflows

- Register and sign in using the FastAPI authentication endpoints.
- Short-lived browser-session token storage with refresh-token rotation.
- Create and browse knowledge bases.
- Upload PDF, DOCX, TXT, and Markdown documents; queue processing and inspect status.
- Create conversations, ask questions, and inspect persisted source references.

The frontend does not contain provider keys or database credentials. Browser-session storage is used for this early implementation; it is JavaScript-accessible and is not equivalent to an HttpOnly cookie. A production deployment should move token handling behind a secure backend-for-frontend or HttpOnly, Secure, SameSite cookies.

## Scripts

- `npm run dev`
- `npm run lint`
- `npm run typecheck`
- `npm run build`
