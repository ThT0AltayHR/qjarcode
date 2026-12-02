// Unit test for release fallback parsing (GitHub releases + PyPI) with mocked fetch/KV/cache.
// Run: npx esbuild src/release.ts --bundle --format=esm --platform=neutral --outfile=/tmp/release.mjs && node tests/release_unit.mjs
import assert from "node:assert";
globalThis.caches = { default: { match: async () => undefined, put: async () => {} } };
globalThis.fetch = async (url) => {
  if (String(url).includes("api.github.com")) return new Response(JSON.stringify([
    { tag_name: "brain-3.7", draft: false, body: "", assets: [{ name: "x.zip", size: 1, browser_download_url: "z" }] },
    { tag_name: "v1.2.0+5", draft: false, body: "## TR\nYeni güncelleme ekranı\n## EN\nNew update screen\nmin_supported_apk_code: 3\nmin_supported_cli: 1.0.0",
      assets: [{ name: "QJarCode.apk", size: 52428800, digest: "sha256:" + "ab".repeat(32), browser_download_url: "https://github.com/x/releases/download/v1.2.0+5/QJarCode.apk" }] },
  ]), { status: 200 });
  if (String(url).includes("pypi.org")) return new Response(JSON.stringify({ info: { version: "1.3.1" } }), { status: 200 });
  return new Response("", { status: 404 });
};
const { releaseInfo, releaseCheck, cmpVersion } = await import("/tmp/release.mjs");
let kvVal = null;
const env = { KV: { get: async () => kvVal }, CLI_VERSION: "1.0.0", APK_VERSION: "1.0.0", APK_VERSION_CODE: "1", APK_URL: "d", PYPI_URL: "p", GITHUB_URL: "https://github.com/ThT0AltayHR/qjarcode" };
const r = await releaseInfo(env);
assert.equal(r.cli_version, "1.3.1"); assert.equal(r.apk_version, "1.2.0"); assert.equal(r.apk_version_code, 5);
assert.equal(r.apk_size, 52428800); assert.equal(r.apk_sha256, "ab".repeat(32)); assert.equal(r.min_supported_apk_code, 3);
assert.equal(r.changelog_tr, "Yeni güncelleme ekranı"); assert.ok(r.changelog_en.startsWith("New update screen"));
let c = await releaseCheck(env, new URL("https://x/?platform=android&version=2"));
assert.equal(c.update_available, true); assert.equal(c.mandatory, true);
c = await releaseCheck(env, new URL("https://x/?platform=android&version=1.1.0%2B4"));
assert.equal(c.update_available, true); assert.equal(c.mandatory, false);
c = await releaseCheck(env, new URL("https://x/?platform=cli&version=1.3.1"));
assert.equal(c.update_available, false);
kvVal = { cli_version: "2.0.0", min_supported_cli: "1.5.0" };
c = await releaseCheck(env, new URL("https://x/?platform=cli&version=1.3.1"));
assert.equal(c.update_available, true); assert.equal(c.mandatory, true); assert.equal(c.latest, "2.0.0");
assert.equal(cmpVersion("1.10.0", "1.9.9"), 1); assert.equal(cmpVersion("v1.0", "1.0.0"), 0);
console.log("release unit tests: all passed");

// --- release.json manifest (download CDN, no API rate limit) and last-good KV fallback
{
  const mod = await import("/tmp/release.mjs?manifest");
  const store = {};
  const env2 = { ...env, KV: { get: async (k) => (k in store ? JSON.parse(store[k]) : null), put: async (k, v) => { store[k] = v; } } };
  globalThis.fetch = async (url) => {
    const u = String(url);
    if (u.endsWith("/releases/latest/download/release.json")) return new Response(JSON.stringify({ version: "1.0.0", version_code: 109, size: 50706695, sha256: "cd".repeat(32), url: "https://github.com/x/releases/download/v1.0.0/QJarCode.apk" }), { status: 200 });
    if (u.includes("api.github.com")) throw new Error("API must not be called when release.json exists");
    return new Response("", { status: 404 });
  };
  const r2 = await mod.releaseInfo(env2);
  assert.equal(r2.apk_version_code, 109); assert.equal(r2.apk_size, 50706695); assert.equal(r2.apk_sha256, "cd".repeat(32));
  assert.ok(store.release_upstream_last, "last good release saved");
  const c2 = await mod.releaseCheck(env2, new URL("https://x/?platform=android&version=1.0.0%2B104"));
  assert.equal(c2.update_available, true);
  const c3 = await mod.releaseCheck(env2, new URL("https://x/?platform=android&version=1.0.0%2B109"));
  assert.equal(c3.update_available, false);
  console.log("release.json manifest OK");
}
{
  // GitHub fully unavailable (rate limited) → falls back to the last good release from KV
  const mod = await import("/tmp/release.mjs?ratelimited");
  const store = { release_upstream_last: JSON.stringify({ apk_version: "1.0.0", apk_version_code: 109, apk_url: "https://github.com/x/QJarCode.apk", apk_size: 1, apk_sha256: "ef".repeat(32) }) };
  const env3 = { ...env, KV: { get: async (k) => (k in store ? JSON.parse(store[k]) : null), put: async (k, v) => { store[k] = v; } } };
  globalThis.fetch = async () => new Response("rate limited", { status: 403 });
  const r3 = await mod.releaseInfo(env3);
  assert.equal(r3.apk_version_code, 109); assert.equal(r3.apk_sha256, "ef".repeat(32));
  console.log("rate-limit fallback OK");
}
