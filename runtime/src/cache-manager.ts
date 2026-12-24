import path from 'node:path';
export function cacheDirectory(){return path.resolve(process.env.TRANSFORMERS_CACHE||'./data/transformers-cache');}
