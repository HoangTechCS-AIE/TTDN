type ValueOf<T> = T[keyof T];

export const USER_ROLES = {
  employee: "employee",
  admin: "admin",
} as const;

export type UserRole = ValueOf<typeof USER_ROLES>;

export const DEFAULT_EMPLOYEE_ROLE = USER_ROLES.employee;

export const EMPLOYEE_ROLE_OPTIONS: ReadonlyArray<{
  value: UserRole;
  label: string;
}> = [
  { value: USER_ROLES.employee, label: "Employee" },
  { value: USER_ROLES.admin, label: "Admin" },
];

export function isAdminRole(role?: string | null): boolean {
  return role === USER_ROLES.admin;
}

export function getUserRoleLabel(role?: string | null): string {
  return isAdminRole(role) ? "Admin" : "Employee";
}

export function getUserRoleBadgeClasses(role?: string | null): string {
  return isAdminRole(role)
    ? "bg-primary/10 text-primary"
    : "bg-surface-container text-on-surface-variant";
}

export const TICKET_TYPES = {
  leave: "leave",
  missingCheckin: "missing_checkin",
} as const;

export type TicketType = ValueOf<typeof TICKET_TYPES>;

export const TICKET_STATUSES = {
  submitted: "submitted",
  approved: "approved",
  rejected: "rejected",
} as const;

export type TicketStatus = ValueOf<typeof TICKET_STATUSES>;

export type ReviewableTicketStatus = Exclude<
  TicketStatus,
  typeof TICKET_STATUSES.submitted
>;
