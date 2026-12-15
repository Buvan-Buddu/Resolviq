export type RoleCode =
  | "CARDHOLDER"
  | "DISPUTE_ANALYST"
  | "DISPUTE_SUPERVISOR"
  | "OPERATIONS_MANAGER"
  | "ADMINISTRATOR";

export interface AuthenticatedUser {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  roles: RoleCode[];
  permissions: string[];
  cardholder_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthenticatedUser;
}

export interface RegisterPayload {
  email: string;
  full_name: string;
  password: string;
  phone_number?: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
}

export function getDefaultRouteForRoles(roles: RoleCode[]): string {
  if (roles.includes("ADMINISTRATOR")) return "/admin";
  if (roles.includes("OPERATIONS_MANAGER")) return "/operations";
  if (roles.includes("DISPUTE_SUPERVISOR")) return "/supervisor";
  if (roles.includes("DISPUTE_ANALYST")) return "/analyst";
  if (roles.includes("CARDHOLDER")) return "/cardholder";
  return "/profile";
}
