/**
 * @contract MultiAgents Authentication & User Management Specification
 * @version 1.0.0
 */

export interface IUserCredentials {
  username: string;
  passwordHash: string;
  email?: string;
}

export interface IAuthTokenResponse {
  accessToken: string;
  tokenType: "Bearer";
  expiresIn: number;
  refreshToken?: string;
  userId: string;
}

export interface IAuthServiceContract {
  authenticate(credentials: IUserCredentials): Promise<IAuthTokenResponse>;
  validateToken(token: string): boolean;
  revokeToken(token: string): Promise<boolean>;
}