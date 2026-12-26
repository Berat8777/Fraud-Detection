/* global process */
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig(({ mode }) => {
  // The API key comes from the .env file of the whole project and stays in the dev server.
  const env = loadEnv(mode, '..', 'API_KEY')
  return {
    plugins: [react(), tailwindcss()],
    server: {
      proxy: {
        '/api': {
          target: 'http://localhost:8000',
          headers: { 'X-API-Key': env.API_KEY ?? process.env.API_KEY ?? '' },
        },
      },
    },
  }
})
