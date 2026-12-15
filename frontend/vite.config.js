import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development, Vite serves the app on :5173 and forwards /api to FastAPI
// (uvicorn src.main:app --reload, on :8000). In production FastAPI serves the
// built app from frontend/dist, so the app and the API share one origin.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "/api": "http://localhost:8000" },
  },
});
