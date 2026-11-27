/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 后端地址，默认 http://localhost:8000 */
  readonly VITE_API_BASE?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}