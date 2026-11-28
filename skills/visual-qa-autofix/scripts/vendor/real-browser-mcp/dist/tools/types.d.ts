import { z } from 'zod';
import type { ExtensionBridge } from '../bridge.js';
export interface ToolResult {
    [key: string]: unknown;
    content: Array<{
        type: 'text';
        text: string;
    } | {
        type: 'image';
        data: string;
        mimeType: string;
    }>;
    isError?: boolean;
}
export interface ToolDefinition {
    name: string;
    description: string;
    inputSchema: z.ZodObject<z.ZodRawShape>;
    handler: (bridge: ExtensionBridge, params: Record<string, unknown>) => Promise<ToolResult>;
}
export declare function textResult(text: string): ToolResult;
export declare function errorResult(message: string): ToolResult;
export declare function imageResult(base64: string, mimeType?: string): ToolResult;
//# sourceMappingURL=types.d.ts.map