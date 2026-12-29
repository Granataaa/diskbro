import { useToken } from "./useToken";

export function useIsLoggedIn(): boolean {
  return useToken() !== null;
}
