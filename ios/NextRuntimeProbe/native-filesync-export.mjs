// SPDX-License-Identifier: 0BSD
export function createNativeFilesyncExport(path, { base = globalThis.location?.href, document = globalThis.document } = {}) {
    const origin = new URL(base);
    if (origin.protocol !== 'http:' || origin.hostname !== '127.0.0.1' || !origin.port || origin.username || origin.password) {
        throw new Error('The local app session is unavailable.');
    }
    if (typeof path !== 'string' || !path || new TextEncoder().encode(path).length > 2048
            || path.includes('\0') || path.includes('\\') || /^[A-Za-z]:/.test(path)
            || path.split('/').some(part => !part || part === '.' || part === '..')) {
        throw new Error('Choose a file inside this app’s sync folder.');
    }
    const target = new URL('/api/v1/filesync/content', origin);
    target.searchParams.set('path', path);
    const link = document.createElement('a');
    link.href = target.href;
    link.download = path.split('/').at(-1);
    link.hidden = true;
    document.body.appendChild(link);
    try { link.click(); } finally { link.remove(); }
    return target.href;
}
