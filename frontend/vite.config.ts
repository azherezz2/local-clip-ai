import {defineConfig} from 'vite';
import react from '@vitejs/plugin-react';
import {fileURLToPath} from 'node:url';
import {resolve} from 'node:path';
const backend=process.env.API_PROXY_TARGET||'http://127.0.0.1:8000';
const frontendRoot=fileURLToPath(new URL('.',import.meta.url));
export default defineConfig({root:frontendRoot,plugins:[react()],server:{host:'0.0.0.0',allowedHosts:['aiytshortgeneratorechanted.kiospanel.my.id'],proxy:{'/api':backend,'/ws':{target:backend.replace(/^http/,'ws'),ws:true}}},build:{outDir:resolve(frontendRoot,'dist'),emptyOutDir:true}});
