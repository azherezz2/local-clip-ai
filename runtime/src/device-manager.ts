import os from 'node:os';
export function deviceInfo(){return {device:'cpu',webgpu:false,availableMemoryBytes:os.freemem(),totalMemoryBytes:os.totalmem(),cpuCount:os.cpus().length};}
