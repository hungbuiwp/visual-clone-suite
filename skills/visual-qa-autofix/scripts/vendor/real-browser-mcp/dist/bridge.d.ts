interface BridgeOptions {
    port: number;
    maxRetries?: number;
    pingIntervalMs?: number;
    defaultTimeoutMs?: number;
}
export declare class ExtensionBridge {
    private wss;
    private client;
    private pendingRequests;
    private requestId;
    private port;
    private maxRetries;
    private pingIntervalMs;
    private defaultTimeoutMs;
    private pingTimer;
    private missedPongs;
    private connectionWaiters;
    constructor(options: BridgeOptions);
    start(): Promise<void>;
    private killStaleProcess;
    private tryListen;
    private startPingLoop;
    private stopPingLoop;
    private handleResponse;
    isConnected(): boolean;
    waitForConnection(timeoutMs?: number): Promise<void>;
    callTool(tool: string, params: Record<string, unknown>): Promise<unknown>;
    private sendToolCall;
    private rejectAllPending;
    stop(): void;
}
export {};
//# sourceMappingURL=bridge.d.ts.map