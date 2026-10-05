// Single source of truth for the CareerSync API base URL.
//
// Resolution order:
//   1. VITE_API_BASE  — explicit override (e.g. http://127.0.0.1:8099).
//                      Set it to an empty string to force same-origin relative calls.
//   2. Development    — http://localhost:8000, because `npm run dev` serves the UI
//                      from Vite (5173) while FastAPI runs separately on 8000.
//   3. Production     — window.location.origin, so the build served by FastAPI
//                      calls its own host on whatever port it was started with.
const API_BASE =
  import.meta.env.VITE_API_BASE ??
  (import.meta.env.DEV ? 'http://localhost:8000' : window.location.origin);

export default API_BASE;
