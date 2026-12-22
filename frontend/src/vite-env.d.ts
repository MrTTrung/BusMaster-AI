/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  /** Public support phone shown to customers. Unset: no phone is shown. */
  readonly VITE_SUPPORT_PHONE?: string;
  /** Public Zalo OA link (https only). Unset: no Zalo link is shown. */
  readonly VITE_SUPPORT_ZALO_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
