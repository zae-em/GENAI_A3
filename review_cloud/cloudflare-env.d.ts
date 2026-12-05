declare namespace Cloudflare {
  interface Env {
    DB?: D1Database;
    BUCKET?: R2Bucket;
    REVIEW_TOKEN_HASHES?: string;
    REVIEW_EXPORT_HASH?: string;
  }
}
