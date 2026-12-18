import { fileURLToPath, URL } from 'node:url'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  // react() : JSX et rechargement à chaud · tailwindcss() : génère les classes utilitaires
  plugins: [react(), tailwindcss()],
  resolve: {
    // « @/ » pointe vers src/ : import { Button } from '@/components/ui/Button'
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
})
