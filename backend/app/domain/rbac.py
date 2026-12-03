from enum import StrEnum

from app.domain.enums import RoleCode


class Permission(StrEnum):
    HOSPITALS_MANAGE = "hospitals:manage"
    HOSPITAL_READ = "hospital:read"
    DEPARTMENTS_MANAGE = "departments:manage"
    USERS_MANAGE = "users:manage"
    USERS_READ = "users:read"
    DOCTORS_MANAGE = "doctors:manage"
    ROOMS_MANAGE = "rooms:manage"
    DISPLAYS_MANAGE = "displays:manage"
    DISPLAY_SNAPSHOT_READ = "display:snapshot:read"
    PATIENTS_READ = "patients:read"
    PATIENTS_WRITE = "patients:write"
    PATIENTS_IMPORT = "patients:import"
    APPOINTMENTS_MANAGE = "appointments:manage"
    QUEUE_READ = "queue:read"
    QUEUE_CALL = "queue:call"
    QUEUE_CONSULTATION = "queue:consultation"
    QUEUE_PRIORITY_OVERRIDE = "queue:priority:override"
    QUEUE_TRANSFER = "queue:transfer"
    ANNOUNCEMENTS_MANAGE = "announcements:manage"
    REPORTS_READ = "reports:read"
    REPORTS_EXPORT = "reports:export"
    AUDIT_READ = "audit:read"
    SETTINGS_MANAGE = "settings:manage"


ROLE_PERMISSIONS: dict[RoleCode, frozenset[Permission]] = {
    RoleCode.SUPER_ADMIN: frozenset(Permission),
    RoleCode.HOSPITAL_ADMIN: frozenset(
        {
            Permission.HOSPITAL_READ,
            Permission.DEPARTMENTS_MANAGE,
            Permission.USERS_MANAGE,
            Permission.USERS_READ,
            Permission.DOCTORS_MANAGE,
            Permission.ROOMS_MANAGE,
            Permission.DISPLAYS_MANAGE,
            Permission.PATIENTS_READ,
            Permission.PATIENTS_WRITE,
            Permission.PATIENTS_IMPORT,
            Permission.APPOINTMENTS_MANAGE,
            Permission.QUEUE_READ,
            Permission.QUEUE_CALL,
            Permission.QUEUE_PRIORITY_OVERRIDE,
            Permission.QUEUE_TRANSFER,
            Permission.ANNOUNCEMENTS_MANAGE,
            Permission.REPORTS_READ,
            Permission.REPORTS_EXPORT,
            Permission.AUDIT_READ,
            Permission.SETTINGS_MANAGE,
        }
    ),
    RoleCode.RECEPTIONIST: frozenset(
        {
            Permission.HOSPITAL_READ,
            Permission.PATIENTS_READ,
            Permission.PATIENTS_WRITE,
            Permission.PATIENTS_IMPORT,
            Permission.APPOINTMENTS_MANAGE,
            Permission.QUEUE_READ,
            Permission.QUEUE_CALL,
            Permission.QUEUE_TRANSFER,
        }
    ),
    RoleCode.DOCTOR: frozenset(
        {
            Permission.HOSPITAL_READ,
            Permission.PATIENTS_READ,
            Permission.QUEUE_READ,
            Permission.QUEUE_CALL,
            Permission.QUEUE_CONSULTATION,
            Permission.QUEUE_TRANSFER,
        }
    ),
    RoleCode.NURSE: frozenset(
        {
            Permission.HOSPITAL_READ,
            Permission.PATIENTS_READ,
            Permission.QUEUE_READ,
            Permission.QUEUE_CALL,
            Permission.QUEUE_PRIORITY_OVERRIDE,
            Permission.QUEUE_TRANSFER,
        }
    ),
    RoleCode.QUEUE_OPERATOR: frozenset(
        {
            Permission.HOSPITAL_READ,
            Permission.PATIENTS_READ,
            Permission.QUEUE_READ,
            Permission.QUEUE_CALL,
            Permission.QUEUE_TRANSFER,
        }
    ),
    RoleCode.DISPLAY_DEVICE: frozenset(
        {
            Permission.DISPLAY_SNAPSHOT_READ,
        }
    ),
    RoleCode.AUDITOR: frozenset(
        {
            Permission.HOSPITAL_READ,
            Permission.REPORTS_READ,
            Permission.AUDIT_READ,
        }
    ),
}


def resolve_permissions(roles: set[RoleCode] | list[RoleCode]) -> frozenset[Permission]:
    perms: set[Permission] = set()
    for role in roles:
        perms.update(ROLE_PERMISSIONS.get(role, frozenset()))
    return frozenset(perms)


def has_permission(roles: set[RoleCode] | list[RoleCode], required: Permission) -> bool:
    return required in resolve_permissions(roles)
