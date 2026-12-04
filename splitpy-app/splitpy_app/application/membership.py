"""Membership guard: only the active members of a group reach its data (RF-03)."""

from typing import ClassVar

from splitpy_app.application.ports import UnitOfWork
from splitpy_core.domain.group import Group
from splitpy_core.domain.ids import GroupId, UserId


class NotAGroupMember(Exception):
    """Not a domain error: the domain only knows the members, not who is asking."""

    code: ClassVar[str] = "NOT_A_GROUP_MEMBER"


def group_for_member(uow: UnitOfWork, group_id: GroupId, user: UserId) -> Group:
    """The group, if the user is an active member; an unknown group is still GroupNotFound."""
    group = uow.groups.get(group_id)
    if all(member.user_id != user for member in group.active_members()):
        raise NotAGroupMember(f"{user} is not a member of group {group_id}")
    return group
