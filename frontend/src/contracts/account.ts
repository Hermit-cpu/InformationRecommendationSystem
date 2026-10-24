export type Role = "reader" | "admin";
export type AccountStatus = "active" | "disabled";

export interface UserAccount {
  id: string;
  username: string;
  display_name: string;
  roles: Role[];
  status: AccountStatus;
  must_change_password: boolean;
}

export interface Session {
  authenticated: boolean;
  user: UserAccount | null;
  must_change_password: boolean;
}
