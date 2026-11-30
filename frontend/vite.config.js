import { defineConfig } from 'vite';
import path from 'path';
import react from '@vitejs/plugin-react';
// Backend default port comes from the project shared manifest (default_port: 8765).
var BACKEND_PORT = Number(process.env.VITE_BACKEND_PORT) || 8765;
var BACKEND_TARGET = "http://127.0.0.1:".concat(BACKEND_PORT);
export default defineConfig({
    plugins: [react()],
    resolve: {
        alias: {
            '@': path.resolve(__dirname, 'src'),
        },
    },
    server: {
        host: '127.0.0.1',
        port: 5173,
        proxy: {
            '/api': {
                target: BACKEND_TARGET,
                changeOrigin: true,
            },
            '/ws': {
                target: BACKEND_TARGET,
                ws: true,
                changeOrigin: true,
            },
        },
    },
    build: {
        outDir: 'dist',
        sourcemap: false,
        emptyOutDir: true,
    },
});
