import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import path from 'node:path'

// Vite config — https://vitejs.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  server: {
    port: parseInt(process.env.PORT || '5173'),
    proxy: {
      '/api': {
        target: process.env.CIPHER_BACKEND_ORIGIN || 'http://127.0.0.1:8444',
        changeOrigin: true,
        timeout: 0,
        proxyTimeout: 0,
      },
    },
  },
  preview: {
    port: parseInt(process.env.PORT || '5173'),
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (!id.includes('node_modules')) return undefined
          if (id.includes('react-dom') || id.includes('/react/')) return 'vendor-react'
          if (id.includes('lucide-react')) return 'vendor-icons'
          if (id.includes('@supabase/')) return 'vendor-supabase'
          if (id.includes('framer-motion') || id.includes('motion')) return 'vendor-motion'
          if (id.includes('three')) return 'vendor-three'
          return undefined
        },
      },
    },
  },
})
