from typing import List, Optional
from app.repositories.user_repository import UserRepository
from app.models.user import User
from app.models.role import Role
from app.utils.exceptions import NotFoundException, BadRequestException


class UserService:
    @staticmethod
    def get_user_by_public_id(public_id: str) -> User:
        user = UserRepository.get_by_public_id(public_id)
        if not user:
            raise NotFoundException("User not found.")
        return user

    @staticmethod
    def get_all_users() -> List[User]:
        return UserRepository.get_all()

    @staticmethod
    def update_user_status(public_id: str, is_active: bool, current_user_id: Optional[int] = None) -> User:
        user = UserService.get_user_by_public_id(public_id)

        # Deactivation safety validations
        if not is_active:
            # 1. Prevent deactivation of currently logged-in ADMIN
            if current_user_id and user.id == current_user_id:
                raise BadRequestException("You cannot deactivate your own administrator account.")

            # 2. Prevent deactivation of the last active administrator
            if user.role and user.role.name == Role.ADMIN:
                active_admins_count = User.query.join(Role).filter(
                    Role.name == Role.ADMIN,
                    User.is_active == True
                ).count()
                if active_admins_count <= 1:
                    raise BadRequestException("Cannot deactivate the last active administrator account.")

        user.is_active = is_active
        return UserRepository.update(user)
