import { apiRequest } from "./client";

export type Credentials = {
  username: string;
  password: string;
};

export type User = {
  id: number;
  username: string;
};

export type AccessToken = {
  access_token: string;
  token_type: "bearer";
};

export function register(credentials: Credentials): Promise<User> {
  return apiRequest<User>("/auth/register", { method: "POST", body: credentials });
}

/** Only asks for the token: `startSession` is what logs the user in. */
export function logIn(credentials: Credentials): Promise<AccessToken> {
  return apiRequest<AccessToken>("/auth/login", { method: "POST", body: credentials });
}

export function getCurrentUser(): Promise<User> {
  return apiRequest<User>("/users/me");
}
