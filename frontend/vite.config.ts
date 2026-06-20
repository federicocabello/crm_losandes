import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

export default defineConfig({
  build: {
    outDir: '../static/dist',
    manifest: 'manifest.json',
    emptyOutDir: true,
  },
  plugins: [
    react({
      babel: { plugins: [['babel-plugin-react-compiler']] },
    }),
    tailwindcss(),
  ],
})
