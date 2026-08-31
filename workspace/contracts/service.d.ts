/**
 * @contract MultiAgents Enterprise Service Specification
 * @version 1.0.0
 */

export interface IServiceRequest {
  id: string;
  action: string;
  payload: Record<string, unknown>;
  timestamp: number;
}

export interface IServiceResponse {
  success: boolean;
  code: number;
  data: Record<string, unknown>;
  error?: string;
  executionTimeMs: number;
}

export interface IContractHandler {
  process(req: IServiceRequest): Promise<IServiceResponse>;
  validate(payload: Record<string, unknown>): boolean;
  healthCheck(): { status: "healthy"; version: string };
}