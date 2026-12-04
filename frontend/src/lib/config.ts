const apiUrl = process.env.NEXT_PUBLIC_API_URL;

if (!apiUrl) {
  throw new Error(
    "NEXT_PUBLIC_API_URL is missing. Copy frontend/.env.example to frontend/.env.local and restart `npm run dev`.",
  );
}

// Remove trailing slashes so `${API_URL}/ask` never becomes "//ask".
export const API_URL = apiUrl.replace(/\/+$/, "");