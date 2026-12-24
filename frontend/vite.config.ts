import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';
const backend=process.env.API_PROXY_TARGET||'http://127.0.0.1:8000';
export default defineConfig({root:'.',plugins:[react()],server:{host:'0.0.0.0',allowedHosts:['aiytshortgeneratorechanted.kiospanel.my.id'],proxy:{'/api':backend,'/ws':{target:backend.replace(/^http/,'ws'),ws:true}}},build:{outDir:'dist',emptyOutDir:true}});
