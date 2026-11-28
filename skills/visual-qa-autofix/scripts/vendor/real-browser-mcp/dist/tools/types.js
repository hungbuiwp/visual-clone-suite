export function textResult(text) {
    return { content: [{ type: 'text', text }] };
}
export function errorResult(message) {
    return { content: [{ type: 'text', text: `Error: ${message}` }], isError: true };
}
export function imageResult(base64, mimeType = 'image/png') {
    return { content: [{ type: 'image', data: base64, mimeType }] };
}
//# sourceMappingURL=types.js.map