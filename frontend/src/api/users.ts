import { apiClient, cleanParams, unwrapList } from "@/api/client";
import type {
  CreateUserRequest,
  Page,
  Permission,
  Role,
  RoleUpsertRequest,
  UpdateUserRequest,
  User,
  UserListParams,
  UserRef,
} from "@/types/api";

export async function listUsers(params?: UserListParams): Promise<Page<User>> {
  const { data } = await apiClient.get<Page<User>>("/users", { params: cleanParams(params) });
  return data;
}

export async function createUser(payload: CreateUserRequest): Promise<User> {
  const { data } = await apiClient.post<User>("/users", payload);
  return data;
}

export async function getUser(id: number): Promise<User> {
  const { data } = await apiClient.get<User>(`/users/${id}`);
  return data;
}

export async function updateUser(id: number, payload: UpdateUserRequest): Promise<User> {
  const { data } = await apiClient.put<User>(`/users/${id}`, payload);
  return data;
}

export async function setUserStatus(id: number, isActive: boolean): Promise<User> {
  const { data } = await apiClient.patch<User>(`/users/${id}/status`, { is_active: isActive });
  return data;
}

export async function setUserRoles(id: number, roleIds: number[]): Promise<User> {
  const { data } = await apiClient.put<User>(`/users/${id}/roles`, { role_ids: roleIds });
  return data;
}

export async function resetUserPassword(id: number, newPassword: string): Promise<void> {
  await apiClient.post(`/users/${id}/reset-password`, { new_password: newPassword });
}

export async function listUserOptions(): Promise<UserRef[]> {
  const { data } = await apiClient.get<UserRef[] | Page<UserRef>>("/users/options");
  return unwrapList(data);
}

export async function listRoles(): Promise<Role[]> {
  const { data } = await apiClient.get<Role[] | Page<Role>>("/roles");
  return unwrapList(data);
}

export async function createRole(payload: RoleUpsertRequest): Promise<Role> {
  const { data } = await apiClient.post<Role>("/roles", payload);
  return data;
}

export async function updateRole(id: number, payload: RoleUpsertRequest): Promise<Role> {
  const { data } = await apiClient.put<Role>(`/roles/${id}`, payload);
  return data;
}

export async function deleteRole(id: number): Promise<void> {
  await apiClient.delete(`/roles/${id}`);
}

export async function setRolePermissions(id: number, permissionIds: number[]): Promise<Role> {
  const { data } = await apiClient.put<Role>(`/roles/${id}/permissions`, {
    permission_ids: permissionIds,
  });
  return data;
}

export async function listPermissions(): Promise<Permission[]> {
  const { data } = await apiClient.get<Permission[] | Page<Permission>>("/permissions");
  return unwrapList(data);
}
