export const env = {
  appName: import.meta.env.VITE_APP_NAME || "ResolvIQ",
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1",
} as const;
