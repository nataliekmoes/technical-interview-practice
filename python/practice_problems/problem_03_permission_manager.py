"""
=============================================================================
INTERVIEW PROBLEM 3: Permission Manager (RBAC)
Difficulty: Senior Software Engineer | Estimated time: 45 min
=============================================================================

CONTEXT
-------
Almost every production application has some form of Role-Based Access Control:
a SaaS product with admin/member/viewer tiers, a dev tool with repo-level
permissions, a document platform with edit/comment/view roles, etc.

You're implementing an in-memory RBAC engine from scratch. The data
structures are up to you — the class's public interface is what matters.

HOW IT WORKS
------------
  - Roles hold a set of permission strings (e.g. "billing:read", "users:write").
  - Users are assigned one or more roles.
  - A user "has" a permission if any of their roles grant it.
  - In Part 2, roles can inherit from a parent role (permissions flow downward).
  - In Part 3, permission strings use "resource:action" format with wildcards.

  My Notes:
    Role -> Permission(s)
    User -> Role(s)
    Child Role Perms = { Parent Role Perms + Child Role Perms }
    Perms can be *:action or action:*

NOTES
-----
  - Users do not need to be pre-registered. Assigning a role to a user_id
    that hasn't been seen before creates the user implicitly.
  - You may assume no cycles will be introduced in the role hierarchy.
  - Choose whatever internal data structures you like (dicts, sets, etc.).
  - role_id and user_id are caller-supplied string slugs (e.g. "admin", "alice").
  - All mutable state MUST be stored in instance variables set in __init__.
    Class-level variables will bleed state between PermissionManager instances
    and between test runs.

EXAMPLE
-------
  pm = PermissionManager()
  pm.create_role("admin", ["users:write", "billing:read"])
  pm.create_role("viewer", ["posts:read"])
  pm.assign_role("alice", "admin")
  pm.assign_role("bob", "viewer")

  pm.has_permission("alice", "billing:read")   # -> True
  pm.has_permission("alice", "posts:read")     # -> False
  pm.has_permission("bob", "users:write")      # -> False
  pm.get_all_permissions("alice")              # -> {"users:write", "billing:read"}
  pm.get_role_permissions("admin")             # -> {"users:write", "billing:read"}
=============================================================================
"""

# RUN TESTS:
#  pytest python/tests/test_problem_03_permission_manager.py

from typing import Iterable, Optional


class Role:
    _role_id: str
    _scoped_permissions: set[str]
    _parent: Role

    def __init__(self, role_id: str, permissions: Iterable[str] = None):
        self._role_id = role_id
        self._scoped_permissions = set(permissions or [])
        self._parent = None

    def add_permission(self, permission_str: str) -> None:
        if not self.has_permission(permission_str):
            self._scoped_permissions.add(permission_str)

    def revoke_permission(self, permission_str: str) -> None:
        self._scoped_permissions.discard(permission_str)

    def set_parent(self, parent: Role) -> None:
        if parent == self:
            raise ValueError(
                f"Parent role {parent.parent_id} may not be the same as child role {self.parent_id}"
            )

        self._parent = parent

    def has_permission(self, permission: str) -> bool:
        if permission in self.permissions:
            return True

    def __eq__(self, value: Role) -> bool:
        return value.parent_id == self.parent_id and value.role_id == self.role_id

    @property
    def role_id(self) -> str:
        return self._role_id

    @property
    def permissions(self) -> set[str]:
        return self._scoped_permissions.union(
            self._parent.permissions if self._parent else []
        )

    @property
    def scoped_permissions(self) -> set[str]:
        return {*self._scoped_permissions}

    @property
    def parent_id(self) -> str:
        return self._parent.role_id if self._parent else None


class User:
    _user_id: str
    _roles: dict[str, Role]

    def __init__(self, user_id: str):
        self._user_id = user_id
        self._roles = {}

    def assign_role(self, role: Role) -> None:
        if role:
            self._roles[role.role_id] = role

    def revoke_role(self, role: Role) -> None:
        if role:
            self._roles.pop(role.role_id)

    @property
    def roles(self) -> dict[str, Role]:
        return {**self._roles}


