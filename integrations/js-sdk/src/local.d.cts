declare const core: {version:string;parseCSV(text:string,delimiter?:string):{columns:string[];rows:string[][];lines:number[]};auditTables(options:unknown):Promise<any>};
export = core;
