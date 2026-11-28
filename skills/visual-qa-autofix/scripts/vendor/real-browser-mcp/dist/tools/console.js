import { z } from 'zod';
import { textResult } from './types.js';
export const consoleTool = {
    name: 'browser_console',
    description: 'Read console messages (log, warn, error) from the browser',
    inputSchema: z.object({
        clear: z.boolean().optional().default(false).describe('Clear messages after reading'),
    }),
    async handler(bridge, params) {
        const result = await bridge.callTool('browser_console', params);
        return textResult(JSON.stringify(result, null, 2));
    },
};
//# sourceMappingURL=console.js.map