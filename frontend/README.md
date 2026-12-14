# Knowbase frontend

Next.js application using TypeScript. The frontend communicates with the FastAPI backend through its versioned HTTP API.

## Planned structure

```text
frontend/
├── src/
│   ├── app/
│   ├── components/
│   ├── features/
│   ├── lib/
│   └── types/
├── public/
├── package.json
└── README.md
```

The UI will be implemented after the backend contracts and core workflows are established. Never place database credentials, JWT signing secrets, or AI provider keys in frontend environment variables.
