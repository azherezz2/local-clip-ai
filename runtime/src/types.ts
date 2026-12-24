export type Compatibility='SUPPORTED'|'PARTIALLY_SUPPORTED'|'UNSUPPORTED'|'INCOMPLETE'|'UNKNOWN';
export interface LocalModel {id:string;name:string;path:string;format:string;architecture:string|null;sizeBytes:number;compatibility:Compatibility;status:string;reason:string|null;tasks:string[];}