class PermissionManager:
    """In-memory Role-Based Access Control (RBAC) engine."""

    _roles: dict[str, Role]
    _users: dict[str, User]

    def __init__(self):
        # All state must be instance variables (not class variables).
        self._roles = {}
        self._users = {}

    # -------------------------------------------------------------------------
    # PART 1 — Flat role/permission model  (~15 min)
    # -------------------------------------------------------------------------

    def create_role(self, role_id: str, permissions: list = None) -> None:
        """
        Create a role with an optional initial list of permission strings.
        Raise ValueError if role_id already exists.
        Permissions default to an empty set if not provided.
        """

        if role_id in self._roles:
            raise ValueError(f"Role ID {role_id} already exists")

        self._roles[role_id] = Role(role_id, permissions)

    def grant_permission(self, role_id: str, permission: str) -> None:
        """
        Add a permission string to a role.
        Raise KeyError if role_id doesn't exist.
        No-op if the role already has that permission.
        """

        role = self._roles[role_id]  # Raises KeyError
        role.add_permission(permission)

    def revoke_permission(self, role_id: str, permission: str) -> None:
        """
        Remove a permission string from a role.
        Raise KeyError if role_id doesn't exist.
        No-op if the permission wasn't on the role.
        """

        role = self._roles[role_id]  # Raises KeyError
        role.revoke_permission(permission)

    def assign_role(self, user_id: str, role_id: str) -> None:
        """
        Assign a role to a user. A user may hold multiple roles.
        Raise KeyError if role_id doesn't exist.
        No-op if the user already has that role.
        """

        role = self._roles[role_id]  # Raises KeyError
        self._users.setdefault(user_id, User(user_id))
        self._users[user_id].assign_role(role)

    def unassign_role(self, user_id: str, role_id: str) -> None:
        """
        Remove a role from a user.
        Raise KeyError if role_id doesn't exist.
        Raise KeyError if the user doesn't have that role.
        """

        role = self._roles[role_id]  # Raises KeyError
        self._users.setdefault(user_id, User(user_id))
        self._users[user_id].revoke_role(role)

    def has_permission(self, user_id: str, permission: str) -> bool:
        """
        Return True if the user holds the given permission string through
        any of their assigned roles.
        Return False if the user doesn't exist or no role grants it.

        Parts 1 + 2: checks both direct and inherited permissions (once
        set_parent_role is implemented).
        Part 3 scoped wildcards are NOT applied here — only exact string match.
        """

        return (
            # Passed user object instead of ID,
            # likely due to forgetting to update after changes in design
            permission in self.get_all_permissions(user_id)
            if user_id in self._users
            else False
        )

    def get_all_permissions(self, user_id: str) -> set[str]:
        """
        Return the complete set of permission strings available to user_id,
        across all their roles (and, after Part 2, all ancestor roles).
        Return an empty set if the user doesn't exist.
        """

        if user_id not in self._users:
            return set()

        user = self._users[user_id]
        # Did something I wasn't sure would work and it didn't
        all_permissions = set()

        for role in user.roles.values():
            all_permissions = all_permissions.union(role.permissions)

        return all_permissions

    def get_role_permissions(self, role_id: str) -> set:
        """
        Return the set of permissions directly on a role.
        Raise KeyError if role_id doesn't exist.

        Note: in Part 1 this returns only the role's own permissions.
        After implementing Part 2 (set_parent_role), update this to also
        include permissions inherited from ancestor roles.
        """

        role = self._roles[role_id]  # Raises KeyError
        return role.permissions

    # -------------------------------------------------------------------------
    # PART 2 — Role inheritance  (~15 min)
    # -------------------------------------------------------------------------

    def set_parent_role(self, role_id: str, parent_role_id: str) -> None:
        """
        Make role_id inherit all permissions from parent_role_id, and
        transitively from the parent's ancestors.

        Raise KeyError if either role doesn't exist.
        A role may have at most one parent; calling this again replaces the
        existing parent.

        After implementing this, update has_permission, get_all_permissions,
        and get_role_permissions to include inherited permissions.
        """

        child_role = self._roles[role_id]  # Raises KeyError
        parent_role = self._roles[parent_role_id]  # Raises KeyError

        child_role.set_parent(parent_role)

    # -------------------------------------------------------------------------
    # PART 3 — Scoped permissions with wildcards  (~15 min)
    # -------------------------------------------------------------------------

    def has_scoped_permission(self, user_id: str, resource: str, action: str) -> bool:
        """
        Check whether the user has a permission that covers (resource, action).

        Permission strings are in "resource:action" format. A permission P
        covers (resource, action) if any of the following match:
          - P == "resource:action"   (exact match)
          - P == "resource:*"        (wildcard action)
          - P == "*:action"          (wildcard resource)
          - P == "*:*"               (superadmin — grants everything)

        Only "resource:action" formatted permissions are evaluated here.
        Plain strings without ":" are ignored.

        Inherited permissions (from Part 2) are included in the check.
        Return False if no matching permission is found or user doesn't exist.
        """

        WILDCARD = "*"

        # Method to get permissions returns empty set if user missing
        for permission in self.get_all_permissions(user_id):
            # Could add things to make it safer, but skipping to keep it simple
            permission_parts = permission.split(":", 1)

            if len(permission_parts) < 2:
                continue

            res, act = permission_parts

            if res in (resource, WILDCARD) and act in (action, WILDCARD):
                return True

        return False  # Almost forgot handling this case again
