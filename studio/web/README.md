# LOOM Studio Web

Start the local API from the repository root:

```bash
uv run --extra studio uvicorn loom.studio.server.app:app --port 8765
```

In another terminal:

```bash
cd studio/web
npm install
npm run dev       # http://localhost:5173
npm run test      # conversion unit tests
npm run build     # production build
```

The Vite dev server proxies `/api` to the backend. The canvas preserves arbitrary registry node types, converts specs and layout to/from React Flow, and supports local editing, validation, and CRUD save.
