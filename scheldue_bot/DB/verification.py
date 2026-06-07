﻿from botomorph import BaseMsg
from typing import List
from scheldue_bot.DB import User, Roles, UserRole, get_or_create_user

class CheckStatus():
    def __init__(self, *allowed_roles: List[Roles]):
        self.allowed = allowed_roles
        
    async def __call__(self, msg: BaseMsg)->bool:
        user: User = get_or_create_user(msg.sender.id)
        us_role = UserRole.get(UserRole.user == user).role
        #check role
        for allowed in self.allowed:
            if allowed.name == us_role.name:
                return True
        return False
